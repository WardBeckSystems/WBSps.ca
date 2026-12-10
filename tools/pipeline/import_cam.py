#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Bring Ward-Beck's board manufacturing files out of the archive so they can be drawn live in the browser.

Gerber photoplots, NC drill tapes, aperture lists and HPGL pen plots are found by what they hold, not by name: a
Gerber layer (%FS..., G54D..., X...Y...D0n*), an Excellon tape (M48, or T1 and X...Y... lines), an aperture list
(Tango "Aperture Information", CADSTAR "PHOTOPLOTTER DEFINITION"), in folders and inside ZIP files (1990s DOS
"implode" members through unzip). Folders named "wbsPS-NOT UPLOADED" are left out. A set is the files of one board
side by side; the same layers seen again (a ZIP of the folder, a second drive copy) are one board, and a part copy
adds only the layers it alone kept. Each board gets its layers in drawing order with their role (copper, mask, silk,
drill), the photoplotter's aperture table and the coordinate unit. The archive is only copied from, never changed.

Reads:   every file under ARCHIVE_DIR (and inside its ZIPs); tools/pipeline/cam_template.html and cam.js
Writes:  ROOT/Engineering/CAM/<board>/ (the files and cam.json), ROOT/Engineering/CAM/cam_index.json and index.html,
         ROOT/Engineering/Plots/<folder>/ (the .PLT files), ROOT/_catalog/cam.js
Status:  active (run_all.sh)
Rerun:   rebuilds from scratch: every board folder under Engineering/CAM/ and all of Engineering/Plots/ are deleted
         and written again (anything added there by hand is lost)
Needs:   standard library only; unzip (for imploded ZIP members)

ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder that archive_store.py view lays out (hard links into 2026/) at the
start of run_all.sh and empties at the end: between runs it is empty or missing, so run this inside a run_all.sh run
or after `archive_store.py view`. ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026).
The drawing code is cam.js, built from extractors/src/camDraw.ts.

Usage:
    python3 tools/pipeline/import_cam.py --help
    python3 tools/pipeline/import_cam.py WBSps.env 2026 --dry-run   # the boards and plots it finds, nothing written
    python3 tools/pipeline/import_cam.py WBSps.env 2026             # rebuild Engineering/CAM and Engineering/Plots

Tutorial:
    1. Make sure WBSps.env holds the archive (archive_store.py view, as run_all.sh does).
    2. --dry-run lists the boards it would write and counts the pen plots; check a new board is there.
    3. Run it, then open 2026/Engineering/CAM/index.html: every board and plot drawn live.

Related: tools/pipeline/import_orcad.py, tools/pipeline/cam.js, tools/pipeline/cam_template.html,
         tools/pipeline/archive_store.py, tools/pipeline/run_all.sh
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import zipfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PRIVATE = re.compile(r'(?i)wbsPS-NOT UPLOADED')
ROLE = {'TOP': 'copper top', 'CMP': 'copper top', 'GTL': 'copper top', 'BOT': 'copper bottom', 'SLD': 'copper bottom', 'GBL': 'copper bottom',
        'SLK': 'silkscreen', 'SCR': 'silkscreen', 'GTO': 'silkscreen', 'SMK': 'solder mask', 'GTS': 'solder mask', 'CMK': 'component mask',
        'NCD': 'drill', 'EXL': 'drill', 'TAP': 'drill', 'XLN': 'drill'}
DRAW_ORDER = ['copper bottom', 'copper top', 'component mask', 'solder mask', 'silkscreen', 'drill drawing', 'drill']


