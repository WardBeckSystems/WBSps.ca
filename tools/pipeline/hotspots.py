#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Hover links in the viewer: where a module number is printed on a drawing, scan or manual page, link it to its wiki page.

The pages that name a module (the mentions table, from make_mentions.py) are read again with EasyOCR for word boxes;
the boxes are cached in the database (table hot_boxes: sha256, page, image width and height, boxes as JSON), so only
new pages are read. A PDF page is rendered with pdftoppm at 150 dpi; a picture is shrunk to 2200 px (1400 px on a
second try when the GPU runs out of memory). Every box whose text holds a known module number becomes a hotspot,
narrowed to the number's share of the phrase. Mentions with no box (PDF pages, which the browser draws itself, and
pages not read yet) are listed by page only.

Reads:   DB tables modules, files, mentions, hot_boxes; the filed pictures and PDFs under ROOT
Writes:  DB table hot_boxes (new pages added); ROOT/_catalog/hotspots.js:
         window.HOTSPOTS = {dest: [[page, x0, y0, x1, y1, code], ...]} with coordinates as fractions of the page
         Root mode (--site, --check): reads no pages; SITE/_catalog/hotspots.js (each file also under its path now:
         tools/where_now.py) through make_site.publish
Status:  active (run_all.sh, with the OCR venv's python)
Rerun:   incremental: pages already in hot_boxes are not read again; hotspots.js is rewritten every run
Needs:   easyocr, Pillow, torch (the OCR venv: public/extractors/ocr_tool/venv-gpu); pdftoppm (poppler-utils);
         a GPU when OCR_GPU=1. Only the standard library with --no-ocr.

DB is the timeline database (tools/pipeline/wbs_timeline.db, a link into 2026/timelines/). ROOT is the archive
working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026): the files table's dest paths are relative to it.

Usage:
    python3 tools/pipeline/hotspots.py --help
    python3 tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # pages still to read, nothing written
    python3 tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db 2026 --no-ocr    # only rewrite hotspots.js
    OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db 2026
    python3 tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db --site     # root mode
    python3 tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db --check    # exit 1 on drift

Tutorial:
    1. Run make_mentions.py first (run_all.sh does): it decides which pages name a module.
    2. --dry-run says how many pages still need word positions. Hundreds take a while on the CPU; use OCR_GPU=1.
    3. Run it with the OCR venv's python. HOTSPOTS_NO_OCR=1 (or --no-ocr) skips the reading and only writes the file.
    4. Open a drawing in viewer.html and hover a module number: it should link to the module's page.

