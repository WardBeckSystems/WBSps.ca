#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Read the text of every picture and every PDF page under the given folders into the timeline database.

Walks each folder (skipping thumbnail, compiled and Trash folders). Each distinct file (by SHA-256) is registered once in
`documents`. A PDF with a text layer is read page by page with pdftotext; a scanned PDF is drawn at 150 dpi
(pdftoppm) and every image is scaled to at most 2200 px, then read with EasyOCR. Images under 300 px are taken for
thumbnails and skipped. Pages already in `pages` are skipped, and each page is checked again just before it is read,
so a GPU run (forwards) and a CPU run (OCR_REVERSE=1, backwards) can share one list. A GPU out-of-memory page is
retried smaller; an unreadable file is stored as "[OCR failed: …]" so the run goes on.

Reads:   DIR [DIR ...] (images .jpg .jpeg .png .tif .tiff .bmp .gif and .pdf); DB tables documents, pages
Writes:  DB tables documents and pages (rows added or replaced, never removed); OCR_PROGRESS file if set
Status:  active (by hand and from ocr_everything*.sh, ocr_queue.sh, final_queue*.sh, before run_all.sh)
Rerun:   safe; resumable, only pages not yet read are OCR'd
Needs:   easyocr + torch + Pillow (public/extractors/ocr_tool/venv or venv-gpu), poppler-utils (pdfinfo, pdftotext, pdftoppm).
         Environment: OCR_GPU=1 (use the GPU), OCR_REVERSE=1 (work from the end), OCR_PROGRESS=<file> ("<done> <total>")

Usage:
    python3 tools/pipeline/ocr_media.py --help
    <ocr venv python> tools/pipeline/ocr_media.py DB_PATH WORKERS DIR [DIR ...] --dry-run   # count the queue, no OCR
    OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/ocr_media.py tools/pipeline/wbs_timeline.db 1 DIR

Tutorial:
    1. Use the OCR venv's python (public/extractors/ocr_tool/venv-gpu with OCR_GPU=1 and 1 worker on the 6 GB card,
       or venv with 3 workers on the CPU). Point it at the folders with new pictures or PDFs.
    2. --dry-run first: it registers nothing and prints how many pages a real run would OCR (the walk still hashes
       every file, so it takes a while on a big folder).
    3. Run it; it prints "OCR n/total" every 25 pages. Stop it any time, start it again to resume.
    4. Then ocr_spell.py (corrected copies) and run_all.sh (dates, filing, pages).

