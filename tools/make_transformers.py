#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""The Transformers repo (WardBeckSystems/Transformers): every Ward-Beck transformer type, a folder each.

It reads the three transformer registers (PAGES/Register-*-transformers-*.md): for each type its title, year, who drew
it, the modules it is used in and its drawings. Each type gets a folder with its drawings copied in (the picture and
its .md note beside it) and a README; the repo README gets a table of every type, and FOOTPRINTS/ the PCB pad
footprints. Pictures are found in the repo clones first (tools/wbs_home.py), then the site, then 2026/. Copied, not
moved: the originals stay. No empty folders.
    Transformers/60-n Input/60-14/    Transformers/70-n Output/70-8/    Transformers/80-n Power/80-10/
    Transformers/FOOTPRINTS/

Reads:   PAGES/Register-Input-transformers-60-n.md, -Output-transformers-70-n.md, -Power-transformers-80-n.md; the
         pictures they link (repo clones, the site, 2026/) and their .md notes; 2026/PARTS/Footprints/Transformer
         #footprint/; tools/module.gitignore
Writes:  in the Transformers clone: <group>/<type>/README.md and the drawings (+ .md notes), FOOTPRINTS/, README.md,
         .gitignore (only when missing)
Status:  active (built 2026-11-27; rerun when a register gains a type or a drawing)
Rerun:   safe: READMEs rewritten; a drawing or note already there is not copied again; footprints are copied over
Needs:   standard library

Usage:
    python3 tools/make_transformers.py --help
    python3 tools/make_transformers.py --dry-run          # every type, its drawings found and where used; nothing written
    python3 tools/make_transformers.py                    # build the Transformers clone's folders and READMEs

