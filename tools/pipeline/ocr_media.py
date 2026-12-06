"""OCR every image and every PDF page under the given folders into the timeline database.

Images are scaled to at most 2200 px on the long side before OCR. PDFs with a text layer are read with
pdftotext; scanned PDFs are OCR'd page by page. Identical files (same SHA-256) are processed once.
Resumable.

usage: <ocr venv python> ocr_media.py DB_PATH WORKERS DIR [DIR ...]
"""
import hashlib, os, sqlite3, subprocess, sys, tempfile
from multiprocessing import Pool

DB, WORKERS, DIRS = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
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
    con = sqlite3.connect(DB, timeout=60)
    con.executescript('''
    CREATE TABLE IF NOT EXISTS documents (id INTEGER PRIMARY KEY, sha256 TEXT UNIQUE, path TEXT, code TEXT,
      category TEXT, pages INTEGER, has_text_layer INTEGER, pdf_creation_date TEXT);
    CREATE TABLE IF NOT EXISTS pages (doc_id INTEGER, page INTEGER, method TEXT, text TEXT, PRIMARY KEY (doc_id, page));
    ''')
    jobs = []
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
                    # OR IGNORE: another OCR process may have registered the same file a moment ago
                    con.execute('INSERT OR IGNORE INTO documents (sha256, path, code, category, pages, has_text_layer, '
                                'pdf_creation_date) VALUES (?,?,?,?,?,?,?)', (h, path, '', 'media', n, has_text, created))
                    row = con.execute('SELECT id, pages, has_text_layer FROM documents WHERE sha256=?', (h,)).fetchone()
                doc_id, n, has_text = row
                done = {p for (p,) in con.execute('SELECT page FROM pages WHERE doc_id=?', (doc_id,))}
                if ext == '.pdf' and has_text:
                    for p in range(1, n + 1):
                        if p not in done:
                            t = subprocess.run(['pdftotext', '-q', '-layout', '-f', str(p), '-l', str(p), path, '-'],
                                               capture_output=True, text=True).stdout
                            con.execute('INSERT INTO pages VALUES (?,?,?,?)', (doc_id, p, 'text', t))
                elif ext == '.pdf':
                    jobs += [(doc_id, path, p) for p in range(1, n + 1) if p not in done]
                elif 1 not in done:
                    jobs.append((doc_id, path, None))
                con.commit()
    if os.environ.get('OCR_REVERSE') == '1':   # a second process can work from the other end of the list
        jobs.reverse()
    print(f'{len(jobs)} images/pages queued for OCR', flush=True)
    if PROGRESS:
        with open(PROGRESS, 'w') as f:
            f.write(f'0 {len(jobs)}\n')
    with Pool(WORKERS) as pool:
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
                    import time
                    time.sleep(10)
            if i % 25 == 0 or i == len(jobs):
                print(f'OCR {i}/{len(jobs)}', flush=True)
                if PROGRESS:
                    with open(PROGRESS, 'w') as f:
                        f.write(f'{i} {len(jobs)}\n')


if __name__ == '__main__':
    main()
