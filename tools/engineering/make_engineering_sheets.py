#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""The site's engineering catalogue sheets, now that Engineering/ is emptied into the repos (2026-12-06).

Engineering/ used to hold the files and a page per folder. The files live in their repos now (tools/disperse_engineering.py
wrote where each went: _catalog/engineering_dispersed.tsv); these wiki sheets list them and link each one there:
    PAGES/Engineering.md          the hub: the sheets below, the symbols and the KiCad checks
    PAGES/Boards-in-KiCad.md      every Tango-PCB board converted to KiCad, its top render, counts and its repo folder
    PAGES/Gerbers-and-Plots.md    the photoplots, drill tapes and pen plots, by folder, each file in its repo
    PAGES/OrCAD-Schematics.md     the OrCAD schematics, netlists and parts lists, with their title blocks
    PAGES/RTO-144-Connections.md  each module's RTO-144 sheet (rear connector, inputs and outputs, pins) in its repo

Reads:   _catalog/engineering_dispersed.tsv, _catalog/engineering/boards.json, cam_index.json, orcad_index.json
Writes:  the five sheets above (.md and .html, the wiki renderer: tools/internal_parts.render_wiki)
Status:  active
Rerun:   yes; rewrites the five sheets
Needs:   standard library; tools/internal_parts.py, tools/wbs_home.py
Usage:
    python3 tools/engineering/make_engineering_sheets.py --help
    python3 tools/engineering/make_engineering_sheets.py
Related: tools/disperse_engineering.py, tools/engineering/convert_boards.py, tools/engineering/make_rto144.py
"""
import argparse
import collections
import json
import os
import re
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.dirname(HERE))
import internal_parts  # noqa: E402

GH = 'https://github.com/WardBeckSystems/'
RAW = 'https://raw.githubusercontent.com/WardBeckSystems/'
CAT = os.path.join(ROOT, 'WBSps.ca', '_catalog')


def where():
    """{old Engineering path: (repo, path)} for the files kept in a repo."""
    out = {}
    for ln in open(os.path.join(CAT, 'engineering_dispersed.tsv'), encoding='utf-8'):
        if ln.startswith('#'):
            continue
        f, repo, path, how = ln.rstrip('\n').split('\t')
        if repo and repo != 'WBSps.ca':
            out[f] = (repo, path)
    return out


def blob(repo, path):
    return f'{GH}{repo}/blob/main/{quote(path)}'


def tree(repo, path):
    return f'{GH}{repo}/tree/main/{quote(path)}' if path else f'{GH}{repo}'


def folder_of(W, old_dir):
    """The repo folder that most of an old folder's files went to."""
    c = collections.Counter((r, os.path.dirname(p)) for f, (r, p) in W.items() if f.startswith(old_dir + '/'))
    return c.most_common(1)[0][0] if c else None


def sheet(name, title, intro, body):
    md = ['---', 'type: "index"', f'title: "{title}"', 'tags: ["engineering"]', '---', '', f'# {title}', '',
          '[← Engineering](Engineering.md)' if name != 'Engineering' else '[← Index](../index.html)', '', intro, ''] + body + \
         ['', '_Made by `tools/engineering/make_engineering_sheets.py` from where each file now lives '
          '(`_catalog/engineering_dispersed.tsv`)._', '']
    rel = os.path.join('PAGES', name + '.md')
    with open(os.path.join(ROOT, rel), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(md))
    internal_parts.render_wiki(rel.replace('.md', '.html'), rel)
    return rel


def esc(s):
    return str(s).replace('|', '\\|')


def boards(W):
    rows = ['| Board | Top | Parts · pads · tracks | Format | In its repo |', '|---|---|---|---|---|']
    for b in sorted(json.load(open(os.path.join(CAT, 'engineering', 'boards.json'), encoding='utf-8')),
                    key=lambda x: x['board']):
        old = 'Engineering/PCB/' + b['board']
        home = folder_of(W, old)
        if not home:
            continue
        repo, d = home
        top = next((p for f, (r, p) in W.items() if f.startswith(old + '/') and f.endswith('-top.svg')), None)
        n = (b.get('convert') or {}).get('counts') or {}
        img = f'<img src="{RAW}{repo}/main/{quote(top)}" alt="" width="160">' if top else ''
        rows.append(f'| {esc(b["board"])} | {img} | {n.get("components", "")} · {n.get("pads", "")} · '
                    f'{n.get("tracks", "")} | {esc(b.get("format", ""))} | [{repo}]({tree(repo, d)}) |')
    return sheet('Boards-in-KiCad', 'Boards in KiCad',
                 'The original Tango-PCB board files, converted to KiCad: each board\'s KiCad project, top and '
                 'bottom renders and notes live in the repo of its sub-assembly, module or product.', rows)