Tutorial:
    1. Run --dry-run: each line is a type with the number of drawings found; a type with 0 drawings has links in
       the register that no longer resolve (fix the register's links, e.g. with tools/relink_media.py).
    2. Run it, then look at the clone's README.md and one type's folder.
    3. Commit and push inside the Transformers clone (tools/wbs_home.py repo_dir('Transformers')).

Related: tools/wbs_home.py, PAGES/Transformers.html, tools/make_subassemblies.py
"""
import argparse
import os
import re
import shutil
import sys
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = wbs_home.HOME   # the official local copy of every repo
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
GROUPS = [('Input-transformers-60-n', '60-n Input', 'input transformers'),
          ('Output-transformers-70-n', '70-n Output', 'output transformers'),
          ('Power-transformers-80-n', '80-n Power', 'power transformers')]
FOOT = os.path.join(TOP, '2026', 'PARTS', 'Footprints', 'Transformer #footprint')


def find_picture(rel):
    """A register link (from PAGES/) -> the picture's file now: the repo clone first, then the site."""
    p = os.path.normpath(os.path.join('PAGES', unquote(rel))).replace(os.sep, '/')
    first, _, rest = p.partition('/')
    clone = os.path.join(wbs_home.repo_dir(first), rest) if first in wbs_home.repos() else os.path.join(G, p)
    for c in (clone, os.path.join(TOP, p), os.path.join(TOP, '2026', p)):
        if os.path.isfile(c):
            return c, p
    return None, p


def main():
    ap = argparse.ArgumentParser(description='Build the Transformers repo clone from the transformer registers.')
    ap.add_argument('--dry-run', action='store_true', help='list every type and its drawings, write nothing')
    dry = ap.parse_args().dry_run
    OUT = wbs_home.repo_dir('Transformers')   # the clone, wherever it is
    top = ['# Transformers', '', "Ward-Beck Systems' own transformers: 60-n input, 70-n output and 80-n power types, "
           'their drawings and the modules each is used in. One folder per type.', '']
    total = pics = 0
    for reg, folder, what in GROUPS:
        with open(os.path.join(TOP, 'WBSps.ca', 'PAGES', f'Register-{reg}.md'), encoding='utf-8') as fh:
            t = fh.read()
        top += [f'## {folder} ({what})', '', '| Type | Title | Year | Used in |', '|---|---|---|---|']
        for blk in re.split(r'(?m)^<a id="[^"]+"></a>\s*$', t)[1:]:
            m = re.search(r'^### (\d\d-\w+) — (.*)$', blk, re.M)
            if not m:
                continue
            typ, title = m.group(1), m.group(2)
            title = re.sub(rf'^{re.escape(typ)}\s*/?\s*|\s*/\s*TYPE\s+{re.escape(typ)}$|\s+{re.escape(typ)}\b', ' ', title).strip(' /')
            year = (re.search(r'\[(\d{4})\\?\|', blk) or [None, ''])[1]
            drawn = ', '.join(re.findall(r'drawn \[([^\]]+)\]', blk))
            # every link on the Used in line: the register links each module to its clone now, not to a .md page
            used = re.findall(r'\[([^\]]+)\]\([^)]+\)', (re.search(r'^Used in: (.*)$', blk, re.M) or [None, ''])[1])
            d = os.path.join(OUT, folder, typ)
            files = []
            for name, href in re.findall(r'\[([^\]]+\.(?:jpg|jpeg|png|pdf|tif|tiff))\]\(([^)]+)\)', blk, re.I):
                src, p = find_picture(href)
                if src:
                    files.append((name, src, p))
            total += 1
            top.append(f'| [{typ}]({quote_path(folder)}/{typ}/) | {title.title()} | {year} | {", ".join(used)} |')
            if dry:
                print(f'{folder}/{typ}: {title} · {len(files)} drawings · used in {",".join(used)[:50]}')
                continue
            os.makedirs(d, exist_ok=True)
            lines = [f'# {typ} · {title.title()}', '', f'Ward-Beck Systems {what[:-1]} type {typ}' +
                     (f', {year}' if year else '') + (f', drawn by {drawn}' if drawn else '') + '.', '']
            if used:
                lines += ['## Used in', '', ' · '.join(f'[{u}]({SITE}PAGES/{u}.html)' for u in used), '']
            if files:
                lines += ['## Drawings', '']
            for name, src, p in files:
                dst = os.path.join(d, name)
                if not os.path.exists(dst):
                    shutil.copy2(src, dst)
                    pics += 1
                for note in (os.path.join(TOP, p + '.md'), os.path.join(TOP, '2026', p + '.md')):   # its note beside it
                    if os.path.isfile(note) and not os.path.exists(dst + '.md'):
                        shutil.copy2(note, dst + '.md')
                        break
                lines.append(f'![{name}]({quote_path(name)})  ')
                lines.append(f'[{name}]({quote_path(name)}) · [note]({quote_path(name)}.md)' if os.path.exists(dst + '.md') else '')
            with open(os.path.join(d, 'README.md'), 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(lines + ['']))
        top.append('')
    if os.path.isdir(FOOT) and not dry:
        dst = os.path.join(OUT, 'FOOTPRINTS')
        os.makedirs(dst, exist_ok=True)
        for f in os.listdir(FOOT):
            if f != 'index.html' and os.path.isfile(os.path.join(FOOT, f)):
                shutil.copy2(os.path.join(FOOT, f), dst)
        top += ['## Footprints', '', '[FOOTPRINTS/](FOOTPRINTS/): PCB pad footprints for the transformers.', '']
    top += ['---', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca) · archive by Anthony Peter Kuzub · '
            '[WBSps.ca](https://WBSps.ca)', '']
    if not dry:
        with open(os.path.join(OUT, 'README.md'), 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(top))
        gi = os.path.join(TOP, 'tools', 'module.gitignore')
        if os.path.exists(gi) and not os.path.exists(os.path.join(OUT, '.gitignore')):
            shutil.copy2(gi, os.path.join(OUT, '.gitignore'))
    print(f'{total} transformer types, {pics} drawings copied' + (' (dry run)' if dry else f' -> {OUT}'))


def quote_path(s):
    """A file name as a markdown link target (spaces and brackets escaped)."""
    return s.replace(' ', '%20').replace('(', '%28').replace(')', '%29')


if __name__ == '__main__':
    main()
