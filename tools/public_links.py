#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Point every link on the repos' own pages at the public site, at each file's place now.

The pages inside WBSps.ca's public submodules (module, console, product repos: their index.html, OCR/index.html ...)
were written with relative links (../../../viewer.html?f=..., ../../../PAGES/...). The repos then moved (into
MODULES/<CAT>/, CONSOLE/ ...: tools/nest_home.py) and media moved out of Products/, DOCUMENTS/, Consoles/ into repos, so
those links went nowhere. Each link is found again: (1) where it points as written, from the page (viewer links also
from the viewer's folder, the root and 2026/), or with its leading ../ dropped, from the root; (2) through the repo moves
(tools/nest_moves.json, tools/submodule_moves.json) and any Github.WardBeckSystems/<repo>/... whose repo now sits
elsewhere; (3) by file name among the published files: the one in the page's own repo, else the one sharing the most of
the path. Only files git tracks count (WBSps.ca's own and each public submodule's), since only those are published.
A relative link that already reaches its file is left alone. Found links become https://wardbecksystems.github.io/
WBSps.ca/... (viewer links keep the viewer); a file over the site's size limit, a DXF, Rust build output, or outside a
simulation repo's SIMULATION/ goes to GitHub (blob for a link, raw for an embedded picture). A link found nowhere is
left as it was and counted.

Reads:   WBSps.ca's tracked files and every checked-out submodule's (git ls-files), tools/nest_moves.json,
         tools/submodule_moves.json, SITE_PART from tools/pages_build.py
Writes:  the .html pages inside the submodules, in place (left for each repo to commit); logs/public_links.repos.txt
Status:  active (first run 2026-12-04; run after repos or media move)
Rerun:   yes; links already public and correct stay the same, so a second run changes nothing
Needs:   git; standard library only

Usage:
    python3 tools/public_links.py --help
    python3 tools/public_links.py --dry-run [--only SUBMODULE-PATH ...]   # count the pages and links it would change
    python3 tools/public_links.py [--only SUBMODULE-PATH ...] [--max-bytes 1000000]

Tutorial:
    1. Make sure the clones are where they belong (tools/nest_home.py --dry-run says 0 to move).
    2. Run --dry-run; read the counts and the "not found" list (the top 20 missing link roots).
    3. Run it, then commit and push each repo named in logs/public_links.repos.txt, and record the new gitlinks in
       WBSps.ca (only once each repo is pushed).
    4. --max-bytes must match the Pages build (.github/workflows/pages.yml uses 1000000): a bigger file is linked to
       GitHub, not the site.

Related: tools/pages_build.py, tools/nest_home.py, tools/relink_media.py, tools/audit_site.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from urllib.parse import quote, unquote

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
# The repo folder served as the site root (tools/pages_build.py SITE_ROOT, 2026-12-06): a repo path inside it is its
# URL path without it; links written before the move named the repo path itself.
SITE_ROOT = 'WBSps.ca/'
WBSPS_REPO = 'WardBeckSystems/WBSps.ca'


def site_path(path):
    return path[len(SITE_ROOT):] if path.startswith(SITE_ROOT) else path
SITES = ('https://wardbecksystems.github.io/WBSps.ca/', 'https://wbsps.ca/', 'https://WBSps.ca/', 'http://wbsps.ca/',
         'https://www.wbsps.ca/', 'https://WBSps.Kuzub.com/', 'https://wbsps.kuzub.com/')
MAX = 1_000_000                                     # tools/pages_build.py --max-bytes in .github/workflows/pages.yml
PAGE = re.compile(r'\.(html?|js|css|webmanifest)$', re.I)
OFF_SITE = re.compile(r'(\.dxf$|(^|/)target/(release|debug)/)', re.I)
SAFE = "/%:@&=+$,;!*~()'"
LINK = re.compile(r'''(?P<attr>\b(?:href|src))(?P<eq>\s*=\s*)(?P<q>["'])(?P<url>[^"'<>]*)(?P=q)''')
DRY = False                                         # set by main()


def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True).stdout


