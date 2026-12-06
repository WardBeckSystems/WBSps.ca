"""Store every JSON about a file as a blob, in the order things happened to that file.

Table `blobs` (one row per event, JSON as a UTF-8 BLOB) and view `file_history`:
  seq 10 archive.catalog   record from dataset_catalog.json (the original archive scan)
  seq 20 archive.meta      <file>.meta.json sidecar
  seq 30 archive.exif      <file>.exif.json sidecar (image size, camera EXIF)
  seq 40 archive.ocr       <file>.ocr.json sidecar (earlier OCR)
  seq 50 inventory         matching row(s) of manual_inventory.json
  seq 60 pipeline.read     PDF/image read for this timeline (pages, text layer, PDF creation date)
  seq 70 pipeline.text     one blob per page: text layer or EasyOCR result
  seq 80 pipeline.dates    dates found in the file
  seq 90 pipeline.sorted   where the file was copied in 2026/, its year and how it was decided
`target` is the file's path inside WBSps.env (or its own path for files outside it).
Read one file's history:  SELECT seq, stage, json(data) FROM file_history WHERE target = '...';

usage: python3 ingest_json.py DB_PATH ARCHIVE_DIR PROJECT_DIR
"""
import json, os, re, sqlite3, sys, time
from collections import defaultdict

DB, ARCHIVE, PROJECT = sys.argv[1:4]
OLD_PREFIX = os.path.join(PROJECT, 'WBSps.ca') + os.sep     # the archive's name when the sidecars were written
SIDECARS = (('.meta.json', 20, 'archive.meta'), ('.exif.json', 30, 'archive.exif'), ('.ocr.json', 40, 'archive.ocr'))


def rel(path):
    """Archive-relative path for any absolute/old-style path."""
    for prefix in (OLD_PREFIX, os.path.join(ARCHIVE, '')):
        if path.startswith(prefix):
            return path[len(prefix):]
    return path


def stamp(path):
    return time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(os.path.getmtime(path)))


def main():
    con = sqlite3.connect(DB)
    con.executescript('''
    DROP VIEW IF EXISTS file_history; DROP TABLE IF EXISTS blobs;
    CREATE TABLE blobs (id INTEGER PRIMARY KEY, target TEXT, sha256 TEXT, seq INTEGER, stage TEXT,
                        source TEXT, recorded_at TEXT, data BLOB);
    CREATE INDEX blobs_target ON blobs(target, seq);
    CREATE INDEX blobs_sha ON blobs(sha256);
    CREATE VIEW file_history AS SELECT target, sha256, seq, stage, source, recorded_at, data
                                FROM blobs ORDER BY target, seq, id;
    ''')
    sha_of = dict(con.execute('SELECT source, sha256 FROM files')) if con.execute(
        "SELECT name FROM sqlite_master WHERE name='files'").fetchone() else {}
    now = time.strftime('%Y-%m-%dT%H:%M:%S')

    def put(target, seq, stage, source, recorded, obj):
        con.execute('INSERT INTO blobs (target, sha256, seq, stage, source, recorded_at, data) VALUES (?,?,?,?,?,?,?)',
                    (target, sha_of.get(target), seq, stage, source, recorded,
                     json.dumps(obj, ensure_ascii=False).encode('utf-8')))

    # 10: original archive catalogue
    cat_path = os.path.join(PROJECT, 'dataset_catalog.json')
    if os.path.exists(cat_path):
        cat = json.load(open(cat_path, encoding='utf-8'))
        for r in cat.get('records', []):
            put(rel(r.get('relative_path', '')), 10, 'archive.catalog', 'dataset_catalog.json', stamp(cat_path), r)
        summary = {k: v for k, v in cat.items() if k != 'records'}
        put('_archive', 10, 'archive.catalog', 'dataset_catalog.json', stamp(cat_path), summary)

    # 20-40: sidecars next to the files
    n = 0
    for root, _, files in os.walk(ARCHIVE):
        for fn in files:
            for suffix, seq, stage in SIDECARS:
                if fn.endswith(suffix):
                    p = os.path.join(root, fn)
                    try:
                        obj = json.load(open(p, encoding='utf-8'))
                    except (ValueError, UnicodeDecodeError) as e:
                        obj = {'unreadable': str(e)}
                    put(rel(p[:-len(suffix)]), seq, stage, rel(p), stamp(p), obj)
                    n += 1
    print(n, 'sidecars stored')

    # 50: physical manual inventory rows, attached to every copied file that names the same job or module
    inv_path = os.path.join(PROJECT, 'manual_inventory.json')
    if os.path.exists(inv_path):
        inv = json.load(open(inv_path, encoding='utf-8'))
        put('_manual_inventory', 50, 'inventory', 'manual_inventory.json', stamp(inv_path), inv)
        keyed = defaultdict(list)
        for r in inv:
            for k in re.findall(r'\b(?:R?M\d{3,4}[A-Z]{0,3}|[6-9]\d{4,5})\b', r.get('item', '') + ' ' + r.get('project', '')):
                keyed[k.upper()].append(r)
        if sha_of:
            for src, item in con.execute('SELECT source, item FROM files').fetchall():
                for k in (item or '').replace(' ', '').split(','):
                    if k in keyed:
                        put(src, 50, 'inventory', 'manual_inventory.json', stamp(inv_path), keyed[k])

    # 60-90: what this pipeline did
    has = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    target_of_sha = {}
    for src, h in sha_of.items():
        target_of_sha.setdefault(h, src)
    if 'documents' in has:
        for doc_id, h, path, pages, text_layer, created in con.execute(
                'SELECT id, sha256, path, pages, has_text_layer, pdf_creation_date FROM documents').fetchall():
            t = target_of_sha.get(h, rel(path))
            put(t, 60, 'pipeline.read', 'extract_text.py / ocr_media.py', now,
                {'sha256': h, 'pages': pages, 'has_text_layer': bool(text_layer), 'pdf_creation_date': created})
            for page, method, text in con.execute('SELECT page, method, text FROM pages WHERE doc_id=? ORDER BY page', (doc_id,)):
                put(t, 70, 'pipeline.text', 'pdftotext' if method == 'text' else 'EasyOCR', now,
                    {'page': page, 'method': method, 'text': text})
            ds = [dict(zip(('page', 'kind', 'score', 'year', 'month', 'raw', 'context'), r)) for r in con.execute(
                'SELECT page, kind, score, year, month, raw, context FROM dates WHERE doc_id=? ORDER BY page', (doc_id,))] \
                if 'dates' in has else []
            if ds:
                put(t, 80, 'pipeline.dates', 'find_dates.py', now, ds)
    if 'files' in has:
        for dest, src, h, kind, item, year, ysrc in con.execute(
                'SELECT dest, source, sha256, kind, item, year, year_source FROM files').fetchall():
            put(src, 90, 'pipeline.sorted', 'build.py', now,
                {'dest': dest, 'kind': kind, 'item': item, 'year': year, 'year_source': ysrc, 'sha256': h})
    con.commit()
    for stage, c in con.execute('SELECT stage, COUNT(*) FROM blobs GROUP BY seq, stage ORDER BY seq'):
        print(f'  {stage:16} {c}')


if __name__ == '__main__':
    main()
