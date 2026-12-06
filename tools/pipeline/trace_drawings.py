"""Trace every Ward-Beck drawing into vectors, upright, using the training set (make_training.py).

For each drawing in extractors/training/drawings.json, one file, _traces/<sha16>.svg, holds everything about its vectors:
  the ink traced as filled outlines (trace_svg.cjs, the suite's line-art preset), sorted into class "line" (line work),
  "text" (lettering, inside the OCR word boxes) and "tb" (title block): what the viewer lays over the drawing;
  <g class="cl">  for mechanical (-03-) and electrical (-01- functional, -02- schematic, -09- wiring) drawings, the ink's
                  centre lines (one-pixel skeleton, walked and simplified) as paths "cl-line", "cl-text", "cl-tb";
  data-*          on <svg>: number, title, dtype, size letter (A–D) and turn: the sheet's facts.
Beside each drawing, "<name> (traced).dxf": the same trace as CAD data (DXF R12, millimetres, small: LINEs and
polylines to 0.01 mm), so it sits in the drawing's folder. Every CAD file is made from this SVG by TypeScript (extractors/src/traceCad.ts): in the browser (viewer "Save", the
suite) or on the command line (node tools/pipeline/trace_cad.cjs): DXF for mechanical drawings, a KiCad schematic for
electrical ones, DWG through the ODA File Converter when it is installed.
Functional diagrams (-01-) are block diagrams: simplified drawings whose boxes and names carry the meaning, so they get
special care. Their closed boxes are found (paper fully ringed by ink, near-rectangular) and kept whole: a "block" rect
in the SVG, a KiCad rectangle with the words read inside it, instead of four loose edges.
Words: where the sheet was read the right way up (not turned), the OCR words go in as real text, <text class="ocr">
(the converters make KiCad text and DXF TEXT of them).
PDFs, page by page (extractors/training/pages.json, make_training.py): every page drawn by pdftoppm with its long side
at 2 × LONG px (as a picture is read at twice the traced size, then reduced) and traced the same way, never turned:
  _traces/<sha16>-p<N>.svg   page N; the same SVG, and on <svg> also data-page (N) and data-pages (how many)
  "<name> p<N> (traced).dxf" beside the PDF
Out also: table traces (pictures), trace_pages (PDF pages, by sha256 and page), and _catalog/traces/xx.json in the 256
          slices drive_lookup.js uses, read by _catalog/trace_overlay.js (copied there from here, with pdf.js for the viewer):
            "<2026 path>":        [sha16, "svg dxf kicad_sch …"]          a picture
            "<2026 path>#p<N>":   ["<sha16>-p<N>", "svg …"]                page N of a PDF
            "<2026 path>#pages":  [pages, [N, …]]                          a PDF: how many pages, which are traced
Only drawings whose picture or turn changed, and PDFs that changed, are traced again.

usage: <ocr venv python> trace_drawings.py DB_PATH [--limit N] [--only PATH-SUBSTRING] [--no-pdf]
"""
import json, math, os, shutil, sqlite3, subprocess, sys, tempfile, uuid
from multiprocessing import Pool

DB = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, '_traces')
TRAIN = os.path.join(ROOT, 'extractors', 'training', 'drawings.json')
PAGES = os.path.join(ROOT, 'extractors', 'training', 'pages.json')
PDFJS = os.path.join(ROOT, 'extractors', 'node_modules', 'pdfjs-dist', 'build')   # the viewer draws PDF pages with it
LONG = 2000            # pixels on the long side of the traced sheet
ELECTRICAL = {'01', '02', '09'}
MECHANICAL = {'03'}
VERSION = 5            # bump to trace everything again
arg = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d

_node = None