def cam(W):
    c = json.load(open(os.path.join(CAT, 'engineering', 'cam_index.json'), encoding='utf-8'))
    body = ['## Photoplots and drill tapes', '']
    for b in c['boards']:
        home = folder_of(W, 'Engineering/CAM/' + b['folder'])
        if home:
            body.append(f'- **{esc(b["name"])}** — [{home[0]}]({tree(*home)})')
    body += ['', '## Pen plots (HPGL)', '', '| Plot | In its repo |', '|---|---|']
    plots = {f: rp for f, rp in W.items() if f.startswith('Engineering/Plots/') and f.upper().endswith('.PLT')}
    for f, (repo, p) in sorted(plots.items()):
        body.append(f'| {esc(f[len("Engineering/Plots/"):])} | [{repo}]({blob(repo, p)}) |')
    return sheet('Gerbers-and-Plots', 'Gerbers and Plots',
                 'The photoplots, drill tapes and pen plots sent out to have boards and panels made, each in the repo '
                 'of the board or product it is for.', body)


def orcad(W):
    rows = ['| Schematic | Number | Date | Sheets · parts · nets | In its repo |', '|---|---|---|---|---|']
    for o in json.load(open(os.path.join(CAT, 'engineering', 'orcad_index.json'), encoding='utf-8')):
        home = folder_of(W, 'Engineering/ORCAD/' + o['folder'])
        link = f'[{home[0]}]({tree(*home)})' if home else ''
        rows.append(f'| {esc(o.get("title") or o["name"])} | {esc(o.get("number", ""))} | {esc(o.get("date", ""))} | '
                    f'{o.get("sheets", "")} · {o.get("parts", "")} · {o.get("nets", "")} | {link} |')
    return sheet('OrCAD-Schematics', 'OrCAD Schematics',
                 'The OrCAD schematics, netlists and bills of materials, with what their title blocks say.', rows)


def rto(W):
    rows = ['| Module | Sheet | PDF | In its repo |', '|---|---|---|---|']
    mods = collections.defaultdict(dict)
    for f, (repo, p) in W.items():
        m = re.match(r'Engineering/RTO-144/([^/]+)/(.+)$', f)
        if m:
            mods[m.group(1)][m.group(2)] = (repo, p)
    for code in sorted(mods, key=lambda c: (re.sub(r'\D', '', c).zfill(5), c)):
        fs = mods[code]
        md = fs.get(f'{code}.rto144.md')
        pdf = fs.get(f'{code} - RTO-144 Connections.pdf')
        repo = (md or pdf or next(iter(fs.values())))[0]
        rows.append(f'| {esc(code)} | ' + (f'[sheet]({blob(*md)})' if md else '') + ' | ' +
                    (f'[PDF]({blob(*pdf)})' if pdf else '') + f' | [{repo}]({tree(repo, "PINOUTS")}) |')
    return sheet('RTO-144-Connections', 'RTO-144 Connections',
                 'For every module on the RTO-144 jumper board: the rear connector, its inputs and outputs and the pin '
                 'table, in the module\'s own repo (PINOUTS/).', rows)


def hub():
    body = ['- [Boards in KiCad](Boards-in-KiCad.md) — the Tango-PCB boards converted to KiCad',
            '- [Gerbers and Plots](Gerbers-and-Plots.md) — photoplots, drill tapes, pen plots',
            '- [OrCAD Schematics](OrCAD-Schematics.md) — schematics, netlists, parts lists',
            '- [RTO-144 Connections](RTO-144-Connections.md) — each module\'s rear connector and pins',
            '- [Symbols](Symbols.md) and the [KiCad Symbol Generator](../kicad.html); the libraries: '
            f'[KiCad-Symbols]({GH}KiCad-Symbols)',
            '- [KiCad Checks](KiCad-Checks.md) — ERC and DRC on every schematic and board',
            '- [Circuit boards (SA14-nnn)](Register-Circuit-boards-SA14-nnn.md) — the sub-assembly register']
    return sheet('Engineering', 'Engineering',
                 'The engineering records of Ward-Beck Systems: boards, plots, schematics, pinouts and symbols. Each '
                 'file lives in the repo of the module, sub-assembly or product it is about.', body)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.parse_args()
    W = where()
    for made in (boards(W), cam(W), orcad(W), rto(W), hub()):
        print('wrote', made)


if __name__ == '__main__':
    main()
