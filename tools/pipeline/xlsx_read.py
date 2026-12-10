#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Read .xlsx workbooks without openpyxl, so the pipeline can read spreadsheets with the standard library alone.

read(path) opens the workbook as the zip it is, takes the shared strings, follows workbook.xml.rels to each sheet,
and yields (sheet_name, rows) with each row a list of cell strings (blank cells as ''; empty rows left out).
Formulas give their cached values. Run on its own it prints a workbook's sheets as pipe-separated rows.

Reads:   one .xlsx file
Writes:  nothing (prints to the screen when run on its own)
Status:  library (imported by extract_office.py and make_parts.py)
Rerun:   safe: read-only.
Needs:   standard library only

Usage:
    python3 tools/pipeline/xlsx_read.py --help
    python3 tools/pipeline/xlsx_read.py BOOK.xlsx              # every sheet, its rows separated by " | "
    python3 tools/pipeline/xlsx_read.py BOOK.xlsx --rows 10    # the first 10 rows of each sheet

    from xlsx_read import read
    for name, rows in read('BOOK.xlsx'): ...

Tutorial:
    1. To see what the pipeline will read from a workbook, run it on the file and look at the rows.
    2. A sheet that comes out empty or shifted usually has merged cells or inline rich text: check it in a
       spreadsheet program before blaming the parser.
    3. Keep read(path) as it is: extract_office.py and make_parts.py depend on its (name, rows) shape.

Related: tools/pipeline/extract_office.py, tools/pipeline/make_parts.py
"""
import argparse
import html
import re
import zipfile


def _col(ref):
    n = 0
    for ch in re.match(r'[A-Z]+', ref).group():
        n = n * 26 + ord(ch) - 64
    return n - 1


def read(path):
    z = zipfile.ZipFile(path)
    strings = []
    if 'xl/sharedStrings.xml' in z.namelist():
        x = z.read('xl/sharedStrings.xml').decode('utf-8')
        strings = [html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', si, re.S)))
                   for si in re.findall(r'<si>(.*?)</si>', x, re.S)]
    wb = z.read('xl/workbook.xml').decode('utf-8')
    rels = z.read('xl/_rels/workbook.xml.rels').decode('utf-8')
    target = {m.group(1): m.group(2) for m in re.finditer(r'Id="([^"]+)"[^>]*Target="([^"]+)"', rels)}
    target.update({m.group(2): m.group(1) for m in re.finditer(r'Target="([^"]+)"[^>]*Id="([^"]+)"', rels)})
    for m in re.finditer(r'<sheet [^>]*name="([^"]+)"[^>]*r:id="([^"]+)"', wb):
        name, rid = html.unescape(m.group(1)), m.group(2)
        t = target[rid].lstrip('/')
        t = t if t.startswith('xl/') else 'xl/' + t
        x = z.read(t).decode('utf-8')
        rows = []
        for rm in re.finditer(r'<row [^>]*>(.*?)</row>', x, re.S):
            row = {}
            for c in re.finditer(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', rm.group(1), re.S):
                ref, attrs, inner = c.groups()
                inner = inner or ''
                v = re.search(r'<v>(.*?)</v>', inner, re.S)
                if 't="s"' in attrs and v:
                    val = strings[int(v.group(1))]
                elif 't="inlineStr"' in attrs:
                    val = html.unescape(''.join(re.findall(r'<t[^>]*>(.*?)</t>', inner, re.S)))
                elif v:
                    val = html.unescape(v.group(1))
                else:
                    continue
                row[_col(ref)] = val.strip()
            if row:
                rows.append([row.get(i, '') for i in range(max(row) + 1)])
        yield name, rows


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('xlsx', help='the workbook to read')
    ap.add_argument('--rows', type=int, default=0, help='show only the first N rows of each sheet (0: all)')
    a = ap.parse_args()
    for name, rows in read(a.xlsx):
        print(f'## {name} ({len(rows)} rows)')
        for r in rows[:a.rows or None]:
            print(' | '.join(r))
        print()


if __name__ == '__main__':
    main()