def node():
    global _node
    if _node is None:
        _node = subprocess.Popen(['node', os.path.join(HERE, 'trace_svg.cjs')], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    return _node


def sheet(path, deg):
    """The drawing upright, at LONG px, as ink (0) on paper (255), the scanner's dark edges cleared. A PDF page is a
    picture pdftoppm drew (page())."""
    import numpy as np
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    im.draft('L', (LONG * 2, LONG * 2))
    im = ImageOps.exif_transpose(im).convert('L')
    if deg:
        im = im.rotate(deg, expand=True, fillcolor=255)
    im.thumbnail((LONG, LONG), Image.LANCZOS)
    a = np.asarray(im, dtype=np.int16)
    ink = a < a.mean() - 40          # ink is well below the paper's average (as the suite's prepareDrawing)
    H, W = ink.shape
    for rng, axis in ((range(H // 4), 1), (range(H - 1, H * 3 // 4, -1), 1), (range(W // 4), 0), (range(W - 1, W * 3 // 4, -1), 0)):
        for i in rng:
            line = ink[i, :] if axis == 1 else ink[:, i]
            if line.mean() <= .5:
                break
            line[:] = False
    return ink


def centre_lines(ink):
    """The ink thinned to one-pixel centre lines, walked into polylines and simplified (pixels, upright sheet)."""
    import numpy as np
    from skimage.morphology import skeletonize, remove_small_objects
    from skimage.measure import approximate_polygon
    sk = skeletonize(remove_small_objects(ink, max_size=5))
    H, W = sk.shape
    pad = np.zeros((H + 2, W + 2), bool)
    pad[1:-1, 1:-1] = sk
    ys, xs = np.nonzero(pad)
    nb = sum(np.roll(np.roll(pad, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1) if dy or dx)[ys, xs]
    deg = {(y, x): int(n) for y, x, n in zip(ys, xs, nb)}
    steps = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    used = set()   # edges walked, as (pixel, pixel) pairs

    def walk(p, q):
        line = [p, q]
        used.add((p, q)); used.add((q, p))
        while deg[q] == 2:
            nxt = None
            for dy, dx in steps:
                r = (q[0] + dy, q[1] + dx)
                if r in deg and (q, r) not in used and r != line[-2]:
                    nxt = r
                    break
            if nxt is None:
                break
            used.add((q, nxt)); used.add((nxt, q))
            line.append(nxt)
            q = nxt
        return line

    lines = []
    starts = [p for p, n in deg.items() if n != 2] + list(deg)   # ends and junctions first, then loops
    for p in starts:
        for dy, dx in steps:
            q = (p[0] + dy, p[1] + dx)
            if q in deg and (p, q) not in used:
                ln = walk(p, q)
                if len(ln) >= 3 or deg[p] != 1:
                    pts = approximate_polygon(np.array([(x - 1, y - 1) for y, x in ln], float), tolerance=1.2)
                    lines.append(pts.tolist())
    return lines


FUNCTIONAL = '01'


def blocks(ink):
    """A block diagram's boxes: paper regions ringed by ink, nearly rectangular, a sensible size. Pixel boxes on the
    centre of the ink around them."""
    import numpy as np
    from scipy import ndimage
    H, W = ink.shape
    lab, n = ndimage.label(~ink)
    out = []
    for i, sl in enumerate(ndimage.find_objects(lab), 1):
        ys, xs = sl
        h, w = ys.stop - ys.start, xs.stop - xs.start
        if ys.start == 0 or xs.start == 0 or ys.stop == H or xs.stop == W:   # the open sheet, not a box
            continue
        if min(w, h) < max(W, H) * .012 or w * h > W * H * .25:
            continue
        area = int((lab[sl] == i).sum())
        if area / (w * h) < .88:   # a box, not a circle, a triangle or the gap between parts
            continue
        out.append([xs.start - 1.5, ys.start - 1.5, xs.stop + .5, ys.stop + .5])
    # a grid's cells (a crosspoint matrix, a table) touch their neighbours on every side; a diagram's blocks stand apart
    gap = max(W, H) * .006
    touch = lambda a, b: (abs(a[2] - b[0]) < gap or abs(b[2] - a[0]) < gap) and min(a[3], b[3]) > max(a[1], b[1]) or \
                         (abs(a[3] - b[1]) < gap or abs(b[3] - a[1]) < gap) and min(a[2], b[2]) > max(a[0], b[0])
    return [a for a in out if sum(touch(a, b) for b in out if b is not a) < 2]


def on_border(pts, b, tol=4):
    """A centre line that only runs along a block's edge (already drawn by the block itself)."""
    x0, y0, x1, y1 = b
    for x, y in pts:
        inside = x0 - tol <= x <= x1 + tol and y0 - tol <= y <= y1 + tol
        near = min(abs(x - x0), abs(x - x1)) <= tol or min(abs(y - y0), abs(y - y1)) <= tol
        if not (inside and near):
            return False
    return True


def words(rec, W, H):
    """OCR words as [x0, y0, x1, y1 (pixels), text]: only where the sheet was read the right way up."""
    if rec['rotate']:
        return []
    import re
    return [[b[0] * W, b[1] * H, b[2] * W, b[3] * H, b[4].strip()] for b in rec['text']
            if len(re.findall(r'[A-Za-z0-9]', b[4])) >= 2]


def svg_extra(path, rec, bx, ws):
    """The blocks and the words, added to the traced SVG as their own classes."""
    from xml.sax.saxutils import escape
    if not bx and not ws:
        return
    add = ''.join(f'<rect class="block" x="{x0:.0f}" y="{y0:.0f}" width="{x1 - x0:.0f}" height="{y1 - y0:.0f}"/>' for x0, y0, x1, y1 in bx)
    add += ''.join(f'<text class="ocr" x="{x0:.0f}" y="{y1:.0f}" font-size="{max(6, (y1 - y0) * .9):.0f}" textLength="{max(1, x1 - x0):.0f}"'
                   f' lengthAdjust="spacingAndGlyphs">{escape(t)}</text>' for x0, y0, x1, y1, t in ws)
    s = open(path, encoding='utf-8').read()
    open(path, 'w', encoding='utf-8').write(s[:s.rindex('</svg>')] + add + '</svg>')


def classify(pts, rec, W, H):
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    bb, pad = (min(xs), min(ys), max(xs), max(ys)), 3
    inside = lambda b: bb[0] >= b[0] * W - pad and bb[1] >= b[1] * H - pad and bb[2] <= b[2] * W + pad and bb[3] <= b[3] * H + pad
    if any(inside(b) for b in rec['text']):
        return 'text'
    if rec['title_block'] and inside(rec['title_block']):
        return 'tb'
    return 'line'


def svg_centre_lines(path, rec, lines):
    """The centre lines and the sheet's facts, added to the traced SVG for the CAD converters (traceCad.ts)."""
    from xml.sax.saxutils import quoteattr
    by = {}
    for pts, cls in lines:
        by.setdefault(cls, []).append('M' + 'L'.join(f'{round(x):d} {round(y):d}' for x, y in pts))   # skeleton pixels: whole numbers
    g = '<g class="cl">' + ''.join(f'<path class="cl-{c}" d="{"".join(d)}"/>' for c, d in by.items()) + '</g>' if by else ''
    facts = ''.join(f' data-{k}={quoteattr(str(v))}' for k, v in (('number', rec['number']), ('title', rec['title']),
                    ('dtype', rec['dtype']), ('size', rec.get('size') or ''), ('rotate', rec['rotate']))
                    + ((('page', rec['page']), ('pages', rec['pages'])) if rec.get('page') else ()))
    s = open(path, encoding='utf-8').read()
    s = s.replace('<svg ', '<svg' + facts + ' ', 1)
    open(path, 'w', encoding='utf-8').write(s[:s.rindex('</svg>')] + g + '</svg>')


def page(rec, tmp):
    """A PDF page as a grey picture, its long side 2 × LONG px (pdftoppm, the rasteriser the OCR passes use)."""
    out = os.path.join(tmp, 'p')
    subprocess.run(['pdftoppm', '-scale-to', str(LONG * 2), '-gray', '-png', '-f', str(rec['page']), '-l', str(rec['page']),
                    '-singlefile', os.path.join(ROOT, rec['path']), out], capture_output=True, timeout=600)
    if not os.path.exists(out + '.png'):
        raise RuntimeError('pdftoppm drew nothing')
    return out + '.png'


def tag_of(sha, rec):
    return sha[:16] + (f'-p{rec["page"]}' if rec.get('page') else '')


def job(args):
    rec, sha = args
    tag = tag_of(sha, rec)
    try:
        if rec.get('page'):
            with tempfile.TemporaryDirectory() as tmp:
                ink = sheet(page(rec, tmp), 0)
        else:
            ink = sheet(os.path.join(ROOT, rec['path']), rec['rotate'])
        H, W = ink.shape
        raw = os.path.join(tempfile.gettempdir(), f'wbs_trace_{tag}.raw')
        (~ink).astype('uint8').__mul__(255).tofile(raw)
        n = node()
        n.stdin.write(json.dumps({'raw': raw, 'w': W, 'h': H, 'out': os.path.join(OUT, tag + '.svg'), 'dtype': rec['dtype'],
                                  'text': [b[:4] for b in rec['text']], 'title_block': rec['title_block']}) + '\n')
        n.stdin.flush()
        res = json.loads(n.stdout.readline())
        if 'error' in res:
            return sha, rec, None, res['error']
        made = ['svg']
        bx = blocks(ink) if rec['dtype'] == FUNCTIONAL else []
        ws = words(rec, W, H)
        svg_extra(os.path.join(OUT, tag + '.svg'), rec, bx, ws)
        res.update(blocks=len(bx), words=len(ws))
        if rec['dtype'] in MECHANICAL | ELECTRICAL:
            lines = [(pts, classify(pts, rec, W, H)) for pts in centre_lines(ink) if len(pts) >= 2]
            if bx:
                lines = [(pts, c) for pts, c in lines if not any(on_border(pts, b) for b in bx)]
            res['centre_lines'] = len(lines)
        else:
            lines = []
        svg_centre_lines(os.path.join(OUT, tag + '.svg'), rec, lines)
        if lines:
            made.append('dxf' if rec['dtype'] in MECHANICAL else 'kicad_sch')
        res['made'] = made
        return sha, rec, res, None
    except Exception as e:
        return sha, rec, None, f'{type(e).__name__}: {e}'


def shard_of(key):
    """FNV-1a over the path's UTF-8, low byte: the 256 slices of make_drive_links.py and trace_overlay.js."""
    h = 0x811C9DC5
    for b in key.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f'{h & 0xFF:02x}'


def main():
    con = sqlite3.connect(DB, timeout=120)
    con.execute('CREATE TABLE IF NOT EXISTS traces (sha256 TEXT PRIMARY KEY, dest TEXT, rotate INTEGER, version INTEGER, made TEXT, info TEXT)')
    sha_of = dict(con.execute('SELECT dest, sha256 FROM files'))
    recs = json.load(open(TRAIN, encoding='utf-8'))
    for r in recs:
        m = __import__('re').match(r'([A-D]) ?\d', r['number'] or '') or __import__('re').match(r'([A-D]) ?\d', os.path.basename(r['path']))
        r['size'] = m.group(1) if m else None   # Ward-Beck's sheet size letter, "B 72032-02-001"
    done = {h: (rot, v) for h, rot, v in con.execute('SELECT sha256, rotate, version FROM traces WHERE made != ""')}
    only = arg('--only')
    todo = [(r, sha_of[r['path']]) for r in recs if r['path'] in sha_of and (not only or only in r['path'])
            and done.get(sha_of[r['path']]) != (r['rotate'], VERSION) and os.path.exists(os.path.join(ROOT, r['path']))]
    # PDF pages: by sha256 and page, traced again when the PDF changes
    con.execute('CREATE TABLE IF NOT EXISTS trace_pages (sha256 TEXT, page INTEGER, dest TEXT, version INTEGER, made TEXT, info TEXT,'
                ' PRIMARY KEY (sha256, page))')
    pages = json.load(open(PAGES, encoding='utf-8')) if os.path.exists(PAGES) and '--no-pdf' not in sys.argv else []
    for r in pages:
        m = __import__('re').match(r'([A-D]) ?\d', r['number'] or '')
        r['size'] = m.group(1) if m else None
    done_p = {(h, p) for h, p, v in con.execute('SELECT sha256, page, version FROM trace_pages WHERE made != ""') if v == VERSION}
    todo += [(r, sha_of[r['path']]) for r in pages if r['path'] in sha_of and (not only or only in r['path'])
             and (sha_of[r['path']], r['page']) not in done_p and os.path.exists(os.path.join(ROOT, r['path']))]
    if arg('--limit'):
        todo = todo[:int(arg('--limit'))]
    print(f'{len(todo)} drawings and PDF pages to trace', flush=True)
    os.makedirs(OUT, exist_ok=True)
    with Pool(int(os.environ.get('TRACE_JOBS', '6'))) as pool:
        for i, (sha, rec, res, err) in enumerate(pool.imap_unordered(job, todo, chunksize=2), 1):
            if err:
                print('skip', rec['path'], f'page {rec["page"]}' if rec.get('page') else '', err, flush=True)
            made_, info = (' '.join(res['made']), json.dumps(res)) if not err else ('', err)
            if rec.get('page'):
                con.execute('INSERT OR REPLACE INTO trace_pages VALUES (?,?,?,?,?,?)', (sha, rec['page'], rec['path'], VERSION, made_, info))
            else:
                con.execute('INSERT OR REPLACE INTO traces VALUES (?,?,?,?,?,?)', (sha, rec['path'], rec['rotate'], VERSION, made_, info))
            if i % 50 == 0 or i == len(todo):
                con.commit()
                print(f'traced {i}/{len(todo)}', flush=True)
    con.commit()
    made = dict(con.execute('SELECT sha256, made FROM traces WHERE made != ""'))
    made_p = {}   # sha256 → {page: made}
    for h, p, m in con.execute('SELECT sha256, page, made FROM trace_pages WHERE made != ""'):
        made_p.setdefault(h, {})[p] = m
    npages = {sha_of[r['path']]: r['pages'] for r in pages if r['path'] in sha_of}
    files = list(con.execute('SELECT dest, sha256 FROM files ORDER BY dest'))
    shown = {d: [h[:16], made[h]] for d, h in files if h in made}
    n_pages = 0
    for d, h in files:
        if h in made_p and d.lower().endswith('.pdf'):
            for p, m in made_p[h].items():
                shown[f'{d}#p{p}'] = [f'{h[:16]}-p{p}', m]
            shown[f'{d}#pages'] = [npages.get(h) or max(made_p[h]), sorted(made_p[h])]
            n_pages += len(made_p[h])
    shards = {}
    for d, v in shown.items():
        shards.setdefault(shard_of(d), {})[d] = v
    sd = os.path.join(ROOT, '_catalog', 'traces')
    shutil.rmtree(sd, ignore_errors=True)
    os.makedirs(sd)
    for k, m in shards.items():
        json.dump(m, open(os.path.join(sd, k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    # the trace as CAD data beside the drawing it came from: "<name> (traced).dxf", a PDF's pages "<name> p<N> (traced).dxf"
    # (trace_cad.cjs, from the SVG); one file per drawing, hard-linked into the folders of its other copies
    first, pairs, links = {}, [], []
    for d, h in files:
        base = os.path.join(ROOT, os.path.splitext(d)[0])
        each = [(h, h[:16], base + ' (traced).dxf')] if h in made else []
        if d.lower().endswith('.pdf'):
            each += [((h, p), f'{h[:16]}-p{p}', f'{base} p{p} (traced).dxf') for p in sorted(made_p.get(h, ()))]
        for key, tag, out in each:
            if key in first:
                links.append((first[key], out))
            else:
                first[key] = out
                pairs.append((os.path.join(OUT, tag + '.svg'), out))
    pj = os.path.join(tempfile.gettempdir(), 'wbs_trace_pairs.json')
    json.dump(pairs, open(pj, 'w'))
    r = subprocess.run(['node', os.path.join(HERE, 'trace_cad.cjs'), '--pairs', pj, '--dxf'], capture_output=True, text=True)
    print(r.stdout.strip() or r.stderr.strip()[-300:])
    for a, b in links:
        try:
            if os.path.exists(a) and not (os.path.exists(b) and os.path.samefile(a, b)):
                if os.path.exists(b):
                    os.remove(b)
                os.link(a, b)
        except OSError:
            shutil.copy(a, b)
    for js in ('trace_overlay.js', 'trace_cad.js'):   # the overlay, and the CAD converter built from extractors/src/traceCad.ts
        shutil.copy(os.path.join(HERE, js), os.path.join(ROOT, '_catalog', js))
    os.makedirs(os.path.join(ROOT, '_catalog', 'pdfjs'), exist_ok=True)   # pdf.js: the viewer draws a traced PDF's pages itself
    for js in ('pdf.min.mjs', 'pdf.worker.min.mjs'):
        if os.path.exists(os.path.join(PDFJS, js)):
            shutil.copy(os.path.join(PDFJS, js), os.path.join(ROOT, '_catalog', 'pdfjs', js))
    print(f'{len(made)} drawings traced; {sum("#" not in k for k in shown)} filed copies have traces;'
          f' {sum(len(v) for v in made_p.values())} PDF pages traced ({n_pages} on filed copies)')


if __name__ == '__main__':
    main()
