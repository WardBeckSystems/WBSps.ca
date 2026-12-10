#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Bring Ward-Beck's OrCAD (SDT, DOS) schematics, netlists and bills of materials out of the archive, drawn live.

Every .SCH, .NET, .BOM and .LIB file is found in the archive folders and inside ZIP files (imploded members through
unzip); "wbsPS-NOT UPLOADED" is left out and the same bytes seen twice are kept once. Files are grouped into one
project per folder, whichever drive export they came from. What is read:
  .SCH  OrCAD SDT "32bit Schematic" (binary, starts x100): the title block (title, drawing number, date), every part
        placed on the sheet (record type 3: position, reference, value), net labels (type 7) and ports (type 9) where
        they sit, and the sheets it calls. The part symbols live in OrCAD's libraries, which the archive does not
        hold, so the page draws a part as a box; what it connects to comes from the netlist.
  .NET  OrCAD PCB II netlist: parts [reference, footprint, value] and nets (name, part,pin ...)
  .BOM  the bill of materials: item, quantity, references, part
A folder with nothing readable is dropped. The archive is only copied from, never changed.

Reads:   every file under ARCHIVE_DIR (and inside its ZIPs); tools/pipeline/orcad_template.html
Writes:  ROOT/Engineering/ORCAD/<project>/ (the files and orcad.json), ROOT/Engineering/ORCAD/orcad_index.json and
         index.html (the live drawing page)
Status:  active (run_all.sh)
Rerun:   rebuilds from scratch: ROOT/Engineering/ORCAD/ is deleted and written again
Needs:   standard library only; unzip (for imploded ZIP members)

ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder that archive_store.py view lays out at the start of run_all.sh and
empties at the end (empty or missing between runs). ROOT is the archive working tree, WBSps.ca/2026
(run_all.sh: tools/pipeline/../../2026).

Usage:
    python3 tools/pipeline/import_orcad.py --help
    python3 tools/pipeline/import_orcad.py WBSps.env 2026 --dry-run   # projects and files found, nothing written
    python3 tools/pipeline/import_orcad.py WBSps.env 2026             # rebuild Engineering/ORCAD

Tutorial:
    1. Make sure WBSps.env holds the archive (archive_store.py view, as run_all.sh does).
    2. --dry-run counts the OrCAD files and the project folders they group into.
    3. Run it; the last line counts projects, sheets, nets and BOM lines. Open 2026/Engineering/ORCAD/index.html and
       check a schematic draws with its parts and labels.

Related: tools/pipeline/import_cam.py, tools/pipeline/orcad_template.html, tools/pipeline/archive_store.py,
         tools/pipeline/run_all.sh
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import zipfile
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
PRIVATE = re.compile(r'(?i)wbsPS-NOT UPLOADED')
EXT = ('.SCH', '.NET', '.BOM', '.LIB')


def pstr(d, i):
    """A length-prefixed string at d[i], or (None, i)."""
    if i >= len(d):
        return None, i
    n = d[i]
    s = d[i + 1:i + 1 + n]
    if n and len(s) == n and all(32 <= c < 127 for c in s):
        return s.decode('ascii'), i + 1 + n
    return None, i


