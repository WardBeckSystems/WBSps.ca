#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""After a folder of the site moved, fix every link the move broke.

OLD NEW pairs (paths from the WBSps.ca root) are moves that happened: a page now under NEW was under OLD, and links to
OLD/... now go to NEW/.... Every page (.html .md .js .json .css .svg) git knows (tracked or untracked, not ignored) is
read; each relative link (href= / src= "...", markdown ](...), viewer.html?f=...) is resolved from where the page was
before the move. If its target moved, or the page did, the link is written again relative to where the page is now.
Absolute site URLs (wbsps.ca/..., wardbecksystems.github.io/WBSps.ca/...) are mapped too. A link into the old
2026/Modules/<CAT>/<CODE>/... tree is found in the module's clone (by name, following [DWG ...] renames from
tools/dwg_renames.tsv). A link whose new target does not exist is left as it was.

--map MAP.json  {old: new} links only (nothing moved; e.g. a wiki page that now lives in its device's folder, or
                "2026": "" for the published copy at the root); a new ending in "/" links the folder.
--skip DIR      leave the pages under DIR as they are.
--in DIR        also read the pages inside the submodules under DIR; their changes are left for each repo to commit.

Reads:   every page of WBSps.ca (git ls-files), MAP.json, tools/dwg_renames.tsv, the module clones (tools/modules_home.py)
Writes:  the changed pages, in place (WBSps.ca's own, and with --in the pages inside submodules)
Status:  active (used for every site move: 2026/ -> root, Products/Modules, Products/Consoles, 2026-11-27)
Rerun:   yes; a link that already points at its file is left alone, so a second run changes nothing
Needs:   git; standard library only

Usage:
    python3 tools/move_relink.py --help
    python3 tools/move_relink.py OLD NEW [OLD NEW ...] --dry-run   # count the pages and links it would change
    python3 tools/move_relink.py OLD NEW [OLD NEW ...] [--map MAP.json] [--skip DIR] [--in DIR]

Tutorial:
    1. Move the folder first (git mv, or the tool that moves it); this only rewrites links.
    2. Run with --dry-run and read the counts: "N pages read, M changed, L links rewritten".
    3. Run without --dry-run, then look at a few changed pages in git diff and open one in a browser.
    4. If it says submodules have changed pages, commit those in each repository (cd into the clone).
    5. Check what is still broken with tools/audit_site.py; fix the rest with tools/relink_media.py.

Related: tools/relink_media.py, tools/audit_site.py, tools/fix_link_parens.py, tools/move_submodules_home.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote, unquote

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = {'.html', '.md', '.js', '.json', '.css', '.svg'}
SITES = ['https://wbsps.ca/', 'https://WBSps.ca/', 'https://wardbecksystems.github.io/WBSps.ca/']
# The folder of this repo that the site serves as its root (user, 2026-12-06: the site moved into WBSps.ca/). A site
# URL's path is a repo path with this prefix taken off; links written before the move named the repo path itself.
SITE_ROOT = 'WBSps.ca'


def url_path(repo_path):
    """The site URL path of a repo path (paths outside the site root keep their repo path)."""
    return repo_path[len(SITE_ROOT) + 1:] if under(repo_path, SITE_ROOT) and repo_path != SITE_ROOT else repo_path

LINK = re.compile(r'''(?P<pre>(?:href|src)\s*=\s*["']|\]\()(?P<url>[^"'()\s<>#?]+)''')
# viewer.html?f=<path from the viewer's own folder>
VIEW = re.compile(r'''(?P<pre>(?:href|src)\s*=\s*["']|\]\()(?P<viewer>[^"'()\s<>#?]*viewer\.html)\?f=(?P<f>[^"'()\s<>&#]+)''')
SAFE = "/%:@&=+$,;!*~"


def norm(p):
    p = os.path.normpath(p).replace(os.sep, '/')
    return '' if p == '.' else p


def under(path, old):
    return old == '' or path == old or path.startswith(old + '/')


def remap(path, pairs, exact):
    """path -> its new place (exact maps first, then the longest prefix)."""
    if path in exact:
        return exact[path]
    for old, new in pairs:
        if under(path, old):
            rest = path[len(old):].lstrip('/') if old else path
            return '/'.join(x for x in (new.rstrip('/'), rest) if x) + ('/' if new.endswith('/') and not rest else '')
    return path


MODS = re.compile(r'^2026/Modules/[^/]+/([^/]+)(?:/(.*))?$')
_find = {}


def module_file(target):
    """A link into the old 2026/Modules/<CAT>/<CODE>/... tree -> the file in the module's clone now: any category (modules
    were re-sorted), the file found by name in its kind folder, under its [DWG ...] name when it was renamed."""
    m = MODS.match(target)
    if not m:
        return None
    try:
        sys.path.insert(0, os.path.join(TOP, 'tools'))
        import modules_home
        if not _find:
            _find['clone'] = {code: os.path.relpath(clone, TOP) for cat, code, clone in modules_home.modules()}
            ren = {}
            p = os.path.join(TOP, 'tools', 'dwg_renames.tsv')
            if os.path.exists(p):
                for l in open(p, encoding='utf-8'):
                    c = l.rstrip('\n').split('\t')
                    if len(c) >= 2:
                        ren[os.path.basename(c[-2])] = os.path.basename(c[-1])
            _find['ren'] = ren
            _find['files'] = {}
    except Exception:   # no module clones to search: leave the link to the other rules
        return None
    clone = _find['clone'].get(m.group(1))
    if not clone:
        return None
    rest = m.group(2) or ''
    if not rest:
        return clone + '/'
    if os.path.exists(os.path.join(TOP, clone, rest)):
        return clone + '/' + rest
    if clone not in _find['files']:
        idx = {}
        for dp, dn, fn in os.walk(os.path.join(TOP, clone)):
            dn[:] = [d for d in dn if d != '.git']
            for f in fn:
                idx.setdefault(f, os.path.relpath(os.path.join(dp, f), TOP))
        _find['files'][clone] = idx
    name = os.path.basename(rest)
    idx = _find['files'][clone]
    return idx.get(name) or idx.get(_find['ren'].get(name, '')) or None


def tracked(args):
    return [f for f in subprocess.run(['git', '-C', TOP, *args], capture_output=True, text=True).stdout.split('\0') if f]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('pairs', nargs='*', metavar='OLD NEW', help='moves that happened, paths from the WBSps.ca root')
    ap.add_argument('--map', metavar='MAP.json', help='{old: new} links only (nothing moved)')
    ap.add_argument('--skip', action='append', default=[], metavar='DIR', help='leave the pages under DIR alone')
    ap.add_argument('--in', dest='ins', action='append', default=[], metavar='DIR',
                    help='also read the pages inside the submodules under DIR')
    ap.add_argument('--dry-run', action='store_true', help='count what would change, write nothing')
    a = ap.parse_intermixed_args()   # OLD NEW pairs may sit between the options
    if len(a.pairs) % 2:
        ap.error('OLD NEW come in pairs')
    if not a.pairs and not a.map:
        ap.error('give OLD NEW pairs and/or --map MAP.json')
    dry, pos = a.dry_run, a.pairs
    skips, ins = [norm(x) for x in a.skip], [norm(x) for x in a.ins]
    moves = [(norm(pos[i]), norm(pos[i + 1])) for i in range(0, len(pos), 2)]
    extra = {}
    if a.map:
        with open(a.map, encoding='utf-8') as fh:
            extra = json.load(fh)
    exact = {norm(k): v if v.endswith('/') else norm(v) for k, v in extra.items() if os.path.splitext(k)[1]}
    pairs = sorted(moves + [(norm(k), v) for k, v in extra.items() if not os.path.splitext(k)[1]],
                   key=lambda x: -len(x[0]))
    back = sorted(((n, o) for o, n in moves), key=lambda x: -len(x[0]))   # where a page was before
    exists = lambda p: os.path.exists(os.path.join(TOP, p.rstrip('/')) or TOP)

    files = tracked(['ls-files', '-z', '--cached', '--others', '--exclude-standard'])
    gitlinks = {l.split('\t', 1)[1] for l in subprocess.run(['git', '-C', TOP, 'ls-files', '-s'], capture_output=True,
                text=True).stdout.splitlines() if l.startswith('160000')}
    for d in ins:   # pages inside submodules
        for g in sorted(x for x in gitlinks if under(x, d)):
            files += [g + '/' + f for f in subprocess.run(['git', '-C', os.path.join(TOP, g), 'ls-files', '-z', '--cached', '--others', '--exclude-standard'],
                      capture_output=True, text=True).stdout.split('\0') if f]
    pages = changed = links = 0
    touched = set()
    for rel in files:
        if os.path.splitext(rel)[1].lower() not in EXT or rel in gitlinks or any(under(rel, k) for k in skips):
            continue
        p = os.path.join(TOP, rel)
        if not os.path.isfile(p) or os.path.islink(p):
            continue
        try:
            t = open(p, encoding='utf-8').read()
        except UnicodeDecodeError:
            continue
        origin = rel
        for n, o in back:
            if under(rel, n):   # a moved file is its own old path; a page inside a moved folder keeps its place in it
                origin = o if rel == n else (o + '/' + rel[len(n):].lstrip('/')).lstrip('/')
                break
        here_new, here_old = os.path.dirname(rel), os.path.dirname(origin)

        def fix(m):
            nonlocal links
            url, pre = m.group('url'), m.group('pre')
            for s in SITES:
                if url.startswith(s):
                    path = unquote(url[len(s):])
                    full = path if under(path, SITE_ROOT) else SITE_ROOT + '/' + path   # its repo path (pairs are)
                    moved = remap(full, pairs, exact)
                    new = url_path(moved) if moved != full else url_path(remap(path, pairs, exact))
                    if new != path:
                        links += 1
                        return pre + s + quote(new, safe=SAFE)
                    return m.group(0)
            if re.match(r'^[a-z][a-z0-9+.-]*:', url, re.I) or url.startswith(('/', '#', 'data:')):
                return m.group(0)
            if url.endswith('viewer.html') and m.string.startswith('?f=', m.end()):
                return m.group(0)   # done by view()
            target = norm(os.path.join(here_old, unquote(url)))
            if target.startswith('..'):
                return m.group(0)
            new_target = remap(target, pairs, exact)
            if not exists(new_target):
                new_target = module_file(target) or new_target
            if new_target == target and here_new == here_old:
                return m.group(0)
            if not exists(new_target):
                return m.group(0)
            r = os.path.relpath(new_target.rstrip('/') or '.', here_new or '.').replace(os.sep, '/')
            if (url.endswith('/') or new_target.endswith('/')) and not r.endswith('/'):
                r += '/'
            if r == unquote(url):
                return m.group(0)
            links += 1
            return pre + quote(r, safe=SAFE)

        def view(m):
            nonlocal links
            pre, viewer, f = m.group('pre'), m.group('viewer'), m.group('f')
            if re.match(r'^[a-z][a-z0-9+.-]*:', viewer, re.I) or viewer.startswith('/'):
                return m.group(0)
            v_old = norm(os.path.join(here_old, unquote(viewer)))   # the viewer, as the page reached it before
            if v_old.startswith('..'):
                return m.group(0)
            v_new = remap(v_old, pairs, exact)
            vb_old, vb_new = os.path.dirname(v_old), os.path.dirname(v_new)
            target = norm(os.path.join(vb_old, unquote(f)))
            new_target = remap(target, pairs, exact)
            if not exists(new_target):
                new_target = module_file(target) or new_target
            if new_target == target and v_new == v_old and here_new == here_old:
                return m.group(0)
            if not exists(new_target) and v_new == v_old:
                return m.group(0)
            if not exists(new_target):   # the viewer moved: keep the same file, from the viewer's new place
                new_target = target
            nv = os.path.relpath(v_new, here_new or '.').replace(os.sep, '/')
            nf = os.path.relpath(new_target.rstrip('/') or '.', vb_new or '.').replace(os.sep, '/')
            out = pre + quote(nv, safe=SAFE) + '?f=' + quote(nf, safe=SAFE)
            if out != m.group(0):
                links += 1
            return out

        s = LINK.sub(fix, VIEW.sub(view, t))
        pages += 1
        if s != t:
            changed += 1
            touched.add(rel)
            if not dry:
                open(p, 'w', encoding='utf-8').write(s)
    print(f'{pages} pages read, {changed} changed, {links} links rewritten' + (' (dry run)' if dry else ''))
    subs = sorted({g for g in gitlinks for r in touched if r.startswith(g + '/')})
    if subs:
        print(f'{len(subs)} submodules have changed pages (commit them in each repository)')


if __name__ == '__main__':
    main()
