#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Turn the parts lists (bills of materials) found in the archive's documents into one table of components.

A parts list is any page whose text has a "Parts List" / "PARTS LIST" / "Reference Designator" header followed by at
least three rows like
  C7   Capacitor   22/25   Phillips   03016229
(designator, part, value, maker, maker's number). Each list is tied to its board number (SA14-325 -> 14-325) and,
through the filed files carrying that board number (e.g. Modules/UNSORTED/M921/... 14-325.pcb), to the device it
belongs to; failing that, to a model number in the document's path. Copies of the same list keep each component once
per board. The scanned lists read again with word positions (table bom_ocr, from bom_ocr.py) are merged in after,
the text lists winning where both have a designator.

Reads:   DB tables pages, documents, files, bom_ocr
Writes:  DB table bom (dropped and made again); OUT_DIR/data/bom.csv
Status:  active (run_all.sh, after bom_ocr.py)
Rerun:   safe: the table and the CSV are rebuilt from scratch
Needs:   standard library only

DB is the timeline database (tools/pipeline/wbs_timeline.db). OUT_DIR is the folder whose data/ gets bom.csv:
run_all.sh passes tools/pipeline itself (data/ there is a link into 2026/timelines/data). The device match reads
the files table's 2026 paths (Modules/, Products/, Consoles/).

Usage:
    python3 tools/pipeline/make_bom.py --help
    python3 tools/pipeline/make_bom.py tools/pipeline/wbs_timeline.db tools/pipeline   # bom table + data/bom.csv

Tutorial:
    1. Run after OCR and bom_ocr.py (run_all.sh does).
    2. Read the last line: lists, component rows, boards, devices. A sharp drop means the OCR text changed.
    3. Open tools/pipeline/data/bom.csv, or a device's wiki page (make_wiki.py lists its parts).

Related: tools/pipeline/bom_ocr.py, tools/pipeline/make_wiki.py, tools/pipeline/make_contents.py,
         tools/pipeline/make_registers.py, tools/pipeline/run_all.sh
"""
import argparse
import csv
import os
import re
import sqlite3
from collections import Counter

REF = re.compile(r'^\s*((?:[A-Z]{1,3}\d{1,4}[A-Z]?)(?:\s*[-,&]\s*[A-Z]{0,3}\d{1,4}[A-Z]?)*)\s{2,}|\t')
BOARD = re.compile(r'\b(?:SA)?(14|8|4|5|6|7)[- ]?(\d{3})([A-Z]?)\b')


def board_of(text, path):
    head = text[:300]
    m = re.search(r'\b(SA\s?14[- ]?\d{3}[A-Z]?|14-\d{3}[A-Z]?|[A-Z]{0,3}\d{3,5}[A-Z]?)\s+PARTS?\s+LIST', head, re.I)
    if m:
        return re.sub(r'\s', '', m.group(1)).upper()
    m = re.search(r'(\d{2}-\d{3}[A-Z]?)', os.path.basename(path))
    return m.group(1) if m else os.path.splitext(os.path.basename(path))[0]


def rows_of(text):
    out = []
    for line in text.splitlines():
        if not re.match(r'^\s*[A-Z]{1,3}\d{1,4}', line):
            continue
        cells = [c.strip() for c in re.split(r'\t+|\s{2,}', line.strip()) if c.strip()]
        if len(cells) < 2 or not re.fullmatch(r'[A-Z]{1,3}\d{1,4}[A-Z]?(?:[-,&]\s?[A-Z]{0,3}\d{1,4}[A-Z]?)*', cells[0]) \
                or not re.search(r'[A-Za-z]{3}', cells[1]):
            continue   # designators split by OCR ("M4 9 0 F") or rows without a part name
        cells += [''] * (5 - len(cells))
        ref, part, value, maker, mpn = cells[0], cells[1], cells[2], cells[3], ' '.join(cells[4:]).strip()
        out.append((ref, part, value, maker, mpn, line.strip()))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('out', help='the folder whose data/ gets bom.csv (run_all.sh: tools/pipeline)')
    a = ap.parse_args()
    OUT = a.out
    con = sqlite3.connect(a.db, timeout=60)
    con.executescript('''DROP TABLE IF EXISTS bom;
        CREATE TABLE bom (board TEXT, device TEXT, source TEXT, ref TEXT, part TEXT, value TEXT, manufacturer TEXT, mpn TEXT, line TEXT);''')
    dests = [d for (d,) in con.execute('SELECT dest FROM files')]
    lists, seen = 0, set()
    for path, text in con.execute('''SELECT d.path, p.text FROM pages p JOIN documents d ON d.id = p.doc_id
                                     WHERE p.text LIKE '%Parts List%' OR p.text LIKE '%PARTS LIST%' OR p.text LIKE '%Reference Designator%' ''').fetchall():
        rows = rows_of(text or '')
        if len(rows) < 3:
            continue
        board = board_of(text, path)
        num = re.search(r'(\d{2}-\d{3}[A-Z]?)', board.replace('SA', '').replace('SA14', '14'))
        device = ''
        if num:   # the device whose 2026 folder holds a file named after this board number
            hits = Counter(d.split('/')[2] for d in dests if num.group(1) in os.path.basename(d) and len(d.split('/')) > 3
                           and d.split('/')[0] in ('Modules', 'Products', 'Consoles'))
            device = hits.most_common(1)[0][0] if hits else ''
        if not device:
            m = re.search(r'\b(R?M\d{3,4}[A-Z]{0,3}|POD\d+[A-Z]?)\b', path)
            device = m.group(1) if m else ''
        fresh = []
        for r in rows:   # several copies of the same list exist; keep each component once per board
            key = (board, r[0], r[2], r[4])
            if key not in seen:
                seen.add(key)
                fresh.append((board, device, path) + r)
        con.executemany('INSERT INTO bom VALUES (?,?,?,?,?,?,?,?,?)', fresh)
        lists += bool(fresh)
    # scanned parts lists re-read with word positions (bom_ocr.py): each component once per board, text lists win
    if con.execute("SELECT 1 FROM sqlite_master WHERE name='bom_ocr'").fetchone():
        have = {(b, r) for b, r in con.execute('SELECT board, ref FROM bom')}
        fresh = []
        for row in con.execute('SELECT board, device, source, ref, part, value, manufacturer, mpn, line FROM bom_ocr ORDER BY rowid').fetchall():
            if (row[0], row[3]) not in have:
                have.add((row[0], row[3]))
                fresh.append(row)
        con.executemany('INSERT INTO bom VALUES (?,?,?,?,?,?,?,?,?)', fresh)
        lists += len({r[2].split('#')[0] for r in fresh})
    con.commit()
    os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)
    cur = con.execute('SELECT board, device, ref, part, value, manufacturer, mpn, source FROM bom ORDER BY board, rowid')
    with open(os.path.join(OUT, 'data', 'bom.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow([c[0] for c in cur.description])
        w.writerows(cur.fetchall())
    n, boards, devs = con.execute('SELECT COUNT(*), COUNT(DISTINCT board), COUNT(DISTINCT device) FROM bom').fetchone()
    print(f'{lists} parts lists: {n} component rows on {boards} boards, {devs} devices')


if __name__ == '__main__':
    main()