def kind(name, data):
    head = data[:4000].decode('latin-1', 'replace')
    ext = os.path.splitext(name)[1][1:].upper()
    if 'Aperture Information' in head or 'PHOTOPLOTTER DEFINITION' in head:
        return 'apertures'
    if re.search(r'^M48|^T\d+\s*$', head, re.M) and re.search(r'^X[+-]?\d+Y?', head, re.M) and not re.search(r'D0[123]\*', head):
        return 'drill'
    if re.search(r'%FS[LT][AI]X\d\dY\d\d|G54D\d+\*|X-?\d+Y-?\d+D0[123]\*', head):
        return 'gerber'
    if ext in ('ME', 'TXT') and 'PHOTOPLOT' in head.upper():
        return 'readme'
    if ext == 'REP' or ext == 'STA':
        return 'report'
    if ext == 'GAP':
        return 'aperture map'
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('archive', help='the archive drop folder (WBSps.ca/WBSps.env, laid out by archive_store.py view)')
    ap.add_argument('root', help='the archive working tree (WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='list the boards and count the plots found, write nothing')
    a = ap.parse_args()
    ARCHIVE, ROOT = os.path.abspath(a.archive), os.path.abspath(a.root)
    CAM, PLOTS = os.path.join(ROOT, 'Engineering', 'CAM'), os.path.join(ROOT, 'Engineering', 'Plots')
    sets = defaultdict(dict)   # (where) → {name: (bytes, kind, date)}
    plots = {}
    for root, dirs, files in os.walk(ARCHIVE):
        if PRIVATE.search(root):
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, ARCHIVE)
            up = f.upper()
            if up.endswith('.PLT'):
                data = open(p, 'rb').read()
                plots.setdefault(hashlib.sha256(data).hexdigest(), rel)
                continue
            if up.endswith('.ZIP'):
                try:
                    z = zipfile.ZipFile(p)
                except zipfile.BadZipFile:
                    continue
                for zi in z.infolist():
                    if zi.file_size > 20_000_000 or zi.is_dir():
                        continue
                    try:
                        data = z.read(zi)
                    except (NotImplementedError, zipfile.BadZipFile, OSError):   # 1990s DOS "implode": unzip still reads it
                        data = subprocess.run(['unzip', '-p', p, zi.filename], capture_output=True).stdout
                        if not data:
                            continue
                    k = kind(zi.filename, data)
                    if k:
                        sets[rel + '!'][os.path.basename(zi.filename)] = (data, k, f'{zi.date_time[0]}-{zi.date_time[1]:02d}-{zi.date_time[2]:02d}')
                continue
            if os.path.getsize(p) > 20_000_000 or f.endswith('.json'):
                continue
            ext = os.path.splitext(f)[1][1:].upper()
            if ext in ROLE or ext in ('DRL', 'APT', 'REP', 'STA', 'GAP', 'USR', 'ME', 'GBR', 'PHO', 'ART'):
                data = open(p, 'rb').read()
                k = kind(f, data)
                if k:
                    sets[os.path.dirname(rel)][f] = (data, k, '')
    # one copy of each board: the same layer files seen again (a ZIP of the folder, a second drive copy) are one set
    boards, seen = [], {}
    for where, members in sorted(sets.items(), key=lambda kv: (kv[0].endswith('!'), kv[0])):
        if not any(k == 'gerber' for _, k, _ in members.values()):
            continue
        sig = frozenset(hashlib.sha256(d).hexdigest() for d, k, _ in members.values() if k == 'gerber')
        stem0 = re.sub(r'\.[^.]+$', '', next(n for n, (d, k, _) in members.items() if k == 'gerber')).upper()
        agree = lambda b0: all(b0['members'][n][0] == members[n][0] for n in set(b0['members']) & set(members))
        same = next((s0 for s0, b0 in seen.items() if sig <= s0 or s0 <= sig or (b0['stem'].upper() == stem0 and agree(b0))), None)
        # a part copy of a set (another drive export holding some of its layers) is still that set
        if same is not None:
            b0 = seen[same]
            b0['copies'].append(where.rstrip('!'))
            for n, v in members.items():
                b0['members'].setdefault(n, v)   # a layer only that copy kept
            if not b0['date']:
                b0['date'] = max((dt for _, _, dt in members.values() if dt), default='')
            continue
        stem = re.sub(r'\.[^.]+$', '', next(n for n, (d, k, _) in members.items() if k == 'gerber'))
        place = where.rstrip('!').replace('\\', '/')
        label = re.sub(r'.*/(WBSps - )?', '', os.path.dirname(place) if where.endswith('!') else place)
        b = {'name': f'{stem} - {label}' if stem.upper() not in label.upper() else label, 'stem': stem, 'source': place, 'copies': [],
             'date': max((dt for _, _, dt in members.values() if dt), default=''), 'members': members}
        seen[sig] = b
        boards.append(b)
    if a.dry_run:
        print(f'CAM (dry run): {len(boards)} boards ({", ".join(b["name"] for b in boards)}), {len(plots)} pen plots')
        return
    if os.path.isdir(CAM):
        for d in os.listdir(CAM):
            if os.path.isdir(os.path.join(CAM, d)):
                shutil.rmtree(os.path.join(CAM, d))
    os.makedirs(CAM, exist_ok=True)
    out = []
    for b in boards:
        folder = re.sub(r'[^\w .()&+,-]+', '_', b['name']).strip()
        os.makedirs(os.path.join(CAM, folder), exist_ok=True)
        layers, aper, docs, unit = [], None, [], None
        for name, (data, k, _) in sorted(b['members'].items()):
            open(os.path.join(CAM, folder, name), 'wb').write(data)
            ext = os.path.splitext(name)[1][1:].upper()
            head = data[:6000].decode('latin-1', 'replace')
            if k == 'gerber':
                role = ROLE.get(ext, 'drill drawing' if ext == 'DRL' else 'layer')
                layers.append({'file': name, 'role': role, 'format': 'gerber'})
                if not re.search(r'%FS', head):
                    unit = unit or 1e-3   # CADSTAR "5.3", thousandths of an inch
            elif k == 'drill':
                layers.append({'file': name, 'role': 'drill', 'format': 'excellon'})
            elif k == 'apertures':   # the photoplotter's own table first (CADSTAR FILM.USR), then Tango's .APT, then a report's
                rank = 0 if 'PHOTOPLOTTER' in head else 1 if ext == 'APT' else 2
                if aper is None or rank < aper[0]:
                    aper = (rank, name)
                docs.append(name)
            else:
                docs.append(name)
        layers.sort(key=lambda l: DRAW_ORDER.index(l['role']) if l['role'] in DRAW_ORDER else 9)
        meta = {'name': b['name'], 'folder': folder, 'source': b['source'], 'copies': b['copies'], 'date': b['date'],
                'layers': layers, 'apertures': aper[1] if aper else None, 'unit': unit or 1e-4, 'documents': docs}
        with open(os.path.join(CAM, folder, 'cam.json'), 'w') as f:
            json.dump(meta, f, indent=1)
        out.append(meta)
    if os.path.isdir(PLOTS):
        shutil.rmtree(PLOTS)
    plist = []
    for sha, rel in sorted(plots.items(), key=lambda kv: kv[1]):
        sub = re.sub(r'^.*?H drive/', '', rel.replace('\\', '/'))
        sub = re.sub(r'(^|/)WBSps - ', r'\1', sub)
        dst = os.path.join(PLOTS, sub)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(ARCHIVE, rel), dst)
        plist.append({'file': sub, 'source': rel, 'sha256': sha, 'bytes': os.path.getsize(dst)})
    with open(os.path.join(CAM, 'cam_index.json'), 'w') as f:
        json.dump({'boards': out, 'plots': plist}, f, indent=1)
    page = open(os.path.join(HERE, 'cam_template.html'), encoding='utf-8').read()
    open(os.path.join(CAM, 'index.html'), 'w', encoding='utf-8').write(page)
    shutil.copy(os.path.join(HERE, 'cam.js'), os.path.join(ROOT, '_catalog', 'cam.js'))
    print(f'CAM: {len(out)} boards ({", ".join(b["name"] for b in out)}), {len(plist)} pen plots')


if __name__ == '__main__':
    main()