def norm(p):
    p = os.path.normpath(p).replace(os.sep, '/')
    return '' if p == '.' else p


# ---- what is published -------------------------------------------------------------------------------------------
subs, SITE_PART, size, repo_of, dirs, by_name, by_code, subs_sorted = [], {}, {}, {}, set(), {}, {}, []


def load_published():
    """What the site and GitHub have: every tracked file of WBSps.ca and of each checked-out submodule, with sizes."""
    global subs, SITE_PART, size, repo_of, dirs, by_name, by_code, subs_sorted
    subs = [l.split('\t', 1)[1] for l in git(TOP, 'ls-files', '-s').splitlines() if l.startswith('160000 ')]
    subs = [s for s in subs if os.path.isdir(os.path.join(TOP, s))]
    SITE_PART = {}
    try:
        sys.path.insert(0, os.path.join(TOP, 'tools'))
        import pages_build  # noqa: E402
        SITE_PART = pages_build.SITE_PART
    except ImportError:
        pass

    size = {}           # path from TOP -> bytes (tracked, so on the site or on GitHub)
    repo_of = {}        # submodule path -> (owner/name, branch)
    for line in git(TOP, 'ls-files', '-z').split('\0'):
        if line and not line.startswith(('.github/', '.git')):
            p = os.path.join(TOP, line)
            if os.path.isfile(p):
                size[line] = os.path.getsize(p)
    for s in subs:
        url = git(os.path.join(TOP, s), 'remote', 'get-url', 'origin').strip()
        m = re.search(r'github\.com[:/](.+?)(?:\.git)?$', url)
        br = git(os.path.join(TOP, s), 'rev-parse', '--abbrev-ref', 'HEAD').strip() or 'main'
        repo_of[s] = (m.group(1) if m else None, br)
        for line in git(os.path.join(TOP, s), 'ls-files', '-z').split('\0'):
            if line:
                p = os.path.join(TOP, s, line)
                if os.path.isfile(p):
                    size[s + '/' + line] = os.path.getsize(p)
    dirs = {norm(os.path.dirname(p)) for p in size}
    for d in list(dirs):
        while d:
            d = norm(os.path.dirname(d))
            dirs.add(d)
    by_name = defaultdict(list)
    by_code = defaultdict(list)     # the name without its model code (files renamed "YEAR - CODE - …" in their repo)
    for p in size:
        by_name[os.path.basename(p).lower()].append(p)
        parts = os.path.basename(p).split(' - ')
        if len(parts) >= 3:
            by_code[' - '.join(parts[:1] + parts[2:]).lower()].append(p)
    subs_sorted = sorted(subs, key=len, reverse=True)


def sub_of(path):
    for s in subs_sorted:
        if path == s or path.startswith(s + '/'):
            return s
    return None


def exists(path):
    return path in size or path in dirs


# ---- moves -------------------------------------------------------------------------------------------------------
pairs, repo_home, code_home = [], {}, {}


def load_moves():
    """The repo moves (old path -> new path) and where each repo / module code lives now."""
    global pairs, repo_home, code_home
    pairs = []
    try:
        with open(os.path.join(TOP, 'tools', 'nest_moves.json'), encoding='utf-8') as fh:
            for _name, old, new in json.load(fh)['moves']:
                pairs.append((old, new))
    except (OSError, ValueError, KeyError):
        pass
    try:
        with open(os.path.join(TOP, 'tools', 'submodule_moves.json'), encoding='utf-8') as fh:
            pairs += list(json.load(fh).items())
    except (OSError, ValueError):
        pass
    home = 'WBSps.ca/Github.WardBeckSystems'   # every clone's path starts here (tools/wbs_home.py HOME)
    repo_home = {os.path.basename(s): s for s in subs if s.startswith(home + '/')}
    pairs.sort(key=lambda x: len(x[0]), reverse=True)
    code_home = {}      # M470A -> the module's repo (the old [2026/|Products/]Modules/<CAT>/<CODE>/… tree)
    for n, s in repo_home.items():
        m = re.match(r'^MODULES\.[^.]+\.([^-]+)-', n)
        if m:
            code_home[m.group(1).upper()] = s


