#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Write the README.md of each module repo: its folders, its data, and every picture shown from Google Drive.

For a module folder (2026/Modules/<CAT>/<M>, a link into the module's clone; a clone path is turned into that link):
the title (module_repo_names.title), the first year in its file names, a link to its wiki page, a table of the kind
folders that hold something (tools/module_layout.py), the forum, Specifications and Circuit description block
(between <!-- module data --> markers), then a section per kind: every picture and PDF as a Drive thumbnail linked to
its Drive copy (from 2026/_catalog/drive, made by make_drive_links.py; files shared privately listed as links, files
not on Drive left out), the RTO-144 pin table from RTO.json, the KiCad and SOFTWARE files. Web thumbnails (<x>_small
beside <x>) and traced copies are not shown. With --insert, only the data block is put into a README already in a
clone. readme(), load_drive() and pin_table() are also used by regen_module_readmes.py and pinout_build.py.

Reads:   the module folders (tools/modules_home.py) and their files: RTO.json, Specifications.json,
         CircuitDescription.json, FORUM.md, LISTINGS/README.md, RUMBLINGS.md, OCR/; 2026/_catalog/drive/*.json (Drive ids)
Writes:  <module>/README.md (whole; with --insert only the block between the module-data markers)
Status:  active (also a library: imported by tools/regen_module_readmes.py and tools/pinout_build.py)
Rerun:   safe: each README is rewritten from the module's files; --insert replaces its own block
Needs:   standard library only

Usage:
    python3 tools/make_module_readmes.py --help
    python3 tools/make_module_readmes.py 2026/Modules/AMPLIFIERS/M124        # one module's README
    python3 tools/make_module_readmes.py --insert <clone> ...               # only the forum/specs/circuit block
    python3 tools/make_module_readmes.py                                    # every module's README

Tutorial:
    1. Refresh what the README shows first: the Drive map (tools/pipeline/make_drive_links.py), RTO.json
       (tools/pinout_build.py), Specifications.json / CircuitDescription.json (tools/module_specs.py), FORUM.md
       (tools/forum_quotes.py).
    2. Run it for one module and read the README on GitHub's preview or a markdown viewer: thumbnails load, the
       counts in the folder table match the folders.
    3. For every module use tools/regen_module_readmes.py (it also commits and pushes each clone).
    4. Otherwise commit and push in each clone, then record its gitlink in WBSps.ca with an explicit path.

Related: tools/regen_module_readmes.py, tools/module_layout.py, tools/modules_home.py, tools/pinout_build.py,
         tools/forum_quotes.py, tools/module_specs.py
"""
import argparse
import glob
import json
import os
import re
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import module_repo_names  # noqa: E402
from module_layout import KINDS, module_files  # noqa: E402
from sort_module_folders import ABOUT  # noqa: E402
import modules_home  # noqa: E402  the module folders (2026/Modules/<CAT>/<M> links -> the clones)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y2026 = os.path.join(ROOT, '2026')
SITE = 'https://wardbecksystems.github.io/WBSps.ca'
IMG = ('.jpg', '.jpeg', '.png', '.gif', '.webp', '.tif', '.tiff', '.bmp')
COLS = 3
SMALL = re.compile(r'_small$', re.I)


def thumbnail_of_shown(name, names):
    """A '<x>_small' copy whose full-size '<x>' is also in the folder: a web thumbnail, not shown."""
    stem = os.path.splitext(name)[0]
    base = SMALL.sub('', stem)
    return base != stem and any(os.path.splitext(n)[0] == base for n in names)


def load_drive():
    m = {}
    for f in glob.glob(os.path.join(Y2026, '_catalog', 'drive', '*.json')):
        with open(f, encoding='utf-8') as fh:
            m.update(json.load(fh))
    return m


def year_tag(y):
    return f'{y}|{int(y) - 1967}'   # house style: YYYY|n, n counted from 1967


def drive_view(d):
    url = f'https://drive.google.com/file/d/{d[0]}/view'
    return url + (f'?resourcekey={quote(d[1])}' if len(d) > 1 and d[1] else '')


def drive_thumb(d):
    url = f'https://drive.google.com/thumbnail?sz=w480&id={d[0]}'
    return url + (f'&resourcekey={quote(d[1])}' if len(d) > 1 and d[1] else '')


def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def caption(name, module):
    stem = os.path.splitext(name)[0]
    m = re.match(r'^(\d{4}) - (.*)$', stem)
    year, rest = (m.group(1), m.group(2)) if m else (None, stem)
    rest = re.sub(r'^' + re.escape(module) + r' - ', '', rest)
    return (year_tag(year) + ' · ' if year else '') + rest


SECTIONS = (('PHOTOS', 'Photos'), ('MECHANICAL', 'Mechanical'), ('SCHEMATICS', 'Schematics'), ('PINOUTS', 'Pinouts'),
            ('MANUALS', 'Manuals and documents'))
SHOWN = IMG + ('.pdf',)
SHORT = {'SCHEMATICS': 'electrical drawings: schematics, functional diagrams, component layouts, wiring',
         'MECHANICAL': 'front panels, cover plates, metalwork, assemblies; the front panel as vectors',
         'PINOUTS': 'the RTO-144 connector: connection sheets, connector layouts, rear views',
         'MANUALS': 'manuals, manual pages, price lists, brochures, documents',
         'PHOTOS': 'photographs of the module',
         'SOFTWARE': 'program listings, firmware, the plugin',
         'KICAD': 'KiCad schematics traced from the drawings, the symbol, PCB projects',
         'OCR': 'the note of every file: date, origin, title block, OCR text'}


def grid(cells):
    out = ['<table>']
    for i in range(0, len(cells), COLS):
        out.append('<tr>' + ''.join(cells[i:i + COLS]) + '</tr>')
    return out + ['</table>', '']


def rel_url(path):
    return quote(path.replace(os.sep, '/'), safe='/()')


def pin_table(moddir):
    f = os.path.join(moddir, 'RTO.json')
    if not os.path.exists(f):
        return []
    d = json.load(open(f, encoding='utf-8'))
    if d.get('built_from'):
        return pin_table_pictures(d)
    out = ['## RTO-144 pinout', '',
           f'{d.get("contacts") or "RTO-144 edge connector"}' + (f'; checked against {d["verified"]}' if d.get('verified') else '') +
           ('. Read from the module\'s own documents (no RTO-144 sheet yet).' if d.get('derived') else '.') +
           ' Every contact, with where it was read: [`RTO.json`](RTO.json).', '',
           '| Pin | Signal | Kind | Pair | Confidence |', '|---|---|---|---|---|']
    for p in d.get('pins', []):
        pair = (p.get('pair') or '') + (f' {p["polarity"]}' if p.get('polarity') else '')
        out.append(f'| {p.get("pin") or ""} | {esc(p.get("signal") or "")} | {p.get("kind") or ""} | {pair.strip()} | '
                   f'{p.get("confidence") or ""} |')
    if d.get('straps'):
        out += ['', '**Straps:** ' + ' · '.join(f'{esc(j.get("function") or "")}: {j.get("designation") or ""}'
                                                 for j in d['straps'])]
    return out + ['']


def pin_table_pictures(d):
    """RTO.json built from the pinout pictures (tools/pinout_build.py)."""
    b = d['built_from']
    n = len(b.get('pictures') or [])
    line = f'Read from {n} pinout picture{"s" if n != 1 else ""} (each its own `.pinout.json` beside it)'
    if b.get('sheet_agrees'):
        line += f'; the RTO-144 sheet agrees on {b["sheet_agrees"]} contacts'
    if d.get('conflicts'):
        line += f'; {len(d["conflicts"])} to check (`conflicts`)'
    out = ['## RTO-144 pinout', '', line + '. Every contact, with where it was read: [`RTO.json`](RTO.json). How a picture '
           'becomes this table: [the pinout decision tree](https://github.com/WardBeckSystems/WBSps.ca/blob/main/2026/Engineering/PINOUTS.md).', '']
    if d.get('to_check'):
        out += ['**To check:**', ''] + [f"- {esc(c['what'])}{' ' + esc(c['pin']) if c.get('pin') else ''}: {esc(c['detail'])}"
                                        for c in d['to_check']] + ['']
    if d.get('inserts'):
        out += ['**Inserts:** ' + ' · '.join(f'{esc(i.get("name") or "")}: {esc(i.get("send") or "?")} → {esc(i.get("return") or "?")}'
                                             for i in d['inserts']), '']
    out += ['| Pin | Signal | Kind | Port | Confidence |', '|---|---|---|---|---|']
    for p in d.get('pins', []):
        port = (p.get('port') or '') + (f' {p["polarity"]}' if p.get('polarity') else '')
        out.append(f'| {p.get("ref") or p.get("pin") or ""} | {esc(p.get("signal") or "")} | {p.get("kind") or ""} | '
                   f'{esc(port.strip())} | {p.get("confidence") or ""} |')
    if d.get('straps'):
        out += ['', '**Straps:** ' + ' · '.join(f'{esc(s.get("name") or "")}: {" ".join(s.get("pins") or [])}' for s in d['straps'])]
    return out + ['']


def spec_section(moddir):
    """Specifications.json (tools/module_specs.py) as a table: the technical data sheet, line by line."""
    f = os.path.join(moddir, 'Specifications.json')
    if not os.path.exists(f):
        return []
    d = json.load(open(f, encoding='utf-8'))
    src = d['source']
    out = ['## Specifications', '',
           f'From the technical data sheet: [{esc(os.path.basename(src["file"]))}]({rel_url(src["file"])}) page {src["page"]} '
           f'(read by OCR; check against the page). As data: [`Specifications.json`](Specifications.json).', '',
           '| | |', '|---|---|']
    for x in d['specifications']:
        cell = lambda t: esc(t).replace('|', '\\|')
        out.append(f'| **{cell(x["name"])}** | {cell(x.get("text", ""))} |')
        for it in x.get('items', []):
            out.append(f'| &nbsp;&nbsp;{cell(it["name"])} | {cell(it.get("text", ""))} |')
    return out + ['']


def circuit_section(moddir):
    """CircuitDescription.json (tools/module_specs.py): the manual's circuit description, folded."""
    f = os.path.join(moddir, 'CircuitDescription.json')
    if not os.path.exists(f):
        return []
    d = json.load(open(f, encoding='utf-8'))
    src = d['source']
    pages = src['pages']
    pg = f'pages {pages[0]}-{pages[-1]}' if len(pages) > 1 else f'page {pages[0]}'
    out = ['## Circuit description', '',
           f'From [{esc(os.path.basename(src["file"]))}]({rel_url(src["file"])}) {pg} (read by OCR; check against the pages). '
           f'As data: [`CircuitDescription.json`](CircuitDescription.json).', '', '<details><summary>Read it</summary>', '']
    for sec in d['sections']:
        if sec.get('heading'):
            out += [f'**{esc(sec["heading"])}**', '']
        out += [esc(p) + '\n' for p in sec['paragraphs']]
    return out + ['</details>', '']


def forum_line(moddir):
    f = os.path.join(moddir, 'FORUM.md')
    if not os.path.exists(f):
        return []
    n = sum(1 for l in open(f, encoding='utf-8') if l.startswith('## '))
    return [f'**On the WBSps forum (2006|39 - 2014|47):** [{n} topic{"s" * (n != 1)}](FORUM.md): what owners and technicians said about it.', '']


def listings_line(moddir):
    """The module's LISTINGS/ folder (2027/tools/Filtered Growth/push_growth.py): times it came up for sale."""
    f = os.path.join(moddir, 'LISTINGS', 'README.md')
    if not os.path.exists(f):
        return []
    n = sum(1 for l in open(f, encoding='utf-8') if l.startswith('## '))
    return [f'**For sale:** [{n} listing{"s" * (n != 1)}](LISTINGS/README.md) seen on eBay, Reverb and Facebook Marketplace: '
            'pictures at full size, price, place and date.', '']


def rumblings_line(moddir):
    """The module's RUMBLINGS.md (tools/factory_rumblings.py): the Beck family's answers about it and the factory."""
    f = os.path.join(moddir, 'RUMBLINGS.md')
    if not os.path.exists(f):
        return []
    n = sum(1 for l in open(f, encoding='utf-8') if l.startswith('### '))
    return [f'**Rumblings from the factory:** [{n} answer{"s" * (n != 1)}](RUMBLINGS.md) from the Beck family: '
            'how it was made, bought and looked after.', '']


PLUGIN_LINE = ('**Plugin (VST3 / CLAP / standalone):** [manual](SOFTWARE/plugin/MANUAL.md), with the panel and every '
               'control explained · [download and build](SOFTWARE/plugin/README.md)')


def readme(moddir, drive):
    rel = os.path.relpath(moddir, Y2026)                 # Modules/<CAT>/<M>
    _, cat, mod = rel.split(os.sep)
    files = module_files(moddir)
    years = sorted({n[:4] for _, n, _ in files if re.match(r'^\d{4} - ', n)})
    out = [f'# {module_repo_names.title(mod)} · {cat.title().replace("-", " ")}', '']
    out.append(f'Ward-Beck Systems {mod}' + (f', {year_tag(years[0])}' if years else '') +
               f'. Wiki page: [{mod} on WBSps.ca]({SITE}/PAGES/{quote(mod)}.html)')
    # the module's plugin and its manual, on the repo's home page (user, 2026-12-09: "be sure each manual.md is on the
    # github of the module")
    if os.path.exists(os.path.join(moddir, 'SOFTWARE', 'plugin', 'MANUAL.md')):
        out += ['', PLUGIN_LINE]
    out += ['', '| Folder | What is in it | Files |', '|---|---|---|']
    for k in KINDS:
        n = sum(1 for kk, _, _ in files if kk == k) if k != 'OCR' else \
            len([x for x in os.listdir(os.path.join(moddir, 'OCR')) if x.endswith('.md') and x != 'README.md']) \
            if os.path.isdir(os.path.join(moddir, 'OCR')) else 0
        if n:   # an empty folder is not data: only the folders that hold something
            out.append(f'| [{k}/]({k}/) | {SHORT[k]} | {n} |')
    out.append('')
    block = forum_line(moddir) + listings_line(moddir) + rumblings_line(moddir) + spec_section(moddir) + circuit_section(moddir)
    out += ([BEGIN, ''] + block + [END, ''] if block else [])
    total = missing = 0
    for k, title in SECTIONS:
        names = {n for kk, n, _ in files if kk == k}
        shown = sorted((n, p) for kk, n, p in files if kk == k and os.path.splitext(n)[1].lower() in SHOWN
                       and '(traced)' not in n and not thumbnail_of_shown(n, names))
        if not shown:
            continue
        cells, private, miss = [], [], []
        for n, p in shown:
            d = drive.get(os.path.relpath(p, Y2026).replace(os.sep, '/'))
            stem = os.path.splitext(n)[0]
            vec = f'{stem} (EXTRACTED).svg'
            extra = f' · <a href="{rel_url(k + "/" + vec)}">vectors</a>' if vec in names else ''
            if not d:
                miss.append(n)
                continue
            if len(d) < 3 or not d[2]:
                private.append((n, d))
                continue
            cells.append(f'<td align="center" valign="top" width="33%"><a href="{drive_view(d)}" title="Open on Google Drive">'
                         f'<img src="{drive_thumb(d)}" width="240" alt="{esc(n)}"></a><br><sub>{esc(caption(n, mod))}{extra}</sub></td>')
        out += [f'## {title}', '', f'_{ABOUT[k]}_', '']
        if cells:
            out += grid(cells)
        if private:
            out += ['Shared privately on Google Drive (opens after sign-in): ' +
                    ' · '.join(f'[{esc(caption(n, mod))}]({drive_view(d)})' for n, d in private), '']
        total += len(cells)
        missing += len(miss)
        if k == 'PINOUTS':
            out += pin_table(moddir)
    if not any(k == 'PINOUTS' for k, _, _ in files):
        out += pin_table(moddir)
    kicad = sorted(n for k, n, _ in files if k == 'KICAD')
    if kicad:
        out += ['## KiCad', '', f'_{ABOUT["KICAD"]}_', ''] + [f'- [{esc(n)}]({rel_url("KICAD/" + n)})' for n in kicad] + ['']
    sw = sorted(n for k, n, _ in files if k == 'SOFTWARE')
    if sw:
        out += ['## Software', ''] + [f'- [{esc(n)}]({rel_url("SOFTWARE/" + n)})' +
                                      (': the Rust VST3 / CLAP plugin and Audio Tap insert' if n == 'plugin' else '')
                                      for n in sw] + ['']
    out += ['---', 'Archive: Anthony Peter Kuzub · [WBSps.ca](https://WBSps.ca)', '']
    with open(os.path.join(moddir, 'README.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(out))
    return total, missing


BEGIN, END = '<!-- module data: tools/module_specs.py, tools/forum_quotes.py -->', '<!-- /module data -->'


def insert_data(moddir):
    """Put the forum line, Specifications and Circuit description into a README that is already there (a repo clone
    whose files no longer sit in 2026): after the folder table, between markers, replacing what a run put there before."""
    f = os.path.join(moddir, 'README.md')
    if not os.path.exists(f):
        return False
    text = open(f, encoding='utf-8').read()
    text = re.sub(re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\n*', '', text, flags=re.S)
    block = forum_line(moddir) + listings_line(moddir) + rumblings_line(moddir) + spec_section(moddir) + circuit_section(moddir)
    if block:
        lines = text.split('\n')
        at = next((i for i, l in enumerate(lines) if l.startswith('| [OCR/]')), None)
        at = at + 1 if at is not None else next((i for i, l in enumerate(lines) if l.startswith('## ')), len(lines))
        lines[at:at] = ['', BEGIN, ''] + block + [END, '']
        text = '\n'.join(lines)
    open(f, 'w', encoding='utf-8').write(re.sub(r'\n{3,}', '\n\n', text))
    return bool(block)


def module_link(d):
    """A module folder as readme() wants it, 2026/Modules/<CAT>/<M>: a clone path (…/MODULES.<CAT>.<M>-<Function>)
    becomes its link there; anything else is returned as given."""
    d = os.path.abspath(d)
    m = modules_home.NAME.match(os.path.basename(d))
    if m and not d.startswith(os.path.join(Y2026, 'Modules') + os.sep):
        return modules_home.module_dir(m.group(2)) or d
    return d


def main():
    ap = argparse.ArgumentParser(description="Write each module repo's README (folders, data, Drive pictures).")
    ap.add_argument('--insert', action='store_true',
                    help='only put the forum / specifications / circuit block into the READMEs of the clones given')
    ap.add_argument('dirs', nargs='*', metavar='DIR',
                    help='module folders (2026/Modules/<CAT>/<M> or a clone); default every module')
    a = ap.parse_args()
    if a.insert:   # tools/make_module_readmes.py --insert <clone> ...
        n = sum(insert_data(os.path.abspath(d)) for d in a.dirs)
        print(f'{n} READMEs given their data')
        return
    drive = load_drive()
    dirs = [module_link(d) for d in a.dirs] or modules_home.module_dirs()
    for d in dirs:
        n, miss = readme(d, drive)
        print(f'{os.path.relpath(d, ROOT)}: {n} images, {miss} not on Drive')


if __name__ == '__main__':
    main()
