#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Build the training set for the extractor suite's SVG tracer: every Ward-Beck drawing, labelled, so schematics trace clean.

One record per drawing image: a drawing number in its name, or filed in a module's drawing folders
(Modules/<CAT>/<Mxxx>/SCHEMATICS, MECHANICAL, PINOUTS: tools/module_layout.py) without one, its type then read from
the folder and its name (kind_dtype()); a photograph misfiled there (dark, or named promo/photo) is left out:
  path, drive        where it is (2026 path) and its Google Drive copy [id, resource key, public]
  number, dtype      the drawing number and its type: 01 functional · 02 schematic · 03 mechanical · 04 layout ·
                     06 component layout · 09 wiring (the tracer picks its settings by type)
  model, title, drawn
  rotate             degrees counter-clockwise that make it upright (make_rotation.py): trace it turned
  text               word boxes [x0, y0, x1, y1, text] as fractions of the upright sheet: masked out before tracing,
                     so lettering does not become line work
  title_block        the box around the title block (the words WARD-BECK, DRN, SCALE, ISSUE …) [x0, y0, x1, y1]
  target             for board drawings: the KiCad board converted from Ward-Beck's own PCB files, with its SVG
                     renders — the clean drawing the tracer should come close to
PDFs (manuals, schematics), one record per page, the same fields and also:
  page, pages        which page of how many (number and dtype from that page's title block, else from the one drawing
                     number read on it); text from the PDF's own text layer, the hover-link pass or EasyOCR (--detect),
                     as fractions of the page as pdftoppm draws it

Reads:   DB tables files, documents, pages, title_blocks, rotation, drive_links, hot_boxes, training_boxes,
         training_pages; ROOT_2026 (WBSps.ca/2026; Modules/<CAT>/<M> are links to the module clones) and
         ROOT_2026/Engineering/PCB/boards.json
Writes:  ROOT_2026/extractors/training/drawings.json, pages.json, annotations.json, summary.json (replaced);
         with --detect also DB tables training_boxes and training_pages (word boxes added, kept between runs)
Status:  active (run_all.sh, --detect with the GPU OCR venv, after reread_turned.py and title_blocks.py parse)
Rerun:   safe; the JSON files are rewritten; --detect only reads drawings and pages that have no word boxes yet
Needs:   Pillow + numpy (photo check); with --detect easyocr (public/extractors/ocr_tool/venv-gpu, OCR_GPU=1) and
         poppler-utils (pdfinfo, pdftotext, pdftoppm)

Usage:
    python3 tools/pipeline/make_training.py --help
    python3 tools/pipeline/make_training.py --dry-run          # count drawings and PDFs, nothing written
    python3 -I tools/pipeline/make_training.py [DB_PATH]       # write the set from what the extractors found
    OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/make_training.py DB_PATH --detect [--only PATH-SUBSTRING]
                                                               # first read word boxes for drawings / PDF pages with none

Tutorial:
    1. Run after the rotation audit and title-block parse (run_all.sh does both first).
    2. New drawings: run with --detect on the GPU venv (--only limits the PDF pass to paths containing a substring).
    3. Read the summary JSON it prints: drawings, by type, with text boxes / title block / KiCad target, PDF pages.
    4. trace_drawings.py and make_curve_notes.py read the set next.

Related: tools/pipeline/trace_drawings.py, tools/pipeline/make_curve_notes.py, tools/pipeline/make_rotation.py,
         tools/module_layout.py
