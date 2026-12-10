#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Give every archive folder an index.html, so a folder link works on GitHub Pages (Pages does not list folders).

Walks the archive trees under ROOT (TREES: Consoles, Modules, Products, DOCUMENTS, PHOTOS, ADVERTISEMENTS, YOU_TUBE,
PARTS, Engineering, PAGES, WEBSITE HISTORY, _inbox; a tree that is not there is skipped). Each page shows the way down
to it (breadcrumbs), its sub-folders with how many files each holds, and its files, each opening in the viewer, with
its year (YYYY|n) where the name starts with one. A module folder shows its own front panel (MECHANICAL/<M> - front
panel.svg) and its files grouped by kind folder (tools/module_layout.py KINDS); a category shows its modules as panel
cards. A converted board's folder (board.json, written by tools/engineering/link_subassemblies.py) gets a line linking
its sub-assembly repo. Folders that already have a page of their own (a model's or job's page from make_html.py, the
advertisements timeline) are left alone; a page this script wrote before (it carries
<meta name="generator" content="folder_index.py">) is written again from scratch. Files on the ban list
(data/banned.json), notes (.md), JSON and traced DXF copies are not listed; plugin/, target/ and node_modules/ are
not walked.

Reads:   the folders under ROOT/<tree>; data/banned.json; tools/module_names.tsv (module functions); board.json
Writes:  ROOT/<tree>/**/index.html, only where there is none or where this script wrote the old one
Status:  active (run_all.sh at the root with --tree PAGES, before page_chrome.py; folder_watch.py also runs it)
Rerun:   idempotent, but every page it ever wrote is rewritten WITHOUT the skin link and page script that
         page_chrome.py adds afterwards. On 2026-12-06 a run on the repo root rewrote every folder page there and
         dropped their skin; page_chrome.py had to put it back. So: scope it with --tree, and always run
         page_chrome.py on the same folders right after.
Needs:   standard library only; tools/module_layout.py

ROOT is the folder the trees sit in, and the folder the pages' links climb back to (index.html, viewer.html,
WBS_Logo.svg). The published site is the WBSps.ca repo root; of its trees only PAGES/ is still a folder of the root
(Engineering/ was emptied into the repos and YOU_TUBE/ is a submodule, 2026-12-06), so run_all.sh runs it as
`folder_index.py . --tree PAGES`, then page_chrome.py --only PAGES/index.html (root mode). Pass WBSps.ca/2026, the
pipeline's untracked working tree, to refresh the working tree's own folder pages.

Usage:
    python3 tools/pipeline/folder_index.py --help
    python3 tools/pipeline/folder_index.py . --tree PAGES --dry-run   # how many pages it would write, nothing written
    python3 tools/pipeline/folder_index.py . --tree PAGES             # rewrite PAGES/index.html at the site root (run_all.sh)
    python3 tools/pipeline/folder_index.py 2026                       # every tree under the 2026 working tree

Tutorial:
    1. Decide which folders changed and limit the run to their trees: --tree NAME (repeatable, top-level folder names
       under ROOT). Without --tree every tree in TREES is walked.
    2. Run with --dry-run and read the count. Thousands when you expected tens means the scope is too wide.
    3. Run it for real, then at once give the same folders their chrome back:
           python3 tools/pipeline/page_chrome.py . --only Engineering
       (page_chrome.py must use the same ROOT and the same folders.)
    4. Open a rewritten page (e.g. a board under Engineering/PCB/): breadcrumbs, files, the sub-assembly line, and the
       front-panel skin from page_chrome.py.
    5. git diff --stat: only the folders you meant should have changed. Commit those paths only.

Related: tools/pipeline/page_chrome.py, tools/pipeline/folder_watch.py, tools/pipeline/make_html.py,
         tools/engineering/link_subassemblies.py, tools/module_layout.py, tools/pipeline/run_all.sh
"""
import argparse
import html
import json
import os
import re
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import KINDS, module_dir_of   # module files: note in <M>/OCR/, files in kind folders; elsewhere beside the file

ROOT = ''   # set by main(): the folder the trees sit in
HERE = os.path.dirname(os.path.abspath(__file__))
TREES = ('Consoles', 'Modules', 'Products', 'DOCUMENTS', 'PHOTOS', 'ADVERTISEMENTS', 'YOU_TUBE', 'PARTS', 'Engineering', 'PAGES',
         'WEBSITE HISTORY', '_inbox')
MARK = '<meta name="generator" content="folder_index.py">'
SKIP = re.compile(r'\.(md|json)$|^index\.html$| \(traced\)\.dxf$|^\.')
e = html.escape


def _names():   # tools/module_names.tsv: module → its function
    try:
        rows = open(os.path.join(HERE, '..', '..', 'tools', 'module_names.tsv'), encoding='utf-8').read().splitlines()
    except OSError:
        return {}
    return dict(r.split('\t', 1) for r in rows if '\t' in r and not r.startswith('#'))


NAMES = {}   # module → its function, filled by main() from _names()


def panel_of(d):
    """A module folder's front panel as vectors (tools/make_panels.py), or None."""
    f = os.path.join(d, 'MECHANICAL', f'{os.path.basename(d)} - front panel.svg')
    return f if os.path.exists(f) else None


