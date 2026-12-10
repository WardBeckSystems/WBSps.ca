#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Give every archive page the shared page script and the shared look, so the whole site behaves as one.

Walks a folder for .html pages. Each page gets <script src="…/_catalog/wbs_scan.js?v=…"> before </body> (the scanner
bar as you scroll, the LIKE.AUDIO link bottom right, the coffee cup top right); a page that already has it only gets
its version stamp brought up to date, so a changed script loads fresh. Each page also gets the skin
<link … _catalog/wbs_skin.css data-wbs-skin> before </head>, and its family on <html data-skin="...">, read from the
page's own stylesheet: drawing (B-size sheets), wiki (--desk), binder (--vinyl: the index, status sheet, search),
sim (the simulator), viewer (the file viewer). Pages of no known family are left unskinned. The skin leaves the wiki
and binder families on their own typed paper (wbs_skin.css excludes them by data-skin), so they must keep being tagged
as such. Templates (*_template.html), pages without </body> and pages with data-no-chrome near the top are skipped.

Reads:   every .html under ROOT (or under the --only folders, or the --only pages); tools/pipeline/wbs_scan.js and wbs_skin.css
Writes:  the pages it changes, in place; copies wbs_scan.js and wbs_skin.css into ROOT/_catalog/
Status:  active (run_all.sh, after folder_index.py); library (stamp(): make_sim.py, make_viewer.py, make_everything.py)
Rerun:   safe and idempotent: a second run changes nothing unless the script or skin changed. DANGER: it rewrites
         every page it finds. On 2026-12-06 `page_chrome.py .` on the repo root re-stamped ~28,700 pages, HTML inside
         374 submodule clones under Github.WardBeckSystems/ among them, and wrote _catalog/ at the root. Always
         --dry-run first, and limit it with --only or --skip. The walk never follows folder links, so
         2026/Github.WardBeckSystems (a link to the clones) is not entered when ROOT is 2026; at the repo root
         the clones are real folders and are entered unless skipped.
Needs:   standard library only

Usage:
    python3 tools/pipeline/page_chrome.py --help
    python3 tools/pipeline/page_chrome.py 2026 --dry-run          # how many pages it would change, nothing written
    python3 tools/pipeline/page_chrome.py 2026                    # stamp every page under 2026/ (what run_all.sh does)
    python3 tools/pipeline/page_chrome.py . --only PAGES Engineering --dry-run   # only these folders of the root
    python3 tools/pipeline/page_chrome.py . --only simulator.html viewer.html    # only these pages of the root
    python3 tools/pipeline/page_chrome.py site --skin-only        # relink only the skin, no page script

Tutorial:
    1. Run it last, after every page is written (run_all.sh does: folder_index.py, then this).
    2. Pick ROOT with care. ROOT is where _catalog/ goes and what the relative hrefs climb back to, so it must be the
       site root the pages are served from. Never point it at the WBSps.ca repo root without --only or
       --skip Github.WardBeckSystems: the repo clones are other repositories and their pages are not ours to stamp.
    3. Run with --dry-run and read the count (and the first pages listed). If it is thousands when you expected tens,
       stop and narrow it with --only DIR ... (folders under ROOT) or --skip NAME (folder names left out anywhere).
    4. Run without --dry-run. Check a wiki and an index page still look like typed paper, and a simulator page looks
       like a front panel.
    5. git diff --stat shows what changed; commit only your paths (other sessions share the index).

