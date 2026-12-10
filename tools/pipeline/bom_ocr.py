#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Turn the parts lists in scanned manuals into structured rows (ref, part, value, part number) for the BOM table.

It picks the OCR'd pages whose text has a parts-list heading (PARTS LIST, REFERENCE DESIGNATOR, BILL OF MATERIALS,
COMPONENT LIST), at least three C/R/Q references, and a device that has no structured parts list yet. Each page is
rendered (pdftoppm, 200 dpi) or opened, read again with EasyOCR word boxes (cached in ocr_boxes), the words grouped
into rows by height, and the rows that start with a reference designator (C12, R4, Q2, IC1, CR3, T1, J2 ...) kept.
The board comes from an SA14-nnn / 14-nnn / n-nnn number on the page. ROOT_2026 is the pipeline's working tree
WBSps.ca/2026 (untracked; not the site root); a page whose file is not filed there is read from WBSps.ca/WBSps.env.

Reads:   DB tables pages, documents, files, bom; the filed PDFs and images under ROOT_2026
Writes:  DB tables ocr_boxes (word boxes per page) and bom_ocr (board, device, source "sha#page", ref, part, value,
         manufacturer, mpn, line); make_bom.py merges bom_ocr into bom
Status:  active (run_all.sh, with the GPU venv; failures do not stop the run)
Rerun:   yes; pages already in bom_ocr are skipped and cached boxes are reused
Needs:   the OCR venv (easyocr, torch, Pillow; public/extractors/ocr_tool/venv-gpu), pdftoppm (poppler-utils); OCR_GPU=1 for the GPU

Usage:
    python3 tools/pipeline/bom_ocr.py --help
    python3 tools/pipeline/bom_ocr.py DB ROOT_2026 --dry-run   # how many parts-list pages it would read, nothing written
    OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/bom_ocr.py tools/pipeline/wbs_timeline.db 2026

Tutorial:
    1. Run after OCR has filled the pages table and make_bom.py has made bom once (it skips devices that have one).
    2. Watch "parts-list pages i/n, r component rows": 0 rows on many pages means the row grouping is off for that layout.
    3. Then run make_bom.py to merge bom_ocr into bom and data/bom.csv; check a device's parts list on its wiki page.