Related: tools/pipeline/ocr_everything.sh, tools/pipeline/extract_text.py, tools/pipeline/ocr_spell.py, tools/forum_quotes.py
"""
import argparse, hashlib, os, sqlite3, subprocess, tempfile, time
from multiprocessing import Pool

DB, WORKERS = None, 1   # set by main(), and in each worker process by _init()
IMAGES = {'.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif'}
MAX_SIDE = 2200
GPU = os.environ.get('OCR_GPU') == '1'   # needs a torch build for this GPU (venv-gpu)
MIN_SIDE = 300                           # smaller images are thumbnails of larger ones
SKIP_DIR = ('/Thumb', '/thumbs', '/_thumbs', '/compiled', '/.Trash')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


_reader = None


def _init(db, workers):
    """Pool initializer: the database path and worker count in each worker process."""
    global DB, WORKERS
    DB, WORKERS = db, workers


def already_done(doc_id, page):
    """Another OCR process (GPU forwards, CPU backwards) may have read this page since the job list was made."""
    try:
        c = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=30)
        return c.execute('SELECT 1 FROM pages WHERE doc_id=? AND page=?', (doc_id, page or 1)).fetchone() is not None
    except sqlite3.Error:
        return False


def ocr(job):
    global _reader
    doc_id, path, page = job
    if already_done(doc_id, page):
        return doc_id, page or 1, None
    if _reader is None:
        import torch, easyocr
        torch.set_num_threads(max(1, os.cpu_count() // WORKERS))
        _reader = easyocr.Reader(['en'], gpu=GPU, verbose=False)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    with tempfile.TemporaryDirectory() as tmp:
        img = os.path.join(tmp, 'p.png')
        try:
            if page is None:
                im = Image.open(path)
                im = im.convert('L')
                im.thumbnail((MAX_SIDE, MAX_SIDE))
                im.save(img)
            else:
                subprocess.run(['pdftoppm', '-r', '150', '-gray', '-png', '-f', str(page), '-l', str(page),
                                '-singlefile', path, img[:-4]], check=False)
            try:
                text = '\n'.join(_reader.readtext(img, detail=0, paragraph=True)) if os.path.exists(img) else ''
            except RuntimeError as e:   # GPU out of memory on a big page: free it and retry at a smaller size
                if 'out of memory' not in str(e).lower():
                    raise
                import torch
                torch.cuda.empty_cache()
                small = Image.open(img)
                small.thumbnail((1400, 1400))
                small.save(img)
                text = '\n'.join(_reader.readtext(img, detail=0, paragraph=True))
        except Exception as e:   # unreadable/corrupt image: record it rather than stop the run
            text = f'[OCR failed: {e}]'
    return doc_id, page or 1, text


PROGRESS = os.environ.get('OCR_PROGRESS')   # optional file the status page reads: "<done> <total>"


def main():
    global DB, WORKERS
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('workers', type=int, help='OCR processes (1 on the 6 GB GPU, 3 on the CPU)')
    ap.add_argument('dirs', nargs='+', metavar='DIR', help='folders to read')
    ap.add_argument('--dry-run', action='store_true', help='count what would be read; register and OCR nothing')
    args = ap.parse_args()
    DB, WORKERS, DIRS = args.db, args.workers, args.dirs
    if args.dry_run:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=60)
    else:
        con = sqlite3.connect(DB, timeout=60)
        con.executescript('''
        CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, sha256 TEXT UNIQUE, path TEXT, code TEXT,
          category TEXT, pages INTEGER, has_text_layer INTEGER, pdf_creation_date TEXT);
        CREATE TABLE IF NOT EXISTS pages (doc_id INTEGER, page INTEGER, method TEXT, text TEXT, PRIMARY KEY (doc_id, page));
        ''')
    jobs, new_docs, text_pages = [], 0, 0
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    seen = set()
    for top in DIRS:
        for root, _, files in os.walk(top):
            if any(k in root for k in SKIP_DIR):
                continue
            for fn in sorted(files):
                ext = os.path.splitext(fn)[1].lower()
                if ext not in IMAGES and ext != '.pdf':
                    continue
                path = os.path.join(root, fn)
                if ext in IMAGES:
                    try:
                        with Image.open(path) as im:
                            if max(im.size) < MIN_SIDE:
                                continue
                    except Exception:
                        continue   # not a readable image
                h = sha(path)
                if h in seen:
                    continue
                seen.add(h)
                row = con.execute('SELECT id, pages, has_text_layer FROM documents WHERE sha256=?', (h,)).fetchone()
                if row is None:
                    n, has_text, created = 1, 0, ''
                    if ext == '.pdf':
                        info = subprocess.run(['pdfinfo', path], capture_output=True, text=True).stdout
                        meta = dict(l.split(':', 1) for l in info.splitlines() if ':' in l)
                        n, created = int(meta.get('Pages', '1').strip() or 1), meta.get('CreationDate', '').strip()
                        sample = subprocess.run(['pdftotext', '-q', '-l', '3', path, '-'], capture_output=True, text=True).stdout
                        has_text = int(sum(c.isalnum() for c in sample) > 300)
                    if args.dry_run:   # a new file: count its pages, register nothing
                        new_docs += 1
                        if ext == '.pdf' and has_text:
                            text_pages += n
                        else:
                            jobs += [None] * (n if ext == '.pdf' else 1)
                        continue
                    # OR IGNORE: another OCR process may have registered the same file a moment ago
                    con.execute('INSERT OR IGNORE INTO documents (sha256, path, code, category, pages, has_text_layer, '
                                'pdf_creation_date) VALUES (?,?,?,?,?,?,?)', (h, path, '', 'media', n, has_text, created))
                    row = con.execute('SELECT id, pages, has_text_layer FROM documents WHERE sha256=?', (h,)).fetchone()
                doc_id, n, has_text = row
                done = {p for (p,) in con.execute('SELECT page FROM pages WHERE doc_id=?', (doc_id,))}
                if ext == '.pdf' and has_text:
                    for p in range(1, n + 1):
                        if p not in done and args.dry_run:
                            text_pages += 1
                        elif p not in done:
                            t = subprocess.run(['pdftotext', '-q', '-layout', '-f', str(p), '-l', str(p), path, '-'],
                                               capture_output=True, text=True).stdout
                            con.execute('INSERT INTO pages VALUES (?,?,?,?)', (doc_id, p, 'text', t))
                elif ext == '.pdf':
                    jobs += [(doc_id, path, p) for p in range(1, n + 1) if p not in done]
                elif 1 not in done:
                    jobs.append((doc_id, path, None))
                if not args.dry_run:
                    con.commit()
    if args.dry_run:
        print(f'dry run: {new_docs} new files; {len(jobs)} images/pages to OCR, '
              f'{text_pages} text-layer pages to read; nothing written')
        return
    if os.environ.get('OCR_REVERSE') == '1':   # a second process can work from the other end of the list
        jobs.reverse()
    print(f'{len(jobs)} images/pages queued for OCR', flush=True)
    if PROGRESS:
        with open(PROGRESS, 'w') as f:
            f.write(f'0 {len(jobs)}\n')
    with Pool(WORKERS, initializer=_init, initargs=(DB, WORKERS)) as pool:
        for i, (doc_id, page, text) in enumerate(pool.imap_unordered(ocr, jobs), 1):
            if text is None:   # done by the other process meanwhile
                continue
            for attempt in range(30):   # other tools write to the same database; wait for them instead of crashing
                try:
                    con.execute('INSERT OR REPLACE INTO pages VALUES (?,?,?,?)', (doc_id, page, 'ocr', text))
                    con.commit()
                    break
                except sqlite3.OperationalError as e:
                    if 'locked' not in str(e):
                        raise
                    time.sleep(10)
            if i % 25 == 0 or i == len(jobs):
                print(f'OCR {i}/{len(jobs)}', flush=True)
                if PROGRESS:
                    with open(PROGRESS, 'w') as f:
                        f.write(f'{i} {len(jobs)}\n')


if __name__ == '__main__':
    main()
