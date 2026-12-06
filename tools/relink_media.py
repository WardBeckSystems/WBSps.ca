#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Point the site's broken links at where the files live now.

    python3 tools/relink_media.py [--dry-run] [--report OUT.json]

The media of WBSps.ca (photos, scans, drawings, PDFs, zips) was moved into the WardBeckSystems repos
(clones in WBSps.ca/Github.WardBeckSystems); the pages still link the old local paths, which GitHub Pages
does not have. For every published page (git ls-files *.html) and every link tools/audit_site.py finds broken:

  case         the file is published in another letter case      -> the published spelling (relative link)
  missing /    the file is in a public WardBeckSystems repo       -> that repo: pictures, scripts, styles and
  unpublished                                                        frames by raw.githubusercontent.com (Git LFS
                                                                     files by media.githubusercontent.com), links
                                                                     to the file's page on github.com
  _previews/<path>.jpg  a generated thumbnail of a moved picture  -> the picture itself, as above

A file is found in the repos by its name (exact, then any letter case) and then by the longest run of folder
names it shares with the old path; a tie between repos, or a match on the name alone when the name is common,
is left as it is and listed. Private repos are never linked (visitors would get a 404); those links are listed.
Run after the pages are made (2026/timelines/run_all.sh, after page_chrome.py); it changes only links that are
broken, so running it again changes nothing.
"""
import argparse
import fnmatch
import html
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from urllib.parse import quote, urlsplit

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CLONES = os.path.join(ROOT, 'WBSps.ca', 'Github.WardBeckSystems')
OWNER = 'WardBeckSystems'
sys.path.insert(0, HERE)
import audit_site  # noqa: E402
import wbs_home  # noqa: E402

SELF = {'wbsps.ca', 'site'}
EMBED = {'img', 'source', 'script', 'link', 'iframe', 'video', 'audio', 'embed', 'object'}


def git(repo, *args):
    return subprocess.run(['git', '-C', repo, *args], capture_output=True, text=True).stdout


def visibility():
    r = subprocess.run(['gh', 'repo', 'list', OWNER, '-L', '1000', '--json', 'name,visibility'], capture_output=True, text=True)
    return {x['name']: x['visibility'] for x in json.loads(r.stdout or '[]')}


def lfs_patterns(clone):
    f = os.path.join(clone, '.gitattributes')
    if not os.path.exists(f):
        return []
    return [ln.split()[0] for ln in open(f, encoding='utf-8', errors='replace') if 'filter=lfs' in ln and ln.split()]


CLONE_OF = {}   # repo -> its clone folder relative to the site (WBSps.ca/Github.WardBeckSystems/…)


def index_repos(vis):
    """{basename: [(repo, path)]} of every file the public repos track (and the same, lower-cased)."""
    by_name, by_lower, lfs, private = defaultdict(list), defaultdict(list), {}, set()
    for d, clone in sorted(wbs_home.repos().items()):   # every clone, wherever its family folder is
        if not os.path.isdir(os.path.join(clone, '.git')) and not os.path.isfile(os.path.join(clone, '.git')):
            continue
        url = git(clone, 'remote', 'get-url', 'origin').strip()
        m = re.search(r'github\.com[:/]([^/]+)/(.+?)(\.git)?$', url)
        if not m or m.group(1) != OWNER:
            continue
        repo = m.group(2)
        CLONE_OF.setdefault(repo, os.path.relpath(clone, ROOT).replace(os.sep, '/'))
        if repo.lower() in SELF:
            continue   # an old clone of the site itself: its files are the site's, not a home for media
        branch = git(clone, 'rev-parse', '--abbrev-ref', 'origin/HEAD').strip().split('/')[-1] or 'main'
        if branch == 'HEAD':
            branch = 'main'
        public = vis.get(repo) == 'PUBLIC'
        if not public:
            private.add(repo)
        lfs[repo] = lfs_patterns(clone)
        # only what GitHub has (a clone may hold commits not pushed yet)
        for path in git(clone, 'ls-tree', '-r', '--name-only', '-z', f'origin/{branch}').split('\0'):
            if path:
                e = (repo, branch, path, public)
                by_name[os.path.basename(path)].append(e)
                by_lower[os.path.basename(path).lower()].append(e)
    return by_name, by_lower, lfs, private


def suffix_score(a, b):
    """How many trailing path components two paths share (any letter case)."""
    x, y = a.lower().split('/'), b.lower().split('/')
    n = 0
    while n < min(len(x), len(y)) and x[-1 - n] == y[-1 - n]:
        n += 1
    return n


# a drawing number in a file name: 14-033-06-001 (SA14 assemblies, tools/apply_dwg_names.py) or 405-04-021 / 470-01-002
DWG = re.compile(r'(?<![\d-])(\d{2}-\d{3}-\d{2}-\d{3}|\d{3}-\d{2}-\d{3})(?!\d)(?!-\d{2}-)')   # a sheet suffix (-1) is fine
PICTURE = {'.jpg', '.jpeg', '.png', '.gif', '.tif', '.tiff', '.bmp', '.psd', '.webp', '.svg'}


def ext_class(name):
    e = os.path.splitext(name)[1].lower()
    return 'picture' if e in PICTURE else e


def norm(name):
    """A file name with its date / model prefixes, letter case, punctuation and extension taken away."""
    stem = os.path.splitext(name)[0].lower()
    stem = re.sub(r'^\s*(?:\d{4}|19xx|20xx)\s*-\s*', '', stem)
    return re.sub(r'[^a-z0-9]+', '', stem)


_fuzzy = {}


def fuzzy_index(by_name):
    """{dwg number: entries} and {(normalised name, kind): entries}, built once."""
    if not _fuzzy:
        dwg, nm = defaultdict(list), defaultdict(list)
        for name, es in by_name.items():
            k = ext_class(name)
            for d in set(DWG.findall(name)):
                dwg[(d, k)].extend(es)
            nm[(norm(name), k)].extend(es)
        _fuzzy['dwg'], _fuzzy['norm'] = dwg, nm
    return _fuzzy['dwg'], _fuzzy['norm']


def pick(t, cands):
    """The candidate sharing the most of t's folders (public first); None when two repos tie."""
    pub = [c for c in cands if c[3]] or cands
    scored = sorted(((suffix_score(os.path.dirname(t), os.path.dirname(c[2])), c) for c in pub), key=lambda s: -s[0])
    top = [c for s, c in scored if s == scored[0][0]]
    return top[0] if len({c[0] for c in top}) == 1 else None


