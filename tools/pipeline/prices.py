#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Collect prices per model and year into the `prices` table, so each device page can show what it cost.

Two kinds. List price: original Ward-Beck price schedules found in the OCR'd pages ("PRICE SCHEDULE", "UNIT PRICE"
and at least five money amounts) are re-read with EasyOCR word positions (cached in table ocr_boxes) so table rows
stay intact; rows are split at the model-number columns (two pages scanned side by side work), OCR'd model numbers
are corrected against the known models, and the year comes from "EFFECTIVE <month> <year>". Price lists already
OCR'd by the Engineering/Scans tools (scans.db, kind 'price list') are parsed from their saved boxes. Used market
value: the WBSps.ca website price guide (priceguide.htm), one row per website snapshot and its year.

Reads:   wbs_timeline.db (pages, documents, files, modules, ocr_boxes); the price-list scans in ARCHIVE_DIR;
         2026/Engineering/Scans/*/scans.db and their box files; ARCHIVE_DIR/wbsps - website ARCHIVE/**/priceguide.htm
Writes:  wbs_timeline.db table prices (dropped and rebuilt) and ocr_boxes (word boxes added for pages not cached)
Status:  active (ocr_queue*.sh / final_queue*.sh ran it after the OCR passes; not in run_all.sh)
Rerun:   safe: prices is rebuilt each run; cached ocr_boxes make a second run fast. No --dry-run: it rebuilds a table.
Needs:   the OCR venv (easyocr) for pages not yet cached; pdftoppm (poppler)

Usage:
    python3 tools/pipeline/prices.py --help
    2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/prices.py tools/pipeline/wbs_timeline.db WBSps.env

Tutorial:
    1. Run after the OCR passes have filled pages (extract_text.py, ocr_media.py), with WBSps.env laid out
       (archive_store.py view) so the scans can be re-read.
    2. It prints, per kind, how many prices, models and the year range: check the range looks like 1967|0 onward.
    3. A wrong model number in a price row: look at the raw column of prices; fix_code() does the correcting.
    4. make_wiki.py and the timeline read the prices table on the next build.

Related: tools/pipeline/ocr_queue.sh, tools/pipeline/make_wiki.py, tools/pipeline/make_dates_infer.py
"""
import argparse
import ast
import glob
import hashlib
import html
import json
import os
import re
import sqlite3
import subprocess
import tempfile

DB = ARCHIVE = None   # set by main()
MONEY = re.compile(r'(\d{1,3}(?:,\d{3})*|\d+)[.,](\d\d)$')
MONTHS = 'JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER|JAN|FEB|MAR|APR|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC'
# website snapshots and the year each one reflects
SNAPSHOT_YEAR = [('old website', 2005), ('jan 2006 shell', 2006), ('pre 2013 OLD WEBSITE', 2012), ('WBSPS 2011', 2011),
                 ('WBSPS 2008', 2008), ('CURRENT SITE', 2013)]


KNOWN = set()   # model codes known from the archive, used to choose between OCR readings
AMBIG = str.maketrans('OILZSBT', '0112581')
CONFUSE = {'5': '6', '6': '58', '7': '1', '1': '7', '3': '8', '8': '36', '0': '8'}


def fix_code(tok):
    """OCR'd model number -> canonical (M1Z4 -> M124, M41IM -> M411M, M60O -> M600), else None."""
    t = tok.upper().strip('.,:;()').replace('|', '1').replace(']', '1')
    m = re.match(r'^(RM|MFR|MFB|MF|PJ|M|[HN])(?=[0-9OILZSBT])(.+)$', t)
    if not m:
        return None
    prefix, rest = ('M' if m.group(1) in 'HN' else m.group(1)), m.group(2)
    cands = []
    for n in (3, 4, 2, 1):
        digits, suffix = rest[:n].translate(AMBIG), rest[n:]
        if digits.isdigit() and re.fullmatch(r'[A-Z]{0,3}', suffix):
            cands.append(prefix + digits + suffix)
    if not cands:
        return None
    hit = next((c for c in cands if c in KNOWN), None)
    if hit:
        return hit
    # one commonly-confused digit away from exactly one known model (M512 -> M612, M757 -> M157)
    near = {c[:i] + d + c[i + 1:] for c in cands[:1] for i, ch in enumerate(c) if ch in CONFUSE for d in CONFUSE[ch]} & KNOWN
    return near.pop() if len(near) == 1 else cands[0]