Related: tools/pipeline/wbs_scan.js, tools/pipeline/wbs_skin.css, tools/pipeline/folder_index.py, tools/pipeline/run_all.sh
"""
import argparse
import hashlib
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SKIP = {'extractors', 'node_modules', '_packages', '.git', 'Scans', 'venv'}
SKIN_RE = re.compile(r'<link rel="stylesheet" href="[^"]*_catalog/wbs_skin\.css[^"]*" data-wbs-skin>')


def family(s):
    """Which look a page was written in, read from its own stylesheet; None leaves the page as it is (the tools,
    the style guides, the PCB viewers)."""
    head = s[:30000]
    if 'B-size drawing sheet' in head or 'drawing-sheet grid' in head:
        return 'drawing'
    if '--desk' in head:
        return 'wiki'
    if '--vinyl' in head:
        return 'binder'
    if '--dev:' in head and '--panel2:' in head:
        return 'sim'
    if '--logo-filter' in head:
        return 'viewer'
    return None


def skin(s, href):
    """Link the skin in the head (after the page's own styles in source order) and mark the family on <html>."""
    s = SKIN_RE.sub('', s)
    s = re.sub(r'(<html\b[^>]*?)\s+data-skin="[^"]*"', r'\1', s, count=1)
    fam = family(s)
    if not fam or '</head>' not in s:
        return s
    i = s.index('</head>')
    s = s[:i] + f'<link rel="stylesheet" href="{href}" data-wbs-skin>' + s[i:]
    return re.sub(r'<html\b', f'<html data-skin="{fam}"', s, count=1) if re.search(r'<html\b', s) else s


def chrome(s, up, ver, sver, skin_only):
    """The page with its script and skin brought up to date (unchanged if it already is)."""
    if skin_only:
        t = s
    elif 'wbs_scan.js' in s:   # already there: bring its version stamp up to date
        t = re.sub(r'(_catalog/wbs_scan\.js)(\?v=[0-9a-f]+)?"', rf'\1?v={ver}"', s)
    else:
        i = s.rindex('</body>')
        t = s[:i] + f'<script src="{up}_catalog/wbs_scan.js?v={ver}"></script>' + s[i:]
    return skin(t, f'{up}_catalog/wbs_skin.css?v={sver}')


def stamp(s, rel):
    """A page that will live at rel (its path below the site root) as this script leaves it: the page script and the
    skin, at today's version stamps. Generators that write root pages call this, so their --check compares like with
    like and a later run of this script changes nothing."""
    up = '../' * rel.replace(os.sep, '/').count('/')
    if '</body>' not in s or 'data-no-chrome' in s[:400]:
        return s
    return chrome(s, up, sha8(os.path.join(HERE, 'wbs_scan.js')), sha8(os.path.join(HERE, 'wbs_skin.css')), False)


def sha8(path):
    with open(path, 'rb') as f:
        return hashlib.sha1(f.read()).hexdigest()[:8]


def same(a, b):
    try:
        with open(a, 'rb') as fa, open(b, 'rb') as fb:
            return fa.read() == fb.read()
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                 epilog='DANGER: rewrites every page under ROOT; --dry-run first.')
    ap.add_argument('root', help='the site root the pages are served from (2026 in run_all.sh); _catalog/ goes here')
    ap.add_argument('--only', nargs='+', metavar='PATH', default=[],
                    help='walk only these folders, or stamp only these pages (relative to ROOT, or absolute inside it)')
    ap.add_argument('--skip', action='append', metavar='NAME', default=[],
                    help='leave folders of this name alone anywhere (repeatable), e.g. Github.WardBeckSystems')
    ap.add_argument('--skin-only', action='store_true',
                    help='only (re)link the skin, no page script: to restyle an already built site/ in place')
    ap.add_argument('--dry-run', action='store_true', help='count the pages it would change; write nothing')
    a = ap.parse_args()

    root = os.path.abspath(a.root)
    if not os.path.isdir(root):
        sys.exit(f'not a folder: {root}')
    skip = SKIP | set(a.skip)
    tops = []
    for d in a.only or ['.']:
        p = os.path.abspath(os.path.join(root, d))
        if os.path.commonpath([root, p]) != root or not os.path.exists(p):
            sys.exit(f'--only {d}: not a folder or page inside {root}')
        tops.append(p)

    scan_src, skin_src = os.path.join(HERE, 'wbs_scan.js'), os.path.join(HERE, 'wbs_skin.css')
    ver, sver = sha8(scan_src), sha8(skin_src)   # a changed script loads fresh
    cat = os.path.join(root, '_catalog')
    for src in (scan_src, skin_src):
        dst = os.path.join(cat, os.path.basename(src))
        if same(src, dst):
            continue
        if a.dry_run:
            print(f'would copy {os.path.basename(src)} -> {dst}')
        else:
            os.makedirs(cat, exist_ok=True)
            shutil.copy(src, dst)

    n = 0
    for top in tops:
        walk = [(os.path.dirname(top), [], [os.path.basename(top)])] if os.path.isfile(top) else os.walk(top)
        for d, dirs, files in walk:
            dirs[:] = [x for x in dirs if x not in skip and not x.startswith('_old_')]
            for f in files:
                if not f.endswith('.html') or f.endswith('_template.html'):   # templates are filled in by other scripts
                    continue
                p = os.path.join(d, f)
                try:
                    with open(p, encoding='utf-8') as fh:
                        s = fh.read()
                except (OSError, UnicodeDecodeError):
                    continue
                if '</body>' not in s or 'data-no-chrome' in s[:400]:   # pages that opt out (the video editor)
                    continue
                back = os.path.relpath(root, d).replace(os.sep, '/')
                up = '' if back == '.' else back + '/'
                t = chrome(s, up, ver, sver, a.skin_only)
                if t == s:
                    continue
                n += 1
                if a.dry_run:
                    if n <= 20:
                        print('would change', os.path.relpath(p, root))
                else:
                    with open(p, 'w', encoding='utf-8') as fh:
                        fh.write(t)
    print(f'page chrome {"would be added to" if a.dry_run else "added to"} {n} pages')


if __name__ == '__main__':
    main()