OLD_MOD = re.compile(r'^(?:2026/|Products/)?Modules/[^/]+/([^/]+)(?:/(.*))?$')


def moved(path):
    out = []
    for old, new in pairs:
        if path == old or path.startswith(old + '/'):
            out.append(norm(new + path[len(old):]))
            break
    m = OLD_MOD.match(path)
    if m and m.group(1).upper() in code_home:
        out.append(norm(code_home[m.group(1).upper()] + '/' + (m.group(2) or '')))
    parts = path.split('/')
    for i, seg in enumerate(parts):
        if seg in repo_home:
            out.append('/'.join([repo_home[seg]] + parts[i + 1:]))
            break
    return out


def by_file(path, page_sub):
    name = os.path.basename(path).lower()
    c = by_name.get(name, [])
    if not c:
        c = by_code.get(name, [])
    if not c:     # the _small copy was dropped (picture dedupe): the full picture
        big = re.sub(r'_small(\.[a-z0-9]+(?:\.md)?)$', r'\1', name)
        if big != name:
            return by_file(os.path.join(os.path.dirname(path), big), page_sub)
    if not c:
        return None
    if len(c) == 1:
        return c[0]
    own = [p for p in c if page_sub and p.startswith(page_sub + '/')]
    if len(own) == 1:
        return own[0]
    pool = own or c
    want = path.lower().split('/')

    def score(p):
        have = p.lower().split('/')
        n = 0
        while n < min(len(want), len(have)) and want[-1 - n] == have[-1 - n]:
            n += 1
        return n
    best = max(score(p) for p in pool)
    top = [p for p in pool if score(p) == best]
    if len(top) == 1:
        return top[0]
    return None   # ambiguous: leave it


# Pages that were phased out (Products/): their places now.
GONE = {'Products/Modules': 'PAGES/Modules.html', 'Products/index.html': 'index.html', 'Products': 'index.html'}


_dispersed = None


def dispersed(c):
    """Where a file of the emptied DOCUMENTS repo or Engineering/ folder went (2026-12-06):
    _catalog/documents_dispersed.tsv and engineering_dispersed.tsv, old path -> repo, path."""
    global _dispersed
    if _dispersed is None:
        _dispersed = {}
        import wbs_home
        for name, pre in (('documents_dispersed.tsv', 'DOCUMENTS/'), ('engineering_dispersed.tsv', '')):
            f = os.path.join(TOP, SITE_ROOT, '_catalog', name)
            if not os.path.exists(f):
                continue
            for l in open(f, encoding='utf-8'):
                x = l.rstrip('\n').split('\t')
                if l.startswith('#') or len(x) < 3:
                    continue
                try:
                    _dispersed[pre + x[0]] = wbs_home.rel(x[1]) + '/' + x[2]
                except Exception:
                    pass
    for pre in ('WBSps.ca/Github.WardBeckSystems/', 'Github.WardBeckSystems/', ''):
        if c.startswith(pre) and c[len(pre):] in _dispersed:
            return _dispersed[c[len(pre):]]
    return None