def panel_cards(root, dirs, href=''):
    """The module folders among dirs as cards: each module's own front panel, its code and function."""
    out = []
    for d, n in dirs:
        if not panel_of(os.path.join(root, d)):
            continue
        u = href + quote(d) + '/'
        out.append(f'<a class="pc" href="{u}"><img loading="lazy" src="{u}MECHANICAL/{quote(d + " - front panel.svg")}" alt="{e(d)} front panel">'
                   f'<b>{e(d)}</b>' + (f'<small>{e(NAMES[d])}</small>' if NAMES.get(d) else '') + '</a>')
    return f'<div class="pcs">{"".join(out)}</div>' if out else ''


def banned():
    try:
        with open(os.path.join(HERE, 'data', 'banned.json'), encoding='utf-8') as f:
            b = json.load(f).get('files', [])
    except (OSError, ValueError):
        return set()
    return {f.get('path') for f in b if f.get('path')}


def is_ocr(d):
    """A module's OCR/ folder (tools/module_layout.py): it holds only the notes, so its notes are its files."""
    return os.path.basename(d) == 'OCR' and module_dir_of(os.path.join(d, 'x')) == os.path.dirname(d).replace(os.sep, '/')


def listed(d, f):
    return f.endswith('.md') and f != 'index.html' and not f.startswith('.') if is_ocr(d) else not SKIP.search(f)


def count(d):   # the archive's files; notes count only as the OCR folder's own files
    return sum(1 for r, _, fs in os.walk(d) for f in fs if (listed(r, f) if is_ocr(d) else not SKIP.search(f)))