def rows_from_boxes(boxes):
    """Group EasyOCR boxes into text rows by vertical position; each row is [(x, text)] left to right."""
    items = []
    for box, text, conf in boxes:
        ys = [p[1] for p in box]
        xs = [p[0] for p in box]
        items.append(((min(ys) + max(ys)) / 2, max(ys) - min(ys), min(xs), text))
    if not items:
        return []
    items.sort()
    tol = sorted(h for _, h, _, _ in items)[len(items) // 2] * 0.6
    rows, cur, cy = [], [], None
    for y, h, x, t in items:
        if cy is not None and abs(y - cy) > tol:
            rows.append(sorted(cur))
            cur = []
        cur.append((x, t))
        cy = y if cy is None else (cy * (len(cur) - 1) + y) / len(cur)
    rows.append(sorted(cur))
    return rows


def parse_rows(rows):
    """Split rows into entries at the model-number columns (handles two pages scanned side by side)."""
    width = max((x for r in rows for x, _ in r), default=1) or 1
    starts = sorted(x for r in rows for x, t in r if t.split() and fix_code(t.split()[0]))
    columns, group = [], []
    for x in starts:   # cluster x positions of boxes that begin with a model number
        if group and x - group[-1] > 0.03 * width:
            columns.append(group)
            group = []
        group.append(x)
    columns.append(group)
    cols = [sum(g) / len(g) for g in columns if len(g) >= 3]
    out = []
    for r in rows:
        segs = []
        for x, t in r:
            first = t.split()[0] if t.split() else ''
            if fix_code(first) and any(abs(x - c) < 0.03 * width for c in cols):
                segs.append([t])
            elif segs:
                segs[-1].append(t)
        for seg in segs:
            text = re.sub(r'(\d)\s*([.,])\s*(\d\d)\b', r'\1\2\3', ' '.join(seg))   # "110 . 00" -> "110.00"
            toks = text.split()
            code = fix_code(toks[0])
            money = [m for m in re.finditer(r'(\d{1,3}(?:,\d{3})+|\d+)[.,](\d\d)\b', text)]
            if money:
                m = money[-1]
                value = float(m.group(1).replace(',', '') + '.' + m.group(2))
                desc = text[len(toks[0]):m.start()].strip(' .$')
                out.append((code, desc, value, text))
            elif 'request' in text.lower():
                out.append((code, re.sub(r'\(?price on request\)?', '', text[len(toks[0]):], flags=re.I).strip(), None, text))
    return out


def effective(text, fallback):
    m = re.search(r'EFFECTIVE\s+(' + MONTHS + r')\.?\s*(\d{1,2})?,?\s*(19\d\d|20\d\d)', text, re.I)
    if m:
        return int(m.group(3)), f'{m.group(1).title()} {m.group(2) or ""} {m.group(3)}'.replace('  ', ' ')
    m = re.search(r'\b(19[6-9]\d|20[0-2]\d)\b', text)
    return (int(m.group(1)) if m else fallback), ''


def main():
    global DB, ARCHIVE
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the archive database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('archive', help='the archive drop folder the files table points into (WBSps.env)')
    a = ap.parse_args()
    DB, ARCHIVE = a.db, a.archive
    con = sqlite3.connect(DB)
    con.executescript('''
    CREATE TABLE IF NOT EXISTS ocr_boxes (sha256 TEXT, page INTEGER, data TEXT, PRIMARY KEY (sha256, page));
    DROP TABLE IF EXISTS prices;
    CREATE TABLE prices (code TEXT, description TEXT, price REAL, currency TEXT, kind TEXT, year INTEGER,
                         effective TEXT, source TEXT, sha256 TEXT, raw TEXT);
    ''')
    KNOWN.update(c for (c,) in con.execute("SELECT code FROM modules"))
    # ---------------- original price schedules
    docs = {}
    for h, path, page, text in con.execute('SELECT d.sha256, d.path, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id'):
        flat = re.sub(r'\s+', ' ', text or '')
        if re.search(r'PRICE\s*(SCHEDULE|LIST)|UNIT\s*PRICE', flat, re.I) and len(re.findall(r'\b\d{1,5}[.,]\d\d\b', flat)) >= 5:
            docs.setdefault(h, (path, []))[1].append((page, flat))
    src_of = dict(con.execute('SELECT sha256, source FROM files'))
    reader = None
    for h, (path, pages) in docs.items():
        abs_path = path if os.path.isabs(path) else os.path.join(ARCHIVE, src_of.get(h, path))
        alltext = ' '.join(t for _, t in pages)
        year, eff = effective(alltext, None)
        currency = 'USD' if re.search(r'UNITED\s+STATES|U\.?\s?S\.?\s+PRICE|BUFFALO', alltext, re.I) else \
                   'CAD' if re.search(r'CANAD', alltext, re.I) else ''
        for page, _ in pages:
            row = con.execute('SELECT data FROM ocr_boxes WHERE sha256=? AND page=?', (h, page)).fetchone()
            if row:
                boxes = ast.literal_eval(row[0])   # stored by this script as repr() of plain lists/tuples
            else:
                if reader is None:
                    import easyocr
                    reader = easyocr.Reader(['en'], gpu=False, verbose=False)
                with tempfile.TemporaryDirectory() as tmp:
                    img = abs_path
                    if abs_path.lower().endswith('.pdf'):
                        img = os.path.join(tmp, 'p.png')
                        subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '-f', str(page), '-l', str(page),
                                        '-singlefile', abs_path, img[:-4]])
                    boxes = [([list(map(float, p)) for p in b], t, float(c)) for b, t, c in reader.readtext(img)]
                con.execute('INSERT OR REPLACE INTO ocr_boxes VALUES (?,?,?)', (h, page, repr(boxes)))
            for code, desc, value, raw in parse_rows(rows_from_boxes(boxes)):
                con.execute('INSERT INTO prices VALUES (?,?,?,?,?,?,?,?,?,?)',
                            (code, desc.replace(']', 'l'), value, currency, 'list price', year, eff, src_of.get(h, path), h, raw))
    # ---------------- price lists OCR'd by the Engineering/Scans tools (boxes already saved, no second OCR)
    root_2026 = os.path.dirname(os.path.dirname(os.path.realpath(DB)))   # the db is a link into 2026/timelines
    for sdb in glob.glob(os.path.join(root_2026, 'Engineering', 'Scans', '*', 'scans.db')):
        try:
            pc = sqlite3.connect(f'file:{sdb}?mode=ro', uri=True)
            srow = pc.execute("SELECT value FROM meta WHERE key = 'source'").fetchone()
            rows_ = pc.execute("SELECT rel, sha256, text, boxes_path FROM scans WHERE kind = 'price list'").fetchall()
        except sqlite3.Error:
            continue
        for rel, h, text, bp in rows_:
            if h in docs or not bp:
                continue   # already handled above from this database's own OCR
            bpath = bp if os.path.isabs(bp) else os.path.join(os.path.dirname(sdb), bp)
            try:
                raw = json.load(open(bpath, encoding='utf-8'))
            except (OSError, ValueError):
                continue
            raw = raw.get('boxes', raw) if isinstance(raw, dict) else raw
            boxes = [(b[0], b[1], b[2] if len(b) > 2 else 1.0) for b in raw if isinstance(b, (list, tuple)) and len(b) >= 2]
            flat = re.sub(r'\s+', ' ', text or '')
            year, eff = effective(flat, None)
            currency = 'USD' if re.search(r'UNITED\s+STATES|U\.?\s?S\.?\s+PRICE|BUFFALO', flat, re.I) else \
                       'CAD' if re.search(r'CANAD', flat, re.I) else ''
            src = os.path.join(srow[0], rel) if srow else rel
            for code, desc, value, rawtxt in parse_rows(rows_from_boxes(boxes)):
                con.execute('INSERT INTO prices VALUES (?,?,?,?,?,?,?,?,?,?)',
                            (code, desc.replace(']', 'l'), value, currency, 'list price', year, eff, src, h, rawtxt))

    # ---------------- WBSps.ca website price guide (used market value)
    seen = set()
    for root, _, files in os.walk(os.path.join(ARCHIVE, 'wbsps - website ARCHIVE')):
        for fn in files:
            if fn.lower() != 'priceguide.htm':
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, ARCHIVE)
            year = next((y for k, y in SNAPSHOT_YEAR if k in rel), None)
            t = re.sub(r'(?is)<(script|style).*?</\1>', '', open(p, encoding='latin-1').read())
            for r in re.findall(r'(?is)<tr[^>]*>(.*?)</tr>', t):
                cells = [re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', c))).strip()
                         for c in re.findall(r'(?is)<t[dh][^>]*>(.*?)</t[dh]>', r)]
                cells = [c for c in cells if c]
                if len(cells) < 2:
                    continue
                m = re.search(r'\$\s*([\d,]+(?:\.\d\d)?)', cells[-1])
                codes = re.findall(r'\b(R?M\d{3,4}[A-Z]{0,3})\b', cells[0])
                if not (m and codes):
                    continue
                value = float(m.group(1).replace(',', ''))
                for code in codes[:1] if len(codes) == 1 else codes:   # "M451 Slate and M452 Oscillator" -> both
                    key = (code, value, year)
                    if key in seen:
                        continue
                    seen.add(key)
                    con.execute('INSERT INTO prices VALUES (?,?,?,?,?,?,?,?,?,?)',
                                (code, cells[0], value, '', 'used market value', year, '', rel,
                                 hashlib.sha256(open(p, 'rb').read()).hexdigest(), cells[-1]))
    con.commit()
    for kind, n, codes, y0, y1 in con.execute('SELECT kind, COUNT(*), COUNT(DISTINCT code), MIN(year), MAX(year) FROM prices GROUP BY kind'):
        print(f'  {kind:18} {n:4} prices, {codes} models, {y0}–{y1}')


if __name__ == '__main__':
    main()