Related: tools/pipeline/make_mentions.py, tools/pipeline/make_contents.py (uses hot_boxes), tools/pipeline/run_all.sh
"""
import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_mentions import CODE, canon

SITE = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'WBSps.ca'))   # the site root
IMG = ('.jpg', '.jpeg', '.png', '.gif', '.tif', '.tiff', '.bmp', '.webp')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('root', nargs='?', default=os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '2026')),
                    help='the archive working tree the files are filed in (default WBSps.ca/2026)')
    ap.add_argument('--site', nargs='?', const=SITE, default=None,
                    help=f'root mode: read no pages; write _catalog/hotspots.js at this site root through the publishing gate (default {SITE})')
    ap.add_argument('--check', action='store_true', help='root mode: write nothing; exit 1 when hotspots.js differs')
    ap.add_argument('--no-ocr', action='store_true', help='read no pages, only write hotspots.js (as HOTSPOTS_NO_OCR=1)')
    ap.add_argument('--dry-run', action='store_true', help='count the pages still to read, write nothing')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    if a.check:
        a.site = a.site or SITE
    site, quiet, check = a.site, a.check or a.dry_run, a.check   # (a is reused below for the code's share of a box)
    if a.dry_run or a.site:
        con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True)
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name='hot_boxes'").fetchone():
            con.execute('CREATE TEMP TABLE hot_boxes (sha256 TEXT, page INTEGER, w INTEGER, h INTEGER, data TEXT)')
    else:
        con = sqlite3.connect(a.db, timeout=120)
        con.execute('CREATE TABLE IF NOT EXISTS hot_boxes (sha256 TEXT, page INTEGER, w INTEGER, h INTEGER, data TEXT, PRIMARY KEY (sha256, page))')
    known = {c for (c,) in con.execute('SELECT code FROM modules')}
    dests = {}
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        dests.setdefault(h, []).append(d)
    done = {(h, p) for h, p in con.execute('SELECT sha256, page FROM hot_boxes')}
    todo = [(h, p) for h, p in con.execute('SELECT DISTINCT sha256, page FROM mentions ORDER BY sha256, page')
            if (h, p) not in done and h in dests and dests[h][0].lower().endswith(IMG + ('.pdf',))]
    print(f'{len(todo)} pages to read for word positions' + (' (root mode: not read)' if a.site else ''), flush=True)
    if a.dry_run and not a.site:
        return
    if todo and not a.site and not a.no_ocr and os.environ.get('HOTSPOTS_NO_OCR') != '1':
        import easyocr
        from PIL import Image
        Image.MAX_IMAGE_PIXELS = None
        reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
        for i, (h, page) in enumerate(todo, 1):
            src = os.path.join(ROOT, dests[h][0])
            with tempfile.TemporaryDirectory() as tmp:
                img = os.path.join(tmp, 'p.png')
                try:
                    if src.lower().endswith('.pdf'):
                        subprocess.run(['pdftoppm', '-r', '150', '-gray', '-png', '-f', str(page), '-l', str(page), '-singlefile', src, img[:-4]],
                                       capture_output=True, timeout=300)
                    else:
                        im = Image.open(src).convert('L')
                        im.thumbnail((2200, 2200))
                        im.save(img)
                    if not os.path.exists(img):
                        continue
                    w, hh = Image.open(img).size
                    try:
                        res = reader.readtext(img)
                    except RuntimeError:   # GPU memory: once more, smaller
                        import torch
                        torch.cuda.empty_cache()
                        im = Image.open(img)
                        im.thumbnail((1400, 1400))
                        im.save(img)
                        w, hh = im.size
                        res = reader.readtext(img)
                except Exception as e:   # a bad scan or PDF page: skipped, read again next run
                    print('skip', dests[h][0], page, e, flush=True)
                    continue
            boxes = [[[round(float(min(x for x, _ in b))), round(float(min(y for _, y in b))),
                       round(float(max(x for x, _ in b))), round(float(max(y for _, y in b)))], t] for b, t, c in res]
            con.execute('INSERT OR REPLACE INTO hot_boxes VALUES (?,?,?,?,?)', (h, page, w, hh, json.dumps(boxes)))
            con.commit()
            if i % 50 == 0 or i == len(todo):
                print(f'word positions {i}/{len(todo)}', flush=True)
    spots = {}
    for h, page, w, hh, data in con.execute('SELECT sha256, page, w, h, data FROM hot_boxes'):
        for (x0, y0, x1, y1), t in json.loads(data):
            for m in CODE.finditer(t.upper()):
                c = canon(m.group(1))
                if c not in known:
                    c = re.sub(r'[A-Z]+$', '', c)
                if c not in known:
                    continue
                # the box holds the whole OCR phrase: narrow it to the code's share of the characters
                n = max(1, len(t))
                a, b = m.start() / n, m.end() / n
                fx0, fx1 = x0 + (x1 - x0) * a, x0 + (x1 - x0) * b
                spot = [page, round(fx0 / w, 4), round(y0 / hh, 4), round(fx1 / w, 4), round(y1 / hh, 4), c]
                for d in dests.get(h, []):
                    spots.setdefault(d, []).append(spot)
    # PDF pages and pages not yet read: listed by page, without a position
    for h, page, c in con.execute('SELECT DISTINCT sha256, page, code FROM mentions'):
        for d in dests.get(h, []):
            if not any(s[0] == page and s[5] == c for s in spots.get(d, [])):
                spots.setdefault(d, []).append([page, None, None, None, None, c])
    placed = sum(1 for v in spots.values() for s in v if s[1] is not None)
    if site:   # the files under their paths now too (the viewer opens repo paths since the wiki's root mode)
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
        import where_now, make_site
        for d in list(spots):
            q = where_now.where(d)
            if q and q not in spots:
                spots[q] = spots[d]
        make_site.configure(ROOT, site)
        st = make_site.publish('_catalog/hotspots.js', 'window.HOTSPOTS = ' + json.dumps(spots, separators=(',', ':')) + ';\n',
                               out=site, dry_run=quiet)
        print(f'hotspots: {placed} placed on the page, in {len(spots)} paths -> {site}/_catalog/hotspots.js ({st or "not published"})'
              + ('; nothing written' if quiet else ''))
        if check:
            sys.exit(0 if st == 'same' else 1)
        return
    os.makedirs(os.path.join(ROOT, '_catalog'), exist_ok=True)
    with open(os.path.join(ROOT, '_catalog', 'hotspots.js'), 'w', encoding='utf-8') as f:
        f.write('window.HOTSPOTS = ' + json.dumps(spots, separators=(',', ':')) + ';\n')
    print(f'hotspots: {placed} placed on the page, {sum(map(len, spots.values())) - placed} by page only, in {len(spots)} files')


if __name__ == '__main__':
    main()
