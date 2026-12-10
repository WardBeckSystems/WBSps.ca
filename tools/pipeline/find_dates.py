#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Stage 2: find every date written in the stored page text and score how much it can be trusted.

Each page's text (whitespace flattened) is searched with six patterns, strongest first; a span taken by a stronger
pattern is not counted again:
  manual_issue 3  MANUAL ISSUE #2 ... MAY 1979
  copyright    3  (c) 1978, Copyright 1978, (c)1978 (a copyright of another company scores 1)
  labelled     3  DATE: 12-4-77, ISSUED 77/04, DRAWN ... 1977
  month        2  APRIL 1978, Jan. 78
  numeric      2  12/04/77 (slash dates only: NNN-NN-NNN is Ward-Beck's drawing-number format)
  year         1  a bare 19xx with no label (weak; part numbers can look like years)
Only 1967 (Ward-Beck's founding) to 2026 counts; two-digit years mean 19xx. The month is kept only when unambiguous.

Reads:   DB table pages (every page of text from the extractors and OCR)
Writes:  DB table dates (doc_id, page, kind, score, year, month, raw, context), dropped and rebuilt
Status:  active (run_all.sh, after the extractors; scan_one.py imports PATTERNS and parse())
Rerun:   yes; the table is rebuilt from scratch each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/find_dates.py --help
    python3 tools/pipeline/find_dates.py DB --dry-run   # count the mentions by kind, nothing written
    python3 tools/pipeline/find_dates.py tools/pipeline/wbs_timeline.db

Tutorial:
    1. Run after new text has come in (extract_*.py, ocr_media.py); run_all.sh does it before build.py.
    2. Read the counts per kind with their year ranges; a year outside 1967-2026 cannot appear.
    3. build.py and make_dates_infer.py use the score >= 2 mentions to date files and models.

Related: tools/pipeline/build.py, tools/pipeline/make_dates_infer.py, tools/pipeline/scan_one.py
"""
import argparse, collections, re, sqlite3

Y4 = r'(19(?:6[7-9]|[7-9]\d)|20(?:[01]\d|2[0-6]))'   # Ward-Beck was founded in 1967; up to today
MONTHS = 'JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|SEPT|OCT|NOV|DEC'
MON_FULL = r'(?:JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER|' + MONTHS + r')\.?'
LABEL = r'(?:DATE[D]?|ISSUED?|ISS\.?|REV(?:ISED|ISION)?\.?|DRAWN|DWN|CHK|CHECKED|APP(?:ROVED|\'?D)?|PRINTED)'
MONTH_NUM = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}

PATTERNS = [
    ('copyright', 3, re.compile(r'(?:©|\(C\)|COPYRIGHT|COPR\.?)\s*(?:BY\s+)?(?:WARD[- ]BECK[^0-9\n]{0,30})?' + Y4, re.I)),
    ('labelled', 3, re.compile(LABEL + r'[\s:.\-]{0,6}(?:\d{1,2}[-/. ]){0,2}' + r'(?:' + MON_FULL + r'[\s,.\-]*)?' + r'(\'?\d{2}|' + Y4[1:-1] + r')\b(?![-/.]\d)', re.I)),
    ('manual_issue', 3, re.compile(r'(?:MANUAL\s*)?I\s?S\s?S\s?U\s?E\b.{0,45}?' + Y4, re.I)),
    ('month', 2, re.compile(r'\b(' + MON_FULL + r')[\s,.\-]+(?:\d{1,2}(?:ST|ND|RD|TH)?[\s,.\-]+)?(19[6-9]\d|20[0-2]\d|\'?[6-9]\d)\b', re.I)),
    # NNN-NN-NNN is Ward-Beck's drawing-number format, so only slash dates with a valid month/day count
    ('numeric', 2, re.compile(r'(?<![\d/.])(\d{1,2})/(\d{1,2})/(19[6-9]\d|20[0-2]\d|[6-9]\d)(?![\d/.])')),
    ('year', 1, re.compile(r'(?<![\d\-./#$])' + Y4 + r'(?![\d\-./%])')),
]


def to_year(s):
    s = s.strip("'")
    y = int(s)
    if y < 100:
        y = y + 1900 if y >= 67 else 0
    return y if 1967 <= y <= 2026 else None   # two-digit years only ever mean 19xx


def parse(kind, m):
    g = m.groups()
    if kind in ('copyright', 'year', 'manual_issue'):
        return to_year(g[0]), None
    if kind == 'labelled':
        return to_year(g[-1] if g[-1] else g[-2]), None
    if kind == 'month':
        return to_year(g[1]), MONTH_NUM.get(g[0].upper()[:3])
    if kind == 'numeric':
        a, b = int(g[0]), int(g[1])
        if not (1 <= a <= 31 and 1 <= b <= 31 and min(a, b) <= 12):
            return None, None
        return to_year(g[2]), (a if b > 12 else b if a > 12 else None)   # mm/dd or dd/mm; month only if unambiguous


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('--dry-run', action='store_true', help='count the mentions by kind, write nothing')
    a = ap.parse_args()
    if a.dry_run:
        con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True)
    else:
        con = sqlite3.connect(a.db)
        con.executescript("""
        DROP TABLE IF EXISTS dates;
        CREATE TABLE dates (doc_id INTEGER, page INTEGER, kind TEXT, score INTEGER, year INTEGER, month INTEGER,
                            raw TEXT, context TEXT);
        """)
    kinds = collections.Counter()
    rows = con.execute('SELECT doc_id, page, text FROM pages').fetchall()
    n = 0
    for doc_id, page, text in rows:
        flat = re.sub(r'\s+', ' ', text or '')
        taken = []   # spans already claimed by a stronger pattern
        for kind, score, rx in PATTERNS:
            for m in rx.finditer(flat):
                if any(a < m.end() and m.start() < b for a, b in taken):
                    continue
                year, month = parse(kind, m)
                if not year:
                    continue
                taken.append(m.span())
                ctx = flat[max(0, m.start() - 60): m.end() + 60]
                k, sc = kind, score
                if kind == 'copyright' and not re.search(r'WARD|WBS', ctx, re.I):
                    k, sc = 'copyright (other company)', 1   # e.g. "Copyright 1987 OrCAD" in a tool's output
                kinds[k] += 1
                if not a.dry_run:
                    con.execute('INSERT INTO dates VALUES (?,?,?,?,?,?,?,?)',
                                (doc_id, page, k, sc, year, month, m.group(0), ctx))
                n += 1
    if a.dry_run:
        print(n, 'date mentions would be stored (nothing written):', dict(kinds))
        return
    con.commit()
    print(n, 'date mentions')
    for r in con.execute('SELECT kind, COUNT(*), MIN(year), MAX(year) FROM dates GROUP BY kind'):
        print(' ', r)


if __name__ == '__main__':
    main()