def renamed(t, by_name):
    """A lost file under its new name (user, 2026-12-05: "I want all links to deliver something no matter what"): the
    drawings carry their DWG numbers now, the pictures were deduped / turned from PSD into JPEG."""
    dwg, nm = fuzzy_index(by_name)
    name, k = os.path.basename(t), ext_class(os.path.basename(t))
    model = [p.lower() for p in re.split(r'\s+-\s+', os.path.splitext(name)[0])[1:2]]   # "1981 - microCOM - …" -> microcom
    n = norm(name)
    if model and n.startswith(re.sub(r'[^a-z0-9]+', '', model[0])):
        n2 = n[len(re.sub(r'[^a-z0-9]+', '', model[0])):]
    else:
        n2 = None
    for d in DWG.findall(name):
        c = pick(t, dwg.get((d, k), []))
        if c:
            return c, f'drawing number {d}'
    for key in (n, n2):
        if key and len(key) >= 4:
            c = pick(t, nm.get((key, k), []))
            if c:
                return c, 'renamed'
    return None, 'not in any repo'


def locate(target, by_name, by_lower):
    """(repo entry, why) for a lost file, or (None, why)."""
    t = target
    m = re.match(r'^(?:2026/)?_previews/(.+\.\w+)\.(jpg|png)$', t, re.I)   # a generated thumbnail: the picture itself
    if m:
        t = m.group(1)
    name = os.path.basename(t)
    cands = by_name.get(name) or by_lower.get(name.lower()) or []
    if not cands:
        return renamed(t, by_name)
    scored = sorted(((suffix_score(t, c[2]), c) for c in cands), key=lambda s: -s[0])
    best = scored[0][0]
    top = [c for s, c in scored if s == best]
    if len({(c[0], c[2]) for c in top}) > 1:
        # the same file twice in one repo (or in two): fine when they are the same bytes, else ambiguous
        repos = {c[0] for c in top}
        if len(repos) > 1:
            pub = [c for c in top if c[3]]
            if len({c[0] for c in pub}) == 1:
                top = pub
            else:
                return None, f'ambiguous: {len(top)} candidates in {", ".join(sorted(repos))[:120]}'
    if best < 2 and len(cands) > 1:
        return None, f'name only, {len(cands)} files share it'
    return top[0], f'matched {best} path parts'