def find(cands, page_sub):
    seen = []
    for c in list(cands):
        c = (c or '').rstrip('/')
        if c in GONE:
            return GONE[c]
        m = re.match(r'^Products/Modules/([^/]+)$', c)
        if m and exists(f'{SITE_ROOT}PAGES/Category-{m.group(1)}.html'):
            return f'{SITE_ROOT}PAGES/Category-{m.group(1)}.html'
        d = dispersed(c)
        if d and exists(d):
            return d
    for c in cands:
        if c is None or c.startswith('..'):
            continue
        c = c.rstrip('/')
        if c not in seen:
            seen.append(c)
    for c in seen:
        if exists(c):
            return c
    for c in seen:
        for m in moved(c):
            if exists(m):
                return m
    for c in seen:
        f = by_file(c, page_sub)
        if f:
            return f
    for c in seen:      # the file is gone (a duplicate or thumbnail removed): its folder's page in the repo
        for m in moved(c):
            d = norm(os.path.dirname(m))
            if m != c and d and d + '/index.html' in size:
                return d + '/index.html'
    return None


def drop_up(p):
    p = p.replace('\\', '/')
    while p.startswith(('../', './', '/')):
        p = p.split('/', 1)[1]
    return norm(p) if p else ''


def public(path, attr, frag):
    """The URL for a published path."""
    sz = size.get(path)
    big = sz is not None and sz > MAX and not PAGE.search(path)
    s = sub_of(path)
    part = SITE_PART.get(os.path.basename(s)) if s else None
    off = OFF_SITE.search(path) or (part and not path[len(s) + 1:].startswith(part))
    if (big or off) and s and repo_of[s][0]:
        name, br = repo_of[s]
        rest = quote(path[len(s) + 1:], safe=SAFE)
        if attr == 'src':
            return f'https://raw.githubusercontent.com/{name}/{br}/{rest}'
        return f'https://github.com/{name}/blob/{br}/{rest}'
    if not s and not path.startswith(SITE_ROOT):   # this repo's own files outside the site root (tools/ …): on GitHub
        return f'https://github.com/{WBSPS_REPO}/blob/main/{quote(path, safe=SAFE)}' + frag
    u = SITE + quote(site_path(path), safe=SAFE)
    if path in dirs and path not in size:
        u += '/'
    return u + frag


# ---- the pages ---------------------------------------------------------------------------------------------------
stats, unfound, changed = Counter(), Counter(), defaultdict(int)

