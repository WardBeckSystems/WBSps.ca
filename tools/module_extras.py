#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""What the pipeline knows about a module, filed into the module's own repo.

For each module (the 2026/Modules/<CAT>/<M> links to the clones, tools/modules_home.py) it hard-links in what other
tools made, so one set of bytes serves both:
    <drawing> (EXTRACTED).svg   beside every traced scan ("<pdf> p<N> (EXTRACTED).svg" beside a traced PDF): the
                                tracer's vectors (2026/_traces/<sha16>.svg), found through wbs_timeline.db by the
                                scan's sha256, so every filed copy of the same bytes gets it
    KICAD/<drawing>.kicad_sch   a KiCad schematic of each extracted electrical drawing (-01- functional, -02- schematic,
                                -09- wiring), made by tools/pipeline/trace_cad.cjs in one batch at the end
    KICAD/<M>.kicad_sym         the module symbol (Engineering/RTO-144/<M>/ or Engineering/KICAD/)
    KICAD/PCB <board>/          the module's KiCad PCB projects (Engineering/PCB/<board> - <M>/)
    MECHANICAL/<M> - front panel.svg   the front panel as vectors (2026/_catalog/panels, tools/make_panels.py)
    PINOUTS/                    the RTO-144 connector and connections drawings (Engineering/RTO-144, Engineering/IO)
    RTO.json                    the RTO-144 edge connector pin by pin: signal, kind, pair and polarity, how sure, where
                                read (Engineering/IO/<M>.pins.json merged with Engineering/RTO-144/<M>/<M>.rto144.json)