"""
import argparse, html, json, os, re, sqlite3, subprocess, tempfile
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
# The archive working tree. This was os.path.dirname(HERE) while the script lived in 2026/timelines; after the move to
# tools/pipeline that named tools/, so no drawing was found. main() may set another with --root.
ROOT = os.path.join(TOP, '2026')
OUT = os.path.join(ROOT, 'extractors', 'training')
DRAW = re.compile(r'(?<![\dA-Z])([A-D] ?)?((?:\d{1,2}-)?\d{2,6})[-_ .](0[1-9])[-_ .](\d{3})(?!\d)')
TYPES = {'01': 'functional', '02': 'schematic', '03': 'mechanical', '04': 'layout', '05': 'assembly', '06': 'component layout',
         '07': 'artwork', '08': 'parts list', '09': 'wiring'}
TB_WORDS = re.compile(r'WARD|BECK|SYSTEMS|\bWBS\b|DRN|DRAWN|CKD|CHECKED|SCALE|ISSUE|TITLE|APP\b|ENG\b|REVISION|DATE', re.I)
PAGE_DRAW = re.compile(r'(?<![\dA-Z-])' + DRAW.pattern[len(r'(?<![\dA-Z])'):])   # on a page: not inside a longer part number
IMG = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp')
KIND_DIR = re.compile(r'^Modules/[^/]+/[^/]+/(SCHEMATICS|MECHANICAL|PINOUTS)/[^/]+$')   # a module's drawing folders
LOOSE_NO = re.compile(r'(?<![\dA-LN-Z])[A-DM]? ?(\d{2,6})[-_ .](0[1-9])[-_ .](\d{3})(?!\d)')   # also "M128-06-003"
PHOTO_NAME = re.compile(r'\b(photo\w*|promo|pic|picture|wbsps - module|IMG_?\d+|DSCN?_?\d+)\b', re.I)


def kind_dtype(dest):
    """A drawing filed in a module's drawing folder with no drawing number of the usual form in its name: its number
    and type from a looser number ("M128-06-003"), else from the folder and the name's words. None: not a drawing."""
    k = KIND_DIR.match(dest)
    if not k or not dest.lower().endswith(IMG):
        return None
    name = os.path.basename(dest)
    m = LOOSE_NO.search(name)
    if m and m.group(2) in TYPES:
        return f'{m.group(1)}-{m.group(2)}-{m.group(3)}', m.group(2)
    if k.group(1) == 'MECHANICAL':
        return '', '03'
    if k.group(1) == 'PINOUTS':
        return '', '04'   # connector layouts (module_layout.py: 04 layouts that are pinouts)
    if re.search(r'function|block diagram', name, re.I):
        return '', '01'
    if re.search(r'layout|\bpcb\b|component', name, re.I):
        return '', '06'
    if re.search(r'wiring', name, re.I):
        return '', '09'
    return '', '02'


def photo(path):
    """A photograph, not a sheet of paper: named so, or mostly dark and in colour (a sheet, scanned or photographed, is
    mostly light; a grey scan can be dark where the scanner's lid was open)."""
    if PHOTO_NAME.search(os.path.basename(path)):
        return True
    try:
        from PIL import Image
        import numpy as np
        Image.MAX_IMAGE_PIXELS = None
        with Image.open(path) as im:
            im.draft('RGB', (160, 160))
            hsv = np.asarray(im.convert('RGB').convert('HSV').resize((96, 96)), float)
            return (hsv[..., 2] < 60).mean() > .3 and hsv[..., 1].mean() > 12
    except Exception:
        return True


def turn(box, deg):
    """Fractions on the scan → fractions on the sheet turned `deg` counter-clockwise (as the viewer does)."""
    x0, y0, x1, y1 = box
    t = {90: lambda x, y: (y, 1 - x), 180: lambda x, y: (1 - x, 1 - y), 270: lambda x, y: (1 - y, x)}.get(deg, lambda x, y: (x, y))
    a, b = t(x0, y0), t(x1, y1)
    return [round(min(a[0], b[0]), 4), round(min(a[1], b[1]), 4), round(max(a[0], b[0]), 4), round(max(a[1], b[1]), 4)]


_reader = None


def reader():
    global _reader
    if _reader is None:
        import easyocr
        _reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    return _reader


def boxes_of(res, W, H):
    return [[round(min(p[0] for p in b) / W, 4), round(min(p[1] for p in b) / H, 4),
             round(max(p[0] for p in b) / W, 4), round(max(p[1] for p in b) / H, 4), t] for b, t, c in res if c > .2]


def detect(con, todo):
    """Word boxes for drawings that have none yet: EasyOCR on the GPU at 1600 px, kept in table training_boxes."""
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    for i, (h, dest) in enumerate(todo, 1):
        try:
            im = ImageOps.exif_transpose(Image.open(os.path.join(ROOT, dest))).convert('L')
            im.thumbnail((1600, 1600))
            import numpy as np
            res = reader().readtext(np.array(im))
            W, H = im.size
            boxes = boxes_of(res, W, H)
        except Exception as e:
            boxes = []
            print('skip', dest, e, flush=True)
        con.execute('INSERT OR REPLACE INTO training_boxes VALUES (?,?)', (h, json.dumps(boxes)))
        if i % 50 == 0 or i == len(todo):
            con.commit()
            print(f'word boxes {i}/{len(todo)}', flush=True)
    con.commit()