def read_sch(d):
    """Title block, parts, labels, ports and sub-sheets of an SDT schematic."""
    out = {'title': '', 'number': '', 'date': '', 'company': [], 'parts': [], 'labels': [], 'ports': [], 'sheets': []}
    head = d[:0x400]
    strs = []
    for m in re.finditer(rb'[\x20-\x7e]{3,}', head):   # each string carries its length in the byte before it
        a, t = m.start(), m.group()
        if a and 3 <= d[a - 1] <= len(t):
            t = t[:d[a - 1]]
        elif len(t) > 3 and t[0] - 1 <= len(t) - 1 and not chr(t[0]).isalnum() and t[0] >= 3:   # the length byte was printable
            t = t[1:1 + t[0]]
        strs.append(t.decode('latin-1').strip())
    for s in strs:
        if re.match(r'^[A-Z]?\s?\d{2}-\d{3}-\d{2}-\d{3}', s) or re.match(r'^[A-D] \d', s):
            out['number'] = out['number'] or s
        elif re.search(r'(19|20)\d\d', s) and re.search(r'[A-Za-z]{3}', s) and len(s) < 30:
            out['date'] = out['date'] or s
        elif 'OrCAD' in s or s in ('x100',):
            continue
        elif not out['title'] and len(s) > 4 and not re.search(r'WARD-BECK|PROGRESS|SCARBOROUGH|M1H', s):
            out['title'] = s
        elif re.search(r'WARD-BECK|PROGRESS|SCARBOROUGH|M1H', s):
            out['company'].append(s)
    # parts: 03 00 ?? 00 68 00 00 00, then x, y; the reference and value follow as length-prefixed strings
    for m in re.finditer(rb'\x03\x00[\x00-\xff]\x00\x68\x00\x00\x00', d):
        i = m.end()
        if i + 4 > len(d):
            continue
        x, y = struct.unpack_from('<hh', d, i)
        ref = val = None
        for j in range(i + 4, min(len(d), i + 140)):
            r, k = pstr(d, j)
            if r and re.match(r'^[A-Z]{1,4}\d{1,4}[A-Z]?$|^[A-Z]{1,3}\?$', r):
                v, _ = pstr(d, k)
                ref, val = r, v
                break
        if ref:
            out['parts'].append({'ref': ref, 'value': val or '', 'x': x, 'y': y})
    # labels (07 00 ..) and ports (09 00 ..): x, y, flags, then the text
    for typ, key in ((7, 'labels'), (9, 'ports')):
        for m in re.finditer(bytes([typ]) + rb'\x00[\x00-\xff]\x00[\x08-\x40]\x00\x00\x00', d):
            i = m.end()
            if i + 7 > len(d):
                continue
            x, y = struct.unpack_from('<hh', d, i)
            s, _ = pstr(d, i + 6) if typ == 7 else pstr(d, i + 8)
            if s and 0 <= x < 20000 and 0 <= y < 20000:
                out[key].append({'text': s, 'x': x, 'y': y})
    out['sheets'] = sorted(set(re.findall(r'[A-Z0-9_]{2,8}\.SCH', d.decode('latin-1'))))
    return out


def read_net(t):
    parts, nets = [], []
    for m in re.finditer(r'\[\s*\n([^\n]*)\n([^\n]*)\n([^\n]*)', t):
        parts.append({'ref': m.group(1).strip(), 'footprint': m.group(2).strip(), 'value': m.group(3).strip()})
    for m in re.finditer(r'\(\s*\n([^\n]*)\n(.*?)\)', t, re.S):
        nodes = [n.strip() for n in m.group(2).split('\n') if ',' in n]
        nets.append({'name': m.group(1).strip(), 'nodes': nodes})
    title = t.split('\n')[0].strip()
    return {'header': [l.rstrip() for l in t.split('\n')[:3]], 'parts': parts, 'nets': nets, 'title': re.split(r'\s{3,}', title)[0]}