Related: tools/pipeline/make_bom.py, tools/pipeline/ocr_media.py, tools/pipeline/run_all.sh
"""
import argparse, json, os, re, sqlite3, subprocess, tempfile

HEAD = re.compile(r'PARTS?\s+LIST|REFERENCE\s+DESIGNATOR|BILL\s+OF\s+MATERIALS|COMPONENT\s+LIST', re.I)
REF = re.compile(r'^(?:C|R|Q|U|IC|D|CR|L|T|J|P|S|SW|K|F|X|Y|VR|RV|RT|Z|TP|LED|DS|M|B|E)\d{1,3}[A-Z]?(?:[-,]\d{1,3})?$')
VALUE = re.compile(r'^(?:\d+(?:[.,]\d+)?\s?(?:[pnuµm]?F|[kKmM]?\s?(?:Ω|OHMS?)?|[kKmM]|[pnuµ]?H|V|W|%)|\d+(?:[.,]\d+)?/\d+V?|\d+[KkMR]\d*|\d+(?:\.\d+)?(?:UF|PF|NF|K|M))$', re.I)


def rows_from_boxes(boxes):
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


def parse(rows):
    out = []
    for r in rows:
        cells = [t.strip() for _, t in r if t.strip()]
        if len(cells) < 2:
            continue
        ref = cells[0].upper().replace(' ', '').replace('O', '0') if re.match(r'^[A-Z]{1,3}\s?[\dO]', cells[0].upper()) else cells[0]
        if not REF.match(ref):
            continue
        rest = cells[1:]
        value = next((c for c in rest if VALUE.match(c.replace(' ', ''))), '')
        mpn = rest[-1] if len(rest) > 1 and re.search(r'\d', rest[-1]) and len(rest[-1]) >= 5 and rest[-1] != value else ''
        part = ' '.join(c for c in rest if c not in (value, mpn)).strip()
        if not re.search(r'[A-Za-z]{3}', part + value):
            continue
        out.append((ref, part, value, '', mpn, ' | '.join(cells)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('root', help='the pipeline working tree, WBSps.ca/2026')
    ap.add_argument('--dry-run', action='store_true', help='count the parts-list pages it would read, write nothing')
    a = ap.parse_args()
    DB, ROOT = a.db, os.path.abspath(a.root)
    ARCHIVE = os.path.join(os.path.dirname(ROOT), 'WBSps.env')
    if a.dry_run:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=120)
    else:
        con = sqlite3.connect(DB, timeout=120)
        con.executescript('''CREATE TABLE IF NOT EXISTS ocr_boxes (sha256 TEXT, page INTEGER, data TEXT, PRIMARY KEY (sha256, page));
            CREATE TABLE IF NOT EXISTS bom_ocr (board TEXT, device TEXT, source TEXT, ref TEXT, part TEXT, value TEXT,
                                                manufacturer TEXT, mpn TEXT, line TEXT);''')
    tables = {n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    have_bom = {d for (d,) in con.execute("SELECT DISTINCT device FROM bom WHERE device != ''")} if 'bom' in tables else set()
    done_pages = {(s, p) for s, p in con.execute("SELECT substr(source, 1, instr(source, '#') - 1), CAST(substr(source, instr(source, '#') + 1) AS INTEGER) FROM bom_ocr")} \
        if 'bom_ocr' in tables else set()
    dest_of = {}
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        dest_of.setdefault(h, []).append(d)
    targets = []
    for h, path, page, text in con.execute("""SELECT d.sha256, d.path, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id
                                               WHERE p.method = 'ocr'"""):
        if not text or not HEAD.search(text) or len(re.findall(r'\b[CRQ]\d{1,3}\b', text)) < 3:
            continue
        dests = dest_of.get(h, [])
        owners = {d.split('/')[2] for d in dests if len(d.split('/')) > 3 and d.split('/')[0] in ('Modules', 'Products', 'Consoles')}
        if owners and owners <= have_bom:
            continue   # these devices already have a structured parts list
        src = os.path.join(ROOT, dests[0]) if dests else (path if os.path.isabs(path) else os.path.join(ARCHIVE, path))
        if not os.path.exists(src) or (h, page) in done_pages:
            continue
        targets.append((h, page, src, sorted(owners)[0] if owners else '', text))
    print(f'{len(targets)} parts-list pages to read', flush=True)
    if a.dry_run:
        return
    import easyocr
    reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    rows_total = 0
    for i, (h, page, src, device, text) in enumerate(targets, 1):
        row = con.execute('SELECT data FROM ocr_boxes WHERE sha256=? AND page=?', (h, page)).fetchone()
        if row:
            boxes = json.loads(row[0])
        else:
            with tempfile.TemporaryDirectory() as tmp:
                img = os.path.join(tmp, 'p.png')
                if src.lower().endswith('.pdf'):
                    subprocess.run(['pdftoppm', '-r', '200', '-gray', '-png', '-f', str(page), '-l', str(page), '-singlefile', src, img[:-4]])
                else:
                    im = Image.open(src).convert('L')
                    im.thumbnail((3000, 3000))
                    im.save(img)
                if not os.path.exists(img):
                    continue
                try:
                    res = reader.readtext(img)
                except RuntimeError:   # GPU memory: one retry at lower resolution
                    import torch
                    torch.cuda.empty_cache()
                    im = Image.open(img)
                    im.thumbnail((1800, 1800))
                    im.save(img)
                    res = reader.readtext(img)
                boxes = [([list(map(float, p)) for p in b], t, float(c)) for b, t, c in res]
            con.execute('INSERT OR REPLACE INTO ocr_boxes VALUES (?,?,?)', (h, page, json.dumps(boxes)))
        board = ''
        m = re.search(r'\b(SA\s?14-\d{3}[A-Z]?|14-\d{3}[A-Z]?|[2-9]-\d{3})\b', text)
        if m:
            board = re.sub(r'\s', '', m.group(1))
        parsed = parse(rows_from_boxes(boxes))
        con.executemany('INSERT INTO bom_ocr VALUES (?,?,?,?,?,?,?,?,?)',
                        [(board or device or os.path.basename(src), device, f'{h}#{page}') + r for r in parsed])
        con.commit()
        rows_total += len(parsed)
        if i % 25 == 0 or i == len(targets):
            print(f'parts-list pages {i}/{len(targets)}, {rows_total} component rows', flush=True)


if __name__ == '__main__':
    main()