def pdf_pages(src):
    m = re.search(r'Pages:\s+(\d+)', subprocess.run(['pdfinfo', src], capture_output=True, text=True, errors='replace').stdout)
    return int(m.group(1)) if m else 0


def text_layer(src):
    """The PDF's own words (pdftotext -bbox): {page: [[x0, y0, x1, y1, text] as fractions of the page]}."""
    r = subprocess.run(['pdftotext', '-bbox', src, '-'], capture_output=True, text=True, errors='replace', timeout=600)
    out = {}
    for i, (w, h, body) in enumerate(re.findall(r'<page width="([\d.]+)" height="([\d.]+)">(.*?)</page>', r.stdout, re.S), 1):
        W, H = float(w), float(h)
        out[i] = [[round(float(a) / W, 4), round(float(b) / H, 4), round(float(c) / W, 4), round(float(d) / H, 4), html.unescape(t)]
                  for a, b, c, d, t in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>', body)]
    return out


def detect_pages(con, todo):
    """Word boxes for PDF pages that have none yet: the PDF's text layer where it has one, else EasyOCR on the page drawn
    at 1600 px (pdftoppm). Kept in table training_pages; a page with no words is kept as [] so it is not read again."""
    import numpy as np
    from PIL import Image
    for i, (h, dest, pages) in enumerate(todo, 1):
        src = os.path.join(ROOT, dest)
        try:
            layer = text_layer(src)
        except Exception as e:
            layer = {}
            print('skip text layer', dest, e, flush=True)
        for p in pages:
            boxes = layer.get(p) or []
            if not boxes:
                with tempfile.TemporaryDirectory() as tmp:
                    img = os.path.join(tmp, 'p')
                    try:
                        subprocess.run(['pdftoppm', '-scale-to', '1600', '-gray', '-png', '-f', str(p), '-l', str(p), '-singlefile', src, img],
                                       capture_output=True, timeout=300)
                        im = Image.open(img + '.png')
                        boxes = boxes_of(reader().readtext(np.array(im)), *im.size)
                    except Exception as e:
                        print('skip', dest, p, e, flush=True)
            con.execute('INSERT OR REPLACE INTO training_pages VALUES (?,?,?)', (h, p, json.dumps(boxes)))
        con.commit()
        print(f'PDF word boxes {i}/{len(todo)}', flush=True)


def title_box(text):
    """Around the title-block words, a little wider: the block's frame."""
    tbw = [b for b in text if TB_WORDS.search(b[4])]
    if len(tbw) < 2:
        return None
    return [round(max(0, min(b[0] for b in tbw) - .02), 4), round(max(0, min(b[1] for b in tbw) - .02), 4),
            round(min(1, max(b[2] for b in tbw) + .02), 4), round(min(1, max(b[3] for b in tbw) + .02), 4)]


def main():
    global ROOT, OUT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--detect', action='store_true', help='first read word boxes (EasyOCR) for drawings and PDF pages with none')
    ap.add_argument('--only', metavar='PATH-SUBSTRING', help='with --detect: only the PDFs whose path contains this')
    ap.add_argument('--root', default=ROOT, help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count drawings and PDFs, write nothing')
    args = ap.parse_args()
    if args.dry_run and args.detect:
        ap.error('--dry-run and --detect do not go together')
    ROOT = os.path.abspath(args.root)
    OUT = os.path.join(ROOT, 'extractors', 'training')
    DB = args.db
    if args.dry_run:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    else:
        con = sqlite3.connect(DB, timeout=120)
        con.execute('CREATE TABLE IF NOT EXISTS training_boxes (sha256 TEXT PRIMARY KEY, data TEXT)')
        con.execute('CREATE TABLE IF NOT EXISTS training_pages (sha256 TEXT, page INTEGER, data TEXT, PRIMARY KEY (sha256, page))')
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    drawings, seen, loose, photos = [], set(), [], []
    for dest, h, item in con.execute('SELECT dest, sha256, item FROM files ORDER BY dest'):
        m = DRAW.search(os.path.basename(dest))
        if dest.lower().endswith(IMG) and m and h not in seen:
            seen.add(h)
            drawings.append((dest, h, item or '', m.groups()))
        elif not m:
            loose.append((dest, h, item))
    for dest, h, item in loose:   # filed as drawings in a module folder, no drawing number in the name
        nd = kind_dtype(dest)
        if nd and h not in seen and os.path.exists(os.path.join(ROOT, dest)):
            seen.add(h)
            if photo(os.path.join(ROOT, dest)):
                photos.append(dest)
                continue
            number, dtype = nd
            drawings.append((dest, h, item or '', (None, number, dtype, None)))
    if photos and not args.dry_run:
        print(f'{len(photos)} photographs in drawing folders, not traced: ' + '; '.join(photos), flush=True)
    pdfs, npages = [], dict(con.execute("SELECT sha256, pages FROM documents WHERE pages > 0"))
    for dest, h, item in con.execute("SELECT dest, sha256, item FROM files WHERE lower(dest) LIKE '%.pdf' ORDER BY dest"):
        if h not in seen and os.path.exists(os.path.join(ROOT, dest)):
            seen.add(h)
            pdfs.append((dest, h, item or '', npages.get(h) or pdf_pages(os.path.join(ROOT, dest))))
    if args.dry_run:
        print(f'dry run: {len(drawings)} drawings ({len(photos)} photographs in drawing folders left out), {len(pdfs)} PDFs '
              f'({sum(p[3] for p in pdfs)} pages) -> {OUT}; nothing written')
        return
    # word boxes: the hover-link pass (hot_boxes, pixels) and this script's own pass (training_boxes, fractions)
    hot, hotp = {}, {}
    if 'hot_boxes' in have:
        for h, p, w, hh, data in con.execute('SELECT sha256, page, w, h, data FROM hot_boxes'):
            hotp[h, p] = [[x0 / w, y0 / hh, x1 / w, y1 / hh, t] for (x0, y0, x1, y1), t in json.loads(data)]
            if p == 1:
                hot[h] = hotp[h, p]
    own = {h: json.loads(d) for h, d in con.execute('SELECT sha256, data FROM training_boxes')}
    ownp = {(h, p): json.loads(d) for h, p, d in con.execute('SELECT sha256, page, data FROM training_pages')}
    if args.detect:
        todo = [(h, d) for d, h, _, _ in drawings if h not in hot and h not in own and os.path.exists(os.path.join(ROOT, d))]
        print(f'{len(todo)} drawings to read for word boxes', flush=True)
        detect(con, todo)
        own = {h: json.loads(d) for h, d in con.execute('SELECT sha256, data FROM training_boxes')}
        todo = [(h, d, [p for p in range(1, n + 1) if (h, p) not in hotp and (h, p) not in ownp]) for d, h, _, n in pdfs]
        todo = [t for t in todo if t[2] and (not args.only or args.only in t[1])]
        print(f'{len(todo)} PDFs to read for word boxes ({sum(len(t[2]) for t in todo)} pages)', flush=True)
        detect_pages(con, todo)
        ownp = {(h, p): json.loads(d) for h, p, d in con.execute('SELECT sha256, page, data FROM training_pages')}
    tb, tbp = {}, {}
    if 'title_blocks' in have:
        for src, page, number, dtype, title, drawn, year in con.execute('SELECT source, page, number, dtype, title, drawn, year FROM title_blocks'):
            tbp[src, page] = (number, dtype, title, drawn, year)
            if page == 1:
                tb[src] = tbp[src, page]
    ptext = {(h, p): t for h, p, t in con.execute('SELECT d.sha256, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id')}
    rot = dict(con.execute('SELECT dest, rotate FROM rotation')) if 'rotation' in have else {}
    drive = {d: (i, k, p) for d, i, k, p in con.execute('SELECT dest, id, resource_key, public FROM drive_links WHERE dest != ""')} if 'drive_links' in have else {}
    boards = defaultdict(list)   # 14-277 → its converted KiCad board(s) with renders
    bj = os.path.join(ROOT, 'Engineering', 'PCB', 'boards.json')
    if os.path.exists(bj):
        for b in json.load(open(bj, encoding='utf-8')):
            n = re.match(r'(14-\d{3})', b.get('board', ''))
            if n and b.get('kicad_pcb'):
                boards[n.group(1)].append({'board': b['board'], 'kicad_pcb': 'Engineering/PCB/' + b['kicad_pcb'],
                                           'top': 'Engineering/PCB/' + b['top'] if b.get('top') else '',
                                           'bottom': 'Engineering/PCB/' + b['bottom'] if b.get('bottom') else ''})
    recs, annotations = [], []
    for dest, h, item, m in drawings:
        size, first, dtype, sheet = m
        number, tdtype, title, drawn, year = tb.get(dest, (None, None, None, None, None))
        number = number or (f'{first}-{dtype}-{sheet}' if sheet else first)   # kind_dtype(): first is the number or ''
        dtype = tdtype or dtype
        deg = rot.get(dest, 0)
        raw = hot.get(h) or own.get(h) or []
        text = [turn(b[:4], deg) + [b[4]] for b in raw]
        title_block = title_box(text)
        board = re.match(r'(14-\d{3})', number.replace(' ', ''))
        target = boards.get(board.group(1)) if board and dtype in ('04', '06') else None
        d = drive.get(dest)
        rec = {'path': dest, 'drive': [d[0], d[1], d[2]] if d else None, 'number': number, 'dtype': dtype,
               'type': TYPES.get(dtype, ''), 'model': (item.split(',')[0].strip() if item else ''), 'title': title or '',
               'drawn': drawn or '', 'year': year, 'rotate': deg, 'text': text, 'title_block': title_block, 'target': target}
        recs.append(rec)
        for i, b in enumerate(text[:200]):   # the suite's training-library format: percentages of the upright sheet
            annotations.append({'id': f'{h[:12]}-{i}', 'fileName': os.path.basename(dest), 'relativePath': '2026/' + dest,
                                'label': b[4], 'category': 'TEXT_LABEL', 'xPercent': round(b[0] * 100, 2), 'yPercent': round(b[1] * 100, 2),
                                'wPercent': round((b[2] - b[0]) * 100, 2), 'hPercent': round((b[3] - b[1]) * 100, 2), 'createdAt': 'archive'})
        if title_block:
            annotations.append({'id': f'{h[:12]}-tb', 'fileName': os.path.basename(dest), 'relativePath': '2026/' + dest,
                                'label': 'TITLE BLOCK', 'category': 'CUSTOM', 'xPercent': title_block[0] * 100, 'yPercent': title_block[1] * 100,
                                'wPercent': (title_block[2] - title_block[0]) * 100, 'hPercent': (title_block[3] - title_block[1]) * 100, 'createdAt': 'archive'})
    pages = []
    for dest, h, item, n in pdfs:
        d = drive.get(dest)
        for p in range(1, n + 1):
            number, dtype, title, drawn, year = tbp.get((dest, p), (None, None, None, None, None))
            text = hotp.get((h, p)) or ownp.get((h, p)) or []
            if not number:   # the one drawing number read on the page (a list of several is a contents page, not a sheet)
                found = {m.group(0) for m in PAGE_DRAW.finditer(ptext.get((h, p)) or ' '.join(b[4] for b in text))}
                m = PAGE_DRAW.search(found.pop()) if len(found) == 1 else None
                number, dtype = (m.group(0), m.group(3)) if m else ('', '')
            pages.append({'path': dest, 'page': p, 'pages': n, 'drive': [d[0], d[1], d[2]] if d else None, 'number': number or '',
                          'dtype': dtype or '', 'type': TYPES.get(dtype or '', ''), 'model': (item.split(',')[0].strip() if item else ''),
                          'title': title or '', 'drawn': drawn or '', 'year': year, 'rotate': 0, 'text': text,
                          'title_block': title_box(text), 'target': None})
    os.makedirs(OUT, exist_ok=True)
    for name, data in (('drawings.json', recs), ('pages.json', pages), ('annotations.json', annotations)):
        with open(os.path.join(OUT, name), 'w', encoding='utf-8') as f:
            json.dump(data, f, separators=(',', ':'))
    summary = {'drawings': len(recs), 'by_type': Counter(r['type'] or 'unknown' for r in recs),
               'with_text_boxes': sum(1 for r in recs if r['text']), 'with_title_block': sum(1 for r in recs if r['title_block']),
               'turned': sum(1 for r in recs if r['rotate']), 'with_kicad_target': sum(1 for r in recs if r['target']),
               'on_drive': sum(1 for r in recs if r['drive']), 'annotations': len(annotations),
               'pdfs': len(pdfs), 'pdf_pages': len(pages), 'pdf_pages_with_text_boxes': sum(1 for r in pages if r['text']),
               'pdf_pages_by_type': Counter(r['type'] or 'unknown' for r in pages)}
    with open(os.path.join(OUT, 'summary.json'), 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary))


if __name__ == '__main__':
    main()