def read_bom(t):
    items, cur = [], None
    for line in t.splitlines():
        m = re.match(r'^\s+(\d+)\s+(\d+)\s+(\S+)\s+(.*\S)?\s*$', line)
        if m:
            cur = {'item': int(m.group(1)), 'qty': int(m.group(2)), 'refs': m.group(3).strip(','), 'part': (m.group(4) or '').strip()}
            items.append(cur)
        elif cur and re.match(r'^\s{10,}([A-Z0-9,]+)\s*$', line):
            cur['refs'] += ',' + line.strip().strip(',')
    return items


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('archive', help='the archive drop folder (WBSps.ca/WBSps.env, laid out by archive_store.py view)')
    ap.add_argument('root', help='the archive working tree (WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count the OrCAD files and project folders, write nothing')
    a = ap.parse_args()
    ARCHIVE, ROOT = os.path.abspath(a.archive), os.path.abspath(a.root)
    OUT = os.path.join(ROOT, 'Engineering', 'ORCAD')
    found = {}   # sha → (archive place, name, bytes)
    for root, dirs, files in os.walk(ARCHIVE):
        if PRIVATE.search(root):
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, ARCHIVE)
            if f.upper().endswith(EXT):
                data = open(p, 'rb').read()
                found.setdefault(hashlib.sha256(data).hexdigest(), (os.path.dirname(rel), f, data))
            elif f.upper().endswith('.ZIP'):
                try:
                    z = zipfile.ZipFile(p)
                    names = [zi for zi in z.infolist() if zi.filename.upper().endswith(EXT)]
                except zipfile.BadZipFile:
                    continue
                for zi in names:
                    try:
                        data = z.read(zi)
                    except (NotImplementedError, zipfile.BadZipFile, OSError):
                        data = subprocess.run(['unzip', '-p', p, zi.filename], capture_output=True).stdout
                    if data:
                        found.setdefault(hashlib.sha256(data).hexdigest(), (rel + '!', os.path.basename(zi.filename), data))
    # one project per folder, whichever drive export (or ZIP in it) a file came from
    norm = lambda place: re.sub(r'(^|/)WBSps - ', r'\1', re.sub(r'^.*?H drive/', '', place.rstrip('!').replace('\\', '/')))
    groups, where = defaultdict(dict), {}
    for sha, (place, name, data) in sorted(found.items(), key=lambda kv: kv[1][0]):
        key = norm(place)
        groups[key].setdefault(name, data)
        where.setdefault(key, place.rstrip('!'))
    if a.dry_run:
        print(f'OrCAD (dry run): {len(found)} distinct files in {len(groups)} project folders (those with nothing readable are dropped)')
        return
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    projects, used = [], set()
    for place in sorted(groups):
        files = groups[place]
        label = place
        folder = re.sub(r'[^\w .()&+,-]+', '_', label.replace('/', ' - ')).strip()[:120]
        while folder in used:
            folder += ' (2)'
        used.add(folder)
        os.makedirs(os.path.join(OUT, folder))
        sheets, nets, boms = [], [], []
        for name, data in sorted(files.items()):
            open(os.path.join(OUT, folder, name), 'wb').write(data)
            up = name.upper()
            if up.endswith('.SCH') and data[:4] == b'x100':
                s = read_sch(data)
                s['file'] = name
                sheets.append(s)
            elif up.endswith('.NET'):
                n = read_net(data.decode('latin-1').replace('\r', ''))
                n['file'] = name
                nets.append(n)
            elif up.endswith('.BOM'):
                boms.append({'file': name, 'header': data.decode('latin-1').replace('\r', '').split('\n')[:3],
                             'items': read_bom(data.decode('latin-1').replace('\r', ''))})
        if not (sheets or nets or boms):
            shutil.rmtree(os.path.join(OUT, folder))
            continue
        title = next((s['title'] for s in sheets if s['title']), '') or next((n['title'] for n in nets if n['title']), '')
        number = next((s['number'] for s in sheets if s['number']), '')
        meta = {'name': label, 'folder': folder, 'source': where[place], 'title': title, 'number': number,
                'date': next((s['date'] for s in sheets if s['date']), ''), 'sheets': sheets, 'netlists': nets, 'boms': boms,
                'libraries': sorted(n for n in files if n.upper().endswith('.LIB'))}
        with open(os.path.join(OUT, folder, 'orcad.json'), 'w') as f:
            json.dump(meta, f, indent=1)
        projects.append({k: meta[k] for k in ('name', 'folder', 'source', 'title', 'number', 'date')} |
                        {'sheets': len(sheets), 'parts': sum(len(s['parts']) for s in sheets), 'nets': sum(len(n['nets']) for n in nets),
                         'bom_items': sum(len(b['items']) for b in boms)})
    with open(os.path.join(OUT, 'orcad_index.json'), 'w') as f:
        json.dump(projects, f, indent=1)
    shutil.copy(os.path.join(HERE, 'orcad_template.html'), os.path.join(OUT, 'index.html'))
    print(f'OrCAD: {len(projects)} projects, {sum(p["sheets"] for p in projects)} schematic sheets, '
          f'{sum(p["nets"] for p in projects)} nets, {sum(p["bom_items"] for p in projects)} BOM lines')


if __name__ == '__main__':
    main()