def fix(page, s):
    pdir = norm(os.path.dirname(page))
    page_sub = sub_of(page)

    def one(m):
        attr, url = m.group('attr'), m.group('url')
        raw = url
        low = url.lower()
        if not url or low.startswith(('#', 'mailto:', 'data:', 'javascript:', 'tel:', '{', '$')):
            return m.group(0)
        site_rel = None
        for p in SITES:
            if low.startswith(p.lower()):
                site_rel = url[len(p):]
                break
        if site_rel is None and re.match(r'^[a-z][a-z0-9+.-]*:|^//', low):
            return m.group(0)
        u = url if site_rel is None else site_rel
        u, _, frag = u.partition('#')
        frag = '#' + frag if frag else ''
        vm = re.match(r'^(?P<v>[^?]*viewer\.html)\?(?P<q>.*)$', u)
        if vm:
            q = vm.group('q')
            fm = re.match(r'^(.*?)(?:^|&)f=([^&]*)(.*)$', q)
            if not fm:
                return m.group(0)
            pre, f, post = fm.group(1), unquote(fm.group(2)), fm.group(3)
            vdir = '' if site_rel is not None else norm(os.path.dirname(norm(os.path.join(pdir, vm.group('v')))))
            cands = [norm(os.path.join(vdir, f)), norm(f), SITE_ROOT + norm(f), norm(os.path.join('2026', f)), drop_up(f),
                     SITE_ROOT + drop_up(f)]
            t = find(cands, page_sub)
            if not t:
                stats['unfound'] += 1
                unfound[f.split('/')[0] if not f.startswith('..') else '/'.join(f.split('/')[:2])] += 1
                return m.group(0)
            if t in dirs and t not in size:
                new = public(t, 'href', '')
            else:
                rest = (('&' + pre) if pre else '') + post
                new = SITE + 'viewer.html?f=' + quote(site_path(t), safe=SAFE) + rest + frag
        else:
            path, qs = (u.split('?', 1) + [''])[:2]
            path = unquote(path)
            base = '' if site_rel is not None else pdir
            if site_rel is None and not path.startswith('/'):
                # A relative link that already reaches its file stays as it is: an app's own stylesheet, icons
                # and pages (a Vite app serves public/ at its root, so check there and beside public/ too).
                here = norm(os.path.join(pdir, path))
                roots = [pdir, os.path.join(pdir, 'public')]
                if os.path.basename(pdir) == 'public':
                    roots.append(os.path.dirname(pdir))
                # Only inside the page's own repo: each repo is a site of its own too (user, 2026-12-06: "whatever the
                # site has the repo should have its own site as well"), where a link out of the repo goes nowhere.
                own = lambda q: page_sub and (q == page_sub or q.startswith(page_sub + '/'))
                if path in ('', '.', './') or (exists(here) and own(here)) or \
                        any(exists(x) and own(x) for x in (norm(os.path.join(r, path)) for r in roots)):
                    stats['same'] += 1
                    return m.group(0)
            cands = [norm(os.path.join(base, path)), drop_up(path), SITE_ROOT + norm(os.path.join(base, path)),
                     SITE_ROOT + drop_up(path)]
            if path in ('', '.', './'):
                cands = [norm(base)]
            t = find(cands, page_sub)
            if t is None and norm(os.path.join(base, path)) == '':
                t = ''
            if t is None:
                stats['unfound'] += 1
                unfound['/'.join(drop_up(path).split('/')[:2])] += 1
                return m.group(0)
            if t and page_sub and t.startswith(page_sub + '/') and not (OFF_SITE.search(t) or size.get(t, 0) > MAX):
                new = quote(os.path.relpath(t, pdir).replace(os.sep, '/'), safe=SAFE) + \
                    ('/' if t in dirs and t not in size else '') + (('?' + qs) if qs else '') + frag   # its own repo: relative
            else:
                new = public(t, attr, '') + (('?' + qs) if qs else '') + frag if t else SITE
        if new == raw:
            stats['same'] += 1
            return m.group(0)
        stats['public'] += 1
        return f'{attr}{m.group("eq")}{m.group("q")}{new}{m.group("q")}'

    p = os.path.join(TOP, page)
    old = open(p, encoding='utf-8', errors='surrogateescape').read()
    new = LINK.sub(one, old)
    if new != old:
        changed[s] += 1
        if not DRY:
            open(p, 'w', encoding='utf-8', errors='surrogateescape').write(new)


def main():
    global DRY, MAX
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='count the pages and links it would change, write nothing')
    ap.add_argument('--only', action='append', default=[], metavar='SUBMODULE-PATH',
                    help='only the pages of this submodule (path from the WBSps.ca root; repeatable)')
    ap.add_argument('--max-bytes', type=int, default=MAX,
                    help=f'largest file the site publishes (default {MAX}, as the Pages build)')
    a = ap.parse_args()
    DRY, MAX = a.dry_run, a.max_bytes
    only = [norm(x) for x in a.only]
    load_published()
    load_moves()
    for s in subs:
        if only and s not in only:
            continue
        for line in git(os.path.join(TOP, s), 'ls-files', '-z').split('\0'):
            if line.lower().endswith(('.html', '.htm')):
                fix(s + '/' + line, s)

    print(f"{sum(changed.values())} pages in {len(changed)} repos changed{' (dry run)' if DRY else ''}; links: "
          f"{stats['public']} made public, {stats['same']} already, {stats['unfound']} not found")
    for k, v in unfound.most_common(20):
        print(f'  not found: {v:6}  {k}')
    if not DRY:
        os.makedirs(os.path.join(TOP, 'logs'), exist_ok=True)
        with open(os.path.join(TOP, 'logs', 'public_links.repos.txt'), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(sorted(changed)) + '\n')


if __name__ == '__main__':
    main()
