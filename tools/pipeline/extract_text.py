#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Stage 1: pull the page text out of every module and product PDF into the timeline database, OCR where there is none.

A PDF whose first three pages give more than 300 letters and digits has a text layer and is read in full with
pdftotext (method 'text'). A scanned PDF is rendered (pdftoppm, 150 dpi, grey) and read with EasyOCR on the CPU in
WORKERS processes (method 'ocr'): by default only the first 2 and last 4 pages, where the cover / copyright and the
drawing title blocks are; with --all, every page. Category and code come from the path under each DIR
(<CATEGORY>/<CODE>/...). RTO-144 connection sheets are skipped. Symbolic links are followed, because
2026/Modules/<CAT>/<M> are links into the module repos in Github.WardBeckSystems/.

Reads:   each DIR (normally WBSps.ca/2026/Modules and 2026/Products: the pipeline's working tree, not the site)
Writes:  DB tables documents and pages (created if missing); new pages only
Status:  active (by hand or ocr_queue2.sh, before run_all.sh; ocr_media.py does the other scans)
Rerun:   yes, resumable: documents are known by SHA-256, pages already stored are skipped
Needs:   pdfinfo, pdftotext, pdftoppm (poppler-utils); for OCR the OCR venv (easyocr, torch)

Usage:
    python3 tools/pipeline/extract_text.py --help
    python3 tools/pipeline/extract_text.py DB WORKERS DIR [DIR ...] --dry-run   # count new PDFs, nothing written
    2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/extract_text.py tools/pipeline/wbs_timeline.db 3 --all 2026/Modules 2026/Products

Tutorial:
    1. Use the OCR venv's python (easyocr is only there); WORKERS 3 suits an 8-core machine.
    2. It prints how many pages it queued for OCR, then "OCR i/n" every 25 pages; it can be stopped and run again.
    3. Afterwards run find_dates.py and then run_all.sh, so the new text dates and names the files.

Related: tools/pipeline/ocr_media.py, tools/pipeline/ocr_queue2.sh, tools/pipeline/find_dates.py
"""
import argparse, hashlib, os, sqlite3, subprocess, tempfile
from multiprocessing import Pool

WORKERS = 1   # set by main(); the OCR worker processes read it (forked after it is set)
OCR_HEAD, OCR_TAIL, OCR_DPI = 2, 4, 150

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY, sha256 TEXT UNIQUE, path TEXT, code TEXT, category TEXT,
  pages INTEGER, has_text_layer INTEGER, pdf_creation_date TEXT);
CREATE TABLE IF NOT EXISTS pages (
  doc_id INTEGER REFERENCES documents(id), page INTEGER, method TEXT, text TEXT,
  PRIMARY KEY (doc_id, page));
"""


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def pdfinfo(path):
    out = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
    info = dict(l.split(':', 1) for l in out.splitlines() if ':' in l)
    return int(info.get('Pages', '0').strip() or 0), info.get('CreationDate', '').strip()


def page_text(path, page):
    return subprocess.run(['pdftotext', '-q', '-layout', '-f', str(page), '-l', str(page), path, '-'],
                          capture_output=True, text=True).stdout


_reader = None


def ocr_page(job):
    global _reader
    doc_id, path, page = job
    if _reader is None:
        import torch, easyocr
        torch.set_num_threads(max(1, os.cpu_count() // WORKERS))
        _reader = easyocr.Reader(['en'], gpu=False, verbose=False)
    with tempfile.TemporaryDirectory() as tmp:
        base = os.path.join(tmp, 'p')
        subprocess.run(['pdftoppm', '-r', str(OCR_DPI), '-gray', '-png', '-f', str(page), '-l', str(page),
                        '-singlefile', path, base], check=False)
        img = base + '.png'
        if not os.path.exists(img):
            return doc_id, page, ''
        return doc_id, page, '\n'.join(_reader.readtext(img, detail=0, paragraph=True))


def main():
    global WORKERS
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('workers', type=int, help='OCR processes')
    ap.add_argument('dirs', nargs='+', help='folders of <CATEGORY>/<CODE>/... PDFs, e.g. 2026/Modules 2026/Products')
    ap.add_argument('--all', action='store_true', help='OCR every page of a scanned PDF, not only the first 2 and last 4')
    ap.add_argument('--dry-run', action='store_true', help='count the new PDFs, write nothing, OCR nothing')
    a = ap.parse_intermixed_args()
    DB, WORKERS, ALL_PAGES = a.db, a.workers, a.all
    if a.dry_run:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
        new = 0
        for top in a.dirs:
            for root, ds, files in os.walk(top, followlinks=True):
                ds[:] = [d for d in ds if d != '.git']
                for fn in files:
                    if fn.lower().endswith('.pdf') and 'RTO-144 Connections' not in fn and \
                            not con.execute('SELECT 1 FROM documents WHERE sha256=?', (sha(os.path.join(root, fn)),)).fetchone():
                        new += 1
        print(f'{new} new PDFs would be read (nothing written)')
        return
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    ocr_jobs = []
    for top in a.dirs:
        for root, ds, files in os.walk(top, followlinks=True):
            ds[:] = [d for d in ds if d != '.git']
            for fn in sorted(files):
                if not fn.lower().endswith('.pdf') or 'RTO-144 Connections' in fn:
                    continue
                path = os.path.join(root, fn)
                rel = os.path.relpath(path, top)
                parts = rel.split(os.sep)
                category, code = (parts[0], parts[1]) if len(parts) >= 3 else ('', parts[0])
                h = sha(path)
                row = con.execute('SELECT id, has_text_layer, pages FROM documents WHERE sha256=?', (h,)).fetchone()
                if row is None:
                    n, created = pdfinfo(path)
                    sample = ''.join(page_text(path, p) for p in range(1, min(n, 3) + 1))
                    has_text = int(sum(c.isalnum() for c in sample) > 300)
                    cur = con.execute('INSERT INTO documents (sha256, path, code, category, pages, has_text_layer, '
                                      'pdf_creation_date) VALUES (?,?,?,?,?,?,?)', (h, rel, code, category, n, has_text, created))
                    doc_id = cur.lastrowid
                else:
                    doc_id, has_text, n = row
                done = {p for (p,) in con.execute('SELECT page FROM pages WHERE doc_id=?', (doc_id,))}
                if has_text:
                    for p in range(1, n + 1):
                        if p not in done:
                            con.execute('INSERT INTO pages VALUES (?,?,?,?)', (doc_id, p, 'text', page_text(path, p)))
                else:
                    wanted = (range(1, n + 1) if ALL_PAGES else
                              sorted(set(range(1, min(OCR_HEAD, n) + 1)) | set(range(max(1, n - OCR_TAIL + 1), n + 1))))
                    ocr_jobs += [(doc_id, path, p) for p in wanted if p not in done]
                con.commit()
    print(f'text-layer pages stored; {len(ocr_jobs)} pages queued for OCR', flush=True)
    with Pool(WORKERS) as pool:
        for i, (doc_id, page, text) in enumerate(pool.imap_unordered(ocr_page, ocr_jobs), 1):
            con.execute('INSERT OR REPLACE INTO pages VALUES (?,?,?,?)', (doc_id, page, 'ocr', text))
            con.commit()
            if i % 25 == 0 or i == len(ocr_jobs):
                print(f'OCR {i}/{len(ocr_jobs)}', flush=True)


if __name__ == '__main__':
    main()