A module whose pinout pictures have been read (<kind>/*.pinout.json) gets neither RTO.json nor the symbol from here:
tools/pinout_build.py makes those. Engineering/ is the Engineering repo's clone (tools/wbs_home.py).

Reads:   2026/timelines/wbs_timeline.db (files, traces, trace_pages; read only); 2026/_traces/*.svg;
         2026/_catalog/panels/<M>.svg; the Engineering repo clone (IO/, RTO-144/, KICAD/, PCB/); the module clones
Writes:  in each module clone: the (EXTRACTED).svg links, KICAD/, PINOUTS/, MECHANICAL/<M> - front panel.svg, RTO.json;
         2026/timelines/logs/kicad_pairs.json, then the KiCad schematics node trace_cad.cjs makes from it
Status:  active (run by tools/pipeline/run_all.sh after every rebuild)
Rerun:   safe and incremental: a link already pointing at the same file is left alone, RTO.json is written only when
         it changes; a file of the same name that differs is REPLACED by the link (hand edits there are lost)
Needs:   node (tools/pipeline/trace_cad.cjs, for the KiCad schematics); standard library otherwise

Usage:
    python3 tools/module_extras.py --help
    python3 tools/module_extras.py --dry-run                     # counts of what it would link and write; nothing written
    python3 tools/module_extras.py                               # every module
    python3 tools/module_extras.py 2026/Modules/AMPLIFIERS/M124  # one or more modules (their 2026/Modules link paths)

Tutorial:
    1. Run after the pipeline has traced new drawings or after make_panels.py / the Engineering repo changed (the
       pipeline's run_all.sh does it for you).
    2. Run --dry-run first: the counts per kind ({svg, kicad, pinouts, rto, panel}) say how much would change.
    3. Pass module folders as their 2026/Modules/<CAT>/<M> link paths, not the clone paths: the database keys are
       2026-relative.
    4. After a run, look at a module's PINOUTS/ and RTO.json, and open one new KICAD/*.kicad_sch in KiCad; then commit
       inside the module repos.

Related: tools/modules_home.py, tools/module_layout.py, tools/make_panels.py, tools/pinout_build.py,
         tools/symbol_synth.py, tools/pipeline/trace_cad.cjs, tools/pipeline/run_all.sh
"""
import glob
import argparse
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modules_home  # noqa: E402  the module folders (2026/Modules/<CAT>/<M> -> clones)
import wbs_home  # noqa: E402  where each repo's clone is

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y2026 = os.path.join(ROOT, '2026')
ENG = wbs_home.repo_dir('Engineering')   # the Engineering repo clone: IO/, RTO-144/, KICAD/, PCB/
DB = os.path.join(Y2026, 'timelines', 'wbs_timeline.db')
TRACES = os.path.join(Y2026, '_traces')
CAD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pipeline', 'trace_cad.cjs')
ELECTRICAL = {'01', '02', '09'}
DTYPE = re.compile(rb'data-dtype="(\d\d)"')
DRY = False   # --dry-run: count, write nothing


def link(src, dst):
    """dst becomes a hard link to src (a copy where linking fails); nothing done when it already is."""
    try:
        if os.path.exists(dst) and os.path.samefile(src, dst):
            return False
        if DRY:
            return True
        if os.path.lexists(dst):
            os.remove(dst)
    except OSError:
        pass
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)
    return True


def traces_by_module(con):
    """{module dir (relative to 2026): [(2026 path of the scan, page or None, traced svg)]}

    A trace is kept by the scan's sha256 under the path it was traced at (traces.dest); every filed copy with the same
    bytes (table files: a module's kind folders, other modules, moved files) gets it too."""
    out = {}
    copies = {}
    for dest, h in con.execute("SELECT dest, sha256 FROM files WHERE dest LIKE 'Modules/%'"):
        copies.setdefault(h, []).append(dest)
    rows = []
    for h, d, i in con.execute("SELECT sha256, dest, info FROM traces WHERE made != ''"):
        rows += [(c, None, i) for c in set(copies.get(h, [])) | ({d} if d.startswith('Modules/') else set())]
    for h, p, d, i in con.execute("SELECT sha256, page, dest, info FROM trace_pages WHERE made != ''"):
        rows += [(c, p, i) for c in set(copies.get(h, [])) | ({d} if d.startswith('Modules/') else set())]
    for dest, page, info in rows:
        try:
            svg = json.loads(info).get('out') or ''
        except ValueError:
            continue
        svg = os.path.join(TRACES, os.path.basename(svg))
        if not os.path.exists(svg):
            continue
        mod = '/'.join(dest.split('/')[:3])
        out.setdefault(mod, []).append((dest, page, svg))
    return out


def pins_doc(code):
    """RTO.json for a module: Engineering/IO/<code>.pins.json (every contact, merged from all its documents) with the
    RTO-144 sheet's straps, power and connector facts (Engineering/RTO-144/<code>/<code>.rto144.json)."""
    pins_f = os.path.join(ENG, 'IO', f'{code}.pins.json')
    sheet_f = os.path.join(ENG, 'RTO-144', code, f'{code}.rto144.json')
    pins = json.load(open(pins_f, encoding='utf-8')) if os.path.exists(pins_f) else None
    sheet = json.load(open(sheet_f, encoding='utf-8')) if os.path.exists(sheet_f) else None
    if not pins and not sheet:
        return None
    doc = {'code': code, 'connector': 'RTO-144',
           'type': (sheet or {}).get('type') or (pins or {}).get('name'),
           'series': (sheet or {}).get('series'),
           'contacts': (sheet or {}).get('connector') or ', '.join(
               f'{c.get("rows")} contacts' + (f' ({c["name"]})' if c.get('name') else '') for c in (pins or {}).get('connectors', [])),
           'verified': (sheet or {}).get('verified'),
           'derived': bool((pins or {}).get('derived')) and not sheet,
           'variant_of': (pins or {}).get('variant_of'),
           'pins': [], 'straps': (sheet or {}).get('jumpers', []), 'power': (sheet or {}).get('power', []),
           'sources': []}
    for p in (pins or {}).get('pins', []):
        doc['pins'].append({'pin': p.get('pin'), 'signal': p.get('signal'), 'kind': p.get('kind'), 'pair': p.get('pair'),
                            'polarity': p.get('pol'), 'confidence': p.get('conf'), 'read_from': p.get('how'),
                            'file': (p.get('src') or {}).get('file'), 'page': (p.get('src') or {}).get('page')})
    if not doc['pins'] and sheet:   # the sheet alone: its ports as contacts
        for a in sheet.get('audio', []):
            for pol, k in (('+', 'pos'), ('-', 'neg')):
                if a.get(k):
                    doc['pins'].append({'pin': a[k], 'signal': a.get('signal'), 'kind': a.get('dir'), 'pair': a.get('port'),
                                        'polarity': pol, 'confidence': 'high', 'read_from': 'rto-144'})
        for o in sheet.get('other', []):
            for pin in o.get('pins', []):
                doc['pins'].append({'pin': pin, 'signal': o.get('signal'), 'kind': o.get('role'), 'confidence': 'high',
                                    'read_from': 'rto-144'})

    def order(p):
        s = str(p.get('pin') or '')
        return (0, int(s)) if s.isdigit() else (1, s)
    doc['pins'].sort(key=order)
    doc['sources'] = sorted({p['file'] for p in doc['pins'] if p.get('file')} |
                            ({'Engineering/' + os.path.relpath(sheet_f, ENG).replace(os.sep, '/')} if sheet else set()))
    return doc


def pcb_projects(code):
    """Engineering/PCB/<board> - <code>/ folders that hold a KiCad project."""
    out = []
    for d in sorted(glob.glob(os.path.join(ENG, 'PCB', '*'))):
        name = os.path.basename(d)
        if os.path.isdir(d) and re.search(r'(^|\s-\s)' + re.escape(code) + r'$', name) and glob.glob(os.path.join(d, '*.kicad_pcb')):
            out.append(d)
    return out


def extras(moddir, traced, pairs):
    """Link and write one module's extras; {svg, kicad, pinouts, rto, panel}: how many changed."""
    rel = os.path.relpath(moddir, Y2026).replace(os.sep, '/')
    code = os.path.basename(moddir)
    n = {'svg': 0, 'kicad': 0, 'pinouts': 0, 'rto': 0, 'panel': 0}
    # EXTRACTED svgs beside their scans; KiCad schematics of the electrical ones
    for dest, page, svg in traced.get(rel, []):
        scan = os.path.join(Y2026, dest)
        if not os.path.exists(scan):
            continue
        stem = os.path.splitext(os.path.basename(scan))[0] + (f' p{page}' if page else '')
        n['svg'] += link(svg, os.path.join(os.path.dirname(scan), f'{stem} (EXTRACTED).svg'))
        with open(svg, 'rb') as fh:
            m = DTYPE.search(fh.read(400))
        if m and m.group(1).decode() in ELECTRICAL:
            pairs.append([svg, os.path.join(moddir, 'KICAD', f'{stem}.kicad_sch')])
    # Pinout pictures read into <picture>.pinout.json: RTO.json and the symbol come from
    # them (tools/pinout_build.py), not from Engineering/IO and the RTO-144 sheet alone
    from_pictures = bool(glob.glob(os.path.join(moddir, '*', '*.pinout.json')))
    # the module symbol, its PCB projects
    for sym in [] if from_pictures else (os.path.join(ENG, 'RTO-144', code, f'{code}.kicad_sym'), os.path.join(ENG, 'KICAD', f'{code}.kicad_sym')):
        if os.path.exists(sym):
            n['kicad'] += link(sym, os.path.join(moddir, 'KICAD', f'{code}.kicad_sym'))
            break
    for d in pcb_projects(code):
        for f in os.listdir(d):
            if f.endswith(('.kicad_pcb', '.kicad_pro', '.kicad_prl', '.kicad_sch', '.svg', '.json')) or f == 'README.md':
                n['kicad'] += link(os.path.join(d, f), os.path.join(moddir, 'KICAD', 'PCB ' + os.path.basename(d), f))
    # the front panel as vectors (_catalog/panels: lifted from its front-panel drawing)
    panel = os.path.join(Y2026, '_catalog', 'panels', f'{code}.svg')
    if os.path.exists(panel):
        n['panel'] = link(panel, os.path.join(moddir, 'MECHANICAL', f'{code} - front panel.svg'))
    # pinout drawings
    for src, name in ((os.path.join(ENG, 'RTO-144', code, 'connector.svg'), f'{code} - RTO-144 connector.svg'),
                      (os.path.join(ENG, 'RTO-144', code, 'io.svg'), f'{code} - RTO-144 inputs and outputs.svg'),
                      (os.path.join(ENG, 'RTO-144', code, f'{code} - RTO-144 Connections.pdf'), f'{code} - RTO-144 Connections.pdf'),
                      (os.path.join(ENG, 'IO', f'{code}.pinout.svg'), f'{code} - pinout.svg'),
                      (os.path.join(ENG, 'IO', f'{code}.connections.svg'), f'{code} - connections.svg')):
        if os.path.exists(src) and not os.path.exists(os.path.join(moddir, name)):   # a top-level copy counts too
            n['pinouts'] += link(src, os.path.join(moddir, 'PINOUTS', name))
    doc = None if from_pictures else pins_doc(code)
    if doc:
        t = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
        p = os.path.join(moddir, 'RTO.json')
        if not os.path.exists(p) or open(p, encoding='utf-8').read() != t:
            if not DRY:
                with open(p, 'w', encoding='utf-8') as fh:
                    fh.write(t)
            n['rto'] = 1
    return n


def main():
    global DRY
    ap = argparse.ArgumentParser(description='File the pipeline\'s traces, KiCad files, pinouts, panel and RTO.json '
                                             'into each module repo.')
    ap.add_argument('modules', nargs='*', help='module folders as 2026/Modules/<CAT>/<M> (default: every module)')
    ap.add_argument('--dry-run', action='store_true', help='count what would change, write nothing')
    a = ap.parse_args()
    DRY = a.dry_run
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    traced = traces_by_module(con)
    dirs = [os.path.abspath(x) for x in a.modules] or (sorted(os.path.join(modules_home.FARM, c, m) for c, m, _ in
                                                              modules_home.modules()) if DRY else modules_home.module_dirs())
    pairs, tot = [], {}
    for d in dirs:
        for k, v in extras(d, traced, pairs).items():
            tot[k] = tot.get(k, 0) + v
    if pairs and not DRY:
        for _, out in pairs:
            os.makedirs(os.path.dirname(out), exist_ok=True)
        pf = os.path.join(Y2026, 'timelines', 'logs', 'kicad_pairs.json')
        os.makedirs(os.path.dirname(pf), exist_ok=True)
        with open(pf, 'w', encoding='utf-8') as fh:
            json.dump(pairs, fh)
        r = subprocess.run(['node', CAD, '--pairs', pf], capture_output=True, text=True)
        print(r.stdout.strip() or r.stderr.strip())
    print(f'{len(dirs)} modules: {tot}; {len(pairs)} electrical drawings for KiCad' + (' (dry run: nothing written)' if DRY else ''))


if __name__ == '__main__':
    main()