def page(rel, dirs, files, back, groups=()):
    crumbs, acc = [f'<a href="{back}index.html">Index</a>'], ''
    for part in rel.split('/'):
        acc = f'{acc}/{part}' if acc else part
        crumbs.append(f'<a href="{back}{quote(acc)}/">{e(part)}</a>')
    root = os.path.join(ROOT, rel)
    cards = panel_cards(root, dirs)
    if panel_of(root):   # a module folder: its own front panel first
        cards = (f'<a class="pc one" href="{back}viewer.html?f={quote(rel + "/MECHANICAL/" + os.path.basename(root) + " - front panel.svg")}">'
                 f'<img src="MECHANICAL/{quote(os.path.basename(root) + " - front panel.svg")}" alt="{e(os.path.basename(root))} front panel">'
                 + (f'<small>{e(NAMES[os.path.basename(root)])}</small>' if NAMES.get(os.path.basename(root)) else '') + '</a>')
    if cards:   # a category: its modules by their front panels, other folders listed
        dirs = [(d, n) for d, n in dirs if not panel_of(os.path.join(root, d))]
    elif rel == 'Modules':   # every category with its modules' front panels
        cards = ''.join(f'<h2><a href="{quote(d)}/">{e(d)}</a> <small>{n} files</small></h2>'
                        + panel_cards(os.path.join(root, d), [(m, 0) for m in sorted(os.listdir(os.path.join(root, d)))], quote(d) + '/')
                        for d, n in dirs)
        dirs = []
    sub = ''.join(f'<li><a href="{quote(d)}/">{e(d)}/</a> <small>{n} file{"s" * (n != 1)}</small></li>' for d, n in dirs)
    fl = ''.join(f'<li><a href="{back}viewer.html?f={quote(rel + "/" + f)}">{e(f)}</a>'
                 + (f' <small>{y}|{int(y) - 1967}</small>' if (y := (re.match(r'((?:19|20)\d\d) - ', f) or [None, None])[1]) else '') + '</li>'
                 for f in files)
    sa = ''   # a converted board: its sub-assembly's repo (tools/engineering/link_subassemblies.py → board.json)
    try:
        with open(os.path.join(root, 'board.json'), encoding='utf-8') as f:
            s = json.load(f).get('subassembly')
        if s:
            sa = f'<p>Sub-assembly <a href="{e(s["url"])}">{e(s["sa"] + (" · " + s["title"] if s["title"] else ""))}</a></p>'
    except (OSError, ValueError):
        pass
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{MARK}
<title>{e(rel.split('/')[-1])} · WBSps.ca Archive</title><link rel="icon" href="{back}WBS_Logo.svg">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">
<style>:root{{--desk:#2b2a27;--paper:#fbfaf4;--ink:#1f1e1c;--faint:#6d6a63;--rule:#cfcabc;--link:#1f3f6b;--hl:#efe9d2}}*{{box-sizing:border-box}}
html{{background:var(--desk)}}body{{margin:0;padding:28px 16px 60px;color:var(--ink);font:15px/1.55 "Courier Prime","Courier New",Courier,monospace}}
.sheet{{position:relative;max-width:8.5in;margin:0 auto;background:var(--paper);padding:clamp(20px,6vw,64px) clamp(16px,6vw,72px) 48px;box-shadow:0 1px 0 #d8d4c6,0 18px 40px rgba(0,0,0,.5)}}
a{{color:var(--link);text-underline-offset:3px}}a:hover{{background:var(--hl)}}.crumbs{{display:flex;flex-wrap:wrap;gap:4px 10px;margin-bottom:18px}}
.crumbs a+a::before{{content:"/ ";color:var(--faint)}}h1{{font-size:20px;margin:0 0 14px;text-transform:uppercase;text-decoration:underline;text-underline-offset:5px}}
h2{{font-size:15px;margin:22px 0 6px;text-transform:uppercase;text-decoration:underline}}ul{{list-style:none;margin:0;padding:0}}li{{padding:2px 0;border-bottom:1px dotted var(--rule);word-break:break-word}}
small{{color:var(--faint)}}.pcs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:14px 10px;margin:8px 0 18px}}
.pc{{display:flex;flex-direction:column;align-items:center;text-decoration:none;color:var(--ink);font-size:12px;line-height:1.25;text-align:center}}
.pc img{{width:100%;height:230px;object-fit:contain;background:#fff;border:1px solid var(--rule);margin-bottom:4px}}.pc:hover{{background:var(--hl)}}
.pc small{{font-size:10.5px}}.pc.one{{width:130px;margin:4px 0 14px}}.pc.one img{{height:auto;max-height:420px}}.foot{{margin-top:30px;text-align:center;color:var(--faint);font-size:13px}}</style></head><body><article class="sheet">
<div class="crumbs">{"".join(crumbs)}</div><h1>{e(rel.split('/')[-1])}</h1>{sa}
{cards}{f'<h2>Folders ({len(dirs)})</h2><ul>{sub}</ul>' if dirs else ''}{f'<h2>Files ({len(files)})</h2><ul>{fl}</ul>' if files else ''}{''.join(groups)}
<div class="foot">An archive by Anthony Peter Kuzub · <a href="https://wbsps.ca">WBSps.ca</a></div>
</article></body></html>
'''


def page_group(rel, k, files, back):
    """One kind folder of a module, its files listed as the folder's own page lists them."""
    fl = ''.join(f'<li><a href="{back}viewer.html?f={quote(rel + "/" + k + "/" + f)}">{e(f)}</a></li>' for f in files)
    return f'<h2><a href="{quote(k)}/">{k}</a> ({len(files)})</h2><ul>{fl}</ul>'


def main():
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root', help='the folder the trees sit in: 2026 (run_all.sh) or the WBSps.ca repo root')
    ap.add_argument('--tree', action='append', metavar='NAME', choices=TREES,
                    help='only this top-level tree (repeatable); default every tree in TREES')
    ap.add_argument('--dry-run', action='store_true', help='count the pages it would write, write nothing')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    NAMES.update(_names())
    ban, n = banned(), 0
    for tree in a.tree or TREES:
        top = os.path.join(ROOT, tree)
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            # code trees (a module's SOFTWARE/plugin crate, its build output) keep no archive pages
            dirs[:] = sorted(d for d in dirs if not d.startswith(('.', '_old_')) and d not in ('plugin', 'target', 'node_modules'))
            idx = os.path.join(root, 'index.html')
            if os.path.exists(idx):
                with open(idx, encoding='utf-8', errors='replace') as f:
                    if MARK not in f.read(600):
                        continue   # a real page (a model's, a job's, the ads timeline)
            n += 1
            if a.dry_run:
                continue
            rel = os.path.relpath(root, ROOT).replace(os.sep, '/')
            back = '../' * (rel.count('/') + 1)
            fs = sorted(f for f in files if listed(root, f) and f'{rel}/{f}' not in ban)
            # a module folder in kind folders: its files listed under each kind folder (KINDS: SCHEMATICS … OCR)
            kinds = [d for d in KINDS if d in dirs] if module_dir_of(os.path.join(root, 'x', 'x')) == root.replace(os.sep, '/') else []
            groups = []
            for k in kinds:
                kf = sorted(f for f in os.listdir(os.path.join(root, k)) if listed(os.path.join(root, k), f) and f'{rel}/{k}/{f}' not in ban)
                groups.append(page_group(rel, k, kf, back))
            with open(idx, 'w', encoding='utf-8') as f:
                f.write(page(rel, [(d, count(os.path.join(root, d))) for d in dirs if d not in kinds], fs, back, groups))
    print(f'folder index pages{" (dry run: would write)" if a.dry_run else ""}: {n}')


if __name__ == '__main__':
    main()
