"""Stage 1: pull page text out of every module PDF into the timeline database.

PDFs with a text layer are read in full with pdftotext. Scanned PDFs are OCR'd with EasyOCR (CPU),
by default only the first 2 and last 4 pages, where the cover/copyright and drawing title blocks live;
with --all, every page. Resumable: pages already in the database are skipped.

usage: <ocr venv python> extract_text.py DB_PATH WORKERS [--all] DIR [DIR ...]
"""
import hashlib, os, sqlite3, subprocess, sys, tempfile
from multiprocessing import Pool

DB, WORKERS = sys.argv[1], int(sys.argv[2])
ALL_PAGES = '--all' in sys.argv
DIRS = [a for a in sys.argv[3:] if a != '--all']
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
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    ocr_jobs = []
    for MODULES in DIRS:
      for root, _, files in os.walk(MODULES):
        for fn in sorted(files):
            if not fn.lower().endswith('.pdf') or 'RTO-144 Connections' in fn:
                continue
            path = os.path.join(root, fn)
            rel = os.path.relpath(path, MODULES)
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
