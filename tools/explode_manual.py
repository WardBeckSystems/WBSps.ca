#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Split big PDF manual packages into a folder per section, each piece under 1 MB, with its OCR beside it.

For each package listed in _catalog/manual_sections.json (repo, file, folder, title, sections with their page
ranges), in that repo's clone: <folder>/<section>/ gets the section's pages as a PDF, cut by Ghostscript so it keeps
only the fonts and pictures it uses (pdfseparate + pdfunite when gs fails); a piece over 1 MB is halved until each part
is under it. Beside each piece goes <piece>.md, its pages' OCR taken from the package's note (### Page n). The folder
gets a README.md page map. The package and its note are then removed with git rm, and _catalog/exploded.json records
{old file name: its first piece, from the WBSps.ca root} so old links still open the manual. A package already removed is
rebuilt from git's last copy of it. (User: "the R2K manual should have been exploded".)

Reads:   _catalog/manual_sections.json; each package PDF and its .md note in its repo clone (wbs_home.repos()), or
         git history of the clone when it was already exploded
Writes:  in each clone, <folder>/<section>/*.pdf + .md and <folder>/README.md, and `git rm` of the package (staged in
         the clone, not committed); _catalog/exploded.json
Status:  active
Rerun:   safe: each section folder is emptied and rebuilt, the same pieces come out; exploded.json is updated
Needs:   Ghostscript (gs), poppler-utils (pdfseparate, pdfunite), git

Usage:
    python3 tools/explode_manual.py --help
    python3 tools/explode_manual.py --dry-run     # print each package's README page map, no PDFs cut
    python3 tools/explode_manual.py               # cut every package listed, git rm the packages

Tutorial:
    1. Add the package to _catalog/manual_sections.json: repo, file (path in the clone), folder (where the sections
       go), title, about, and sections as [name "NN - Title", first page, last page, what].
    2. Run --dry-run and read the page map: every page of the package should be in one section.
    3. Run it. Check a few pieces open, are under 1 MB, and that their .md holds the right pages' text.
    4. In the clone: commit and push the new folders and the removal. Then commit _catalog/exploded.json in WBSps.ca
       with an explicit path, and run tools/relink_media.py so site links reach the first piece.

Related: tools/relink_media.py, tools/make_console_series_pages.py, tools/wbs_home.py
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import wbs_home  # noqa: E402

DATA = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'manual_sections.json')
OUT = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'exploded.json')
LIMIT = 1_000_000


def pages_pdf(src, a, b, dst):
    """Pages a..b of src as their own PDF. Ghostscript rewrites them with only the fonts and pictures they use (a page
    cut out with pdfseparate keeps the whole package's shared resources: 3 MB a page); scans pass through as JPEG."""
    r = subprocess.run(['gs', '-q', '-dNOPAUSE', '-dBATCH', '-dSAFER', '-sDEVICE=pdfwrite', '-dPassThroughJPEGImages=true',
                        f'-dFirstPage={a}', f'-dLastPage={b}', f'-sOutputFile={dst}', src], capture_output=True)
    if r.returncode == 0 and os.path.exists(dst) and os.path.getsize(dst) > 0:
        return
    with tempfile.TemporaryDirectory() as t:
        subprocess.run(['pdfseparate', '-f', str(a), '-l', str(b), src, os.path.join(t, 'p%04d.pdf')], check=True)
        parts = sorted(os.path.join(t, f) for f in os.listdir(t))
        if len(parts) == 1:
            os.replace(parts[0], dst)
        else:
            subprocess.run(['pdfunite'] + parts + [dst], check=True)


def pieces(src, a, b, base):
    """[(first, last, path)] for pages a..b: the whole section, else halves until each is under 1 MB."""
    pages_pdf(src, a, b, base + '.pdf')
    if os.path.getsize(base + '.pdf') <= LIMIT or a == b:
        return [(a, b, base + '.pdf')]
    os.remove(base + '.pdf')
    n = 1
    while True:
        n += 1
        size = -(-(b - a + 1) // n)
        spans = [(s, min(b, s + size - 1)) for s in range(a, b + 1, size)]
        out = []
        for i, (x, y) in enumerate(spans, 1):
            p = f'{base} - part {i} of {len(spans)}.pdf'
            pages_pdf(src, x, y, p)
            out.append((x, y, p))
        if all(os.path.getsize(p) <= LIMIT or x == y for x, y, p in out) or size == 1:
            return out
        for _, _, p in out:
            os.remove(p)


def ocr_pages(note):
    """{page: its block} from the package's OCR note (### Page n)."""
    t = open(note, encoding='utf-8').read() if os.path.exists(note) else ''
    return {int(m.group(1)): m.group(0).rstrip() for m in re.finditer(r'### Page (\d+)\n.*?(?=\n### Page |\n## |\Z)', t, re.S)}


def main():
    ap = argparse.ArgumentParser(description='Split PDF manual packages into a folder per section (each piece under 1 MB).')
    ap.add_argument('--dry-run', action='store_true', help='print the page maps, cut nothing, write nothing')
    a = ap.parse_args()
    repos = wbs_home.repos()
    done = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    scratch = []
    for m in json.load(open(DATA, encoding='utf-8'))['manuals']:
        clone = repos[m['repo']]
        src = os.path.join(clone, m['file'])
        stem = os.path.splitext(os.path.basename(m['file']))[0]
        if not os.path.exists(src):
            # already exploded: rebuild from git's copy of the package
            blob = subprocess.run(['git', '-C', clone, 'log', '-1', '--format=%H^', '--diff-filter=D', '--', m['file']],
                                  capture_output=True, text=True).stdout.strip()
            if not blob:
                print('missing', src); continue
            tmp = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
            tmp.write(subprocess.run(['git', '-C', clone, 'show', f'{blob}:{m["file"]}'], capture_output=True).stdout)
            tmp.close(); src_pdf = tmp.name
            note_txt = subprocess.run(['git', '-C', clone, 'show', f'{blob}:{m["file"]}.md'], capture_output=True, text=True).stdout
            ntmp = src_pdf + '.md'; open(ntmp, 'w', encoding='utf-8').write(note_txt); note = ntmp
            scratch += [src_pdf, ntmp]   # git's copy, removed at the end
        else:
            src_pdf, note = src, src + '.md'
        ocr = ocr_pages(note)
        folder = os.path.join(clone, m['folder'])
        rows, first = [], None
        for name, p0, p1, what in m['sections']:
            d = os.path.join(folder, name)
            if a.dry_run:
                rows.append((name, p0, p1, what, 1)); continue
            os.makedirs(d, exist_ok=True)
            for f in os.listdir(d):
                os.remove(os.path.join(d, f))
            title = name.split(' - ', 1)[1]
            got = pieces(src_pdf, p0, p1, os.path.join(d, f'{stem} - {title}'))
            for x, y, p in got:
                first = first or p
                body = [f'# {os.path.basename(p)}', '',
                        f'Pages {x}–{y} of [{os.path.basename(m["file"])}](../README.md) ({m["title"]}), section {name}.', '']
                body += [ocr[i].replace(f'### Page {i}', f'### Page {i} (package page)') for i in range(x, y + 1) if i in ocr]
                open(p + '.md', 'w', encoding='utf-8').write('\n'.join(body) + '\n')
            rows.append((name, p0, p1, what, len(got)))
        total = m['sections'][-1][2]
        readme = [f'# {m["title"]}', '', f'{m["about"]}; here each section is its own folder (its PDF and the OCR text beside it, '
                  'every piece under 1 MB).', '', '| Section | Pages | |', '|---|---|---|']
        for name, p0, p1, what, n in rows:
            readme.append(f'| [{name}]({quote(name)}/) | {p0}–{p1} | {what}{(" · " if what else "") + f"{n} parts" if n > 1 else ""} |'
                          if p0 != p1 else f'| [{name}]({quote(name)}/) | {p0} | {what} |')
        readme += ['', f'Split from `{os.path.basename(m["file"])}` ({total} pages) by `tools/explode_manual.py` '
                   '(sections in `_catalog/manual_sections.json`).', '', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)', '']
        if a.dry_run:
            print('\n'.join(readme)); continue
        open(os.path.join(folder, 'README.md'), 'w', encoding='utf-8').write('\n'.join(readme))
        done[os.path.basename(m['file'])] = os.path.relpath(first, ROOT).replace(os.sep, '/')
        if os.path.exists(src):
            subprocess.run(['git', '-C', clone, 'rm', '-q', '--', m['file']] + ([m['file'] + '.md'] if os.path.exists(src + '.md') else []), check=True)
        print(f'{m["file"]}: {len(rows)} sections -> {m["folder"]}/')
    if not a.dry_run:
        json.dump(done, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    for f in scratch:
        os.remove(f)


if __name__ == '__main__':
    main()