def url_for(entry, tag, lfs):
    repo, branch, path, _ = entry
    q = quote(path)
    if tag in EMBED:
        if any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(os.path.basename(path), p) for p in lfs.get(repo, [])):
            return f'https://media.githubusercontent.com/media/{OWNER}/{repo}/{branch}/{q}'
        return f'https://raw.githubusercontent.com/{OWNER}/{repo}/{branch}/{q}'
    return f'https://github.com/{OWNER}/{repo}/blob/{branch}/{q}'


def rel_link(page, target, frag=''):
    r = os.path.relpath(target, os.path.dirname(page) or '.')
    return quote(r.replace(os.sep, '/')) + (('#' + frag) if frag else '')


VIEWER = re.compile(r'(viewer\.html\?f=)((?:[^"\'&#<>\s]|&(?!\w+=))+)')   # a bare & inside a file name is part of it
MOVED = os.path.join(ROOT, '_catalog', 'moved')
_ex = os.path.join(ROOT, '_catalog', 'exploded.json')   # tools/explode_manual.py
EXPLODED = json.load(open(_ex, encoding='utf-8')) if os.path.exists(_ex) else {}


def fnv(t):
    """FNV-1a of the path, as viewer.html's fnv(): picks the shard of _catalog/moved/ a path is in."""
    h = 0x811c9dc5
    for b in t.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return f'{h:08x}'


def viewer_links(files, by_name, by_lower, dry):
    """viewer.html?f=<path> opens any archive file (user, 2026-12-06: "I want to see every every every file as
    captured"). A path the site does not publish any more is the file in its repo now. The links keep the archive's
    own path (rotations, hover links and traces are keyed by it); _catalog/moved/ maps it to the repo's clone path,
    and the viewer draws the file from GitHub, so old addresses and bookmarks find it too."""
    from urllib.parse import unquote
    pages = sorted(f for f in files if f.lower().endswith(('.html', '.htm')))
    moved, left = {}, Counter()
    for page in pages:
        try:
            text = open(os.path.join(ROOT, page), encoding='utf-8').read()
        except (OSError, UnicodeDecodeError):
            continue
        for m in VIEWER.finditer(text):
            raw = m.group(2)
            t = unquote(html.unescape(raw)).rstrip('\\')
            if '${' in t or t in files or os.path.isdir(os.path.join(ROOT, t)):
                continue
            if t not in moved:
                hit = None
                if re.search(r'(^|/)Github\.WardBeckSystems/', t):
                    continue   # already a repo path: the viewer reads it from GitHub
                entry, reason = locate(t.lstrip('./'), by_name, by_lower)
                if entry and entry[3] and entry[0] in CLONE_OF:
                    hit = f'{CLONE_OF[entry[0]]}/{entry[2]}'
                elif os.path.basename(t) in EXPLODED:   # a package split into sections: its first section
                    hit, entry = EXPLODED[os.path.basename(t)], None
                moved[t] = hit
                if not hit:
                    left['private repo' if entry else reason.split(':')[0].split(',')[0]] += 1
    if not dry:   # old path -> repo path, in 16 shards (the viewer loads one)
        os.makedirs(MOVED, exist_ok=True)
        shards = defaultdict(dict)
        for old_name in os.listdir(MOVED):
            if old_name.endswith('.json'):
                shards[old_name[:-5]] = json.load(open(os.path.join(MOVED, old_name), encoding='utf-8'))
        for t, hit in moved.items():
            if hit:
                shards[fnv(t)[0]][t] = hit
        for k, v in shards.items():
            json.dump(dict(sorted(v.items())), open(os.path.join(MOVED, k + '.json'), 'w', encoding='utf-8'),
                      ensure_ascii=False, separators=(',', ':'))
    found = sum(1 for v in moved.values() if v)
    print(f'viewer: {found} of {len(moved)} moved files found in their repos (_catalog/moved/); '
          f'not found: {dict(left)}')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--report', default=None)
    a = ap.parse_args()
    findings, counts, _ = audit_site.audit_offline()
    files, _subs = audit_site.published()
    site_name = defaultdict(list)
    for f in files:
        site_name[os.path.basename(f).lower()].append(f)
    vis = visibility()
    by_name, by_lower, lfs, private = index_repos(vis)
    viewer_links(files, by_name, by_lower, a.dry_run)
    plan = defaultdict(dict)   # page -> {old link: new link}
    left, why = [], Counter()
    for f in findings:
        kind, page, link, target = f['kind'], f['page'], f['link'], f['target']
        if kind == 'anchor':
            continue
        frag = link.split('#', 1)[1] if '#' in link else ''
        if kind == 'case' and f.get('did_you_mean'):
            plan[page][link] = rel_link(page, f['did_you_mean'], frag)
            why['case'] += 1
            continue
        # The site publishes it under another path (a link with too many or too few ../): a relative link
        here = [s for s in site_name.get(os.path.basename(target).lower(), [])]
        # a page the site has once (kicad.html?m=M124 from a folder too deep): that page, its query kept
        if len(here) == 1 and here[0].lower().endswith(('.html', '.htm')):
            q = urlsplit(link).query
            plan[page][link] = rel_link(page, here[0]).split('#')[0] + (('?' + q) if q else '') + (('#' + frag) if frag else '')
            why['site page'] += 1
            continue
        if here:
            scored = sorted(((suffix_score(target, s), s) for s in here), reverse=True)
            if scored[0][0] >= 2 and (len(scored) == 1 or scored[1][0] < scored[0][0]):
                plan[page][link] = rel_link(page, scored[0][1], frag)
                why['site path'] += 1
                continue
        entry, reason = locate(target, by_name, by_lower)
        if entry and not entry[3]:
            left.append({**f, 'why': f'private repo {entry[0]}'})
            why[f'private repo'] += 1
            continue
        if not entry:
            left.append({**f, 'why': reason})
            why[reason.split(':')[0].split(',')[0]] += 1
            continue
        plan[page][link] = url_for(entry, f['tag'], lfs) + (('#' + frag) if frag and f['tag'] == 'a' else '')
        why['to repo'] += 1
    changed = 0
    for page, subs in plan.items():
        p = os.path.join(ROOT, page)
        text = open(p, encoding='utf-8', errors='replace').read()
        new = text
        for old, rep in subs.items():
            for form in {old, html.escape(old, quote=True), old.replace('&', '&amp;')}:
                new = new.replace(f'"{form}"', f'"{rep}"').replace(f"'{form}'", f"'{rep}'")
            # srcset entries are not whole attribute values
            new = re.sub(r'(srcset="[^"]*?)(?<![\w/.%-])' + re.escape(old) + r'(?=[\s,"])', lambda m: m.group(1) + rep, new)
        if new != text:
            changed += 1
            if not a.dry_run:
                with open(p, 'w', encoding='utf-8') as fh:
                    fh.write(new)
    print(f'{sum(len(v) for v in plan.values())} links fixed in {changed} pages ({dict(why)})')
    print(f'{len(left)} left as they are; private repos linked to: {len({l["why"] for l in left if l["why"].startswith("private")})}')
    if a.report:
        json.dump({'fixed': {k: v for k, v in plan.items()}, 'left': left, 'why': why, 'private_repos': sorted(private)},
                  open(a.report, 'w'), indent=1, ensure_ascii=False)


if __name__ == '__main__':
    main()
