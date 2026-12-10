#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Run the archive's extractors on new scans, so a fresh upload is identified and filed like the rest of the archive.

The scanner page of the WBSps extractor suite (2026/extractors) calls this for each upload. For each file it prints,
as one JSON list: identity (size, SHA-256: is it already in the archive and where; MD5: its copy on Google Drive with
the Drive metadata and view / preview / thumbnail links); text (the PDF text layer, else EasyOCR with word boxes, on
the CPU if the GPU is busy); rotation (0 / 90 / 180 / 270, the audit_rotation.py test); title block (title_blocks.parse);
models and dates it names (build.py's and find_dates.py's rules); filing (the name and folder it would get in 2026:
YEAR - CODE - title).

Reads:   the FILEs; wbs_timeline.db (read-only); data/drive_listing.csv; the pipeline modules title_blocks, find_dates,
         build, audit_rotation (imported)
Writes:  nothing (JSON to stdout)
Status:  active (called by the extractor suite's scanner page)
Rerun:   safe: read-only.
Needs:   the OCR venv (easyocr, torch, numpy, Pillow); pdftotext and pdftoppm (poppler); OCR_GPU=1 to use the GPU

Usage:
    python3 tools/pipeline/scan_one.py --help
    OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/scan_one.py SCAN.jpg [SCAN2.pdf ...]

Tutorial:
    1. Normally the scanner page runs it; to test by hand, run it with the OCR venv on one scan.
    2. Read the JSON: in_archive (already filed?), drive (a Drive copy?), title_block, models and filing.
    3. A wrong filing usually means a wrong title-block reading: compare "text" with the sheet; the rules are in
       title_blocks.py and build.py.
    4. It writes nothing: filing the scan for real is build.py's job on the next run_all.sh.

Related: tools/pipeline/title_blocks.py, tools/pipeline/build.py, tools/pipeline/find_dates.py,
         tools/pipeline/audit_rotation.py, tools/pipeline/extractors.py
"""
import argparse
import csv
import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '2026'))   # the archive tree (this script: tools/pipeline)
DB = os.path.join(HERE, 'wbs_timeline.db')
ARCHIVE = os.path.join(os.path.dirname(ROOT), 'WBSps.env')
sys.path.insert(0, HERE)
tb = fd = bd = ar = None   # the pipeline modules, loaded by main()


def load(module, argv):
    """The pipeline scripts read their arguments when imported: give them what they expect."""
    saved, sys.argv = sys.argv, argv
    try:
        return __import__(module)
    finally:
        sys.argv = saved


def load_modules():
    """The four pipeline modules scan_one uses; some read their arguments when imported."""
    global tb, fd, bd, ar
    tb = load('title_blocks', ['title_blocks.py', 'parse', DB, ROOT])
    fd = load('find_dates', ['find_dates.py', DB])
    bd = load('build', ['build.py', ARCHIVE, ROOT, DB])
    ar = load('audit_rotation', ['audit_rotation.py', DB, ROOT])


def hashes(path):
    s, m = hashlib.sha256(), hashlib.md5()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            s.update(block)
            m.update(block)
    return s.hexdigest(), m.hexdigest()


def drive_by_md5():
    p = os.path.join(HERE, 'data', 'drive_listing.csv')
    out = {}
    if os.path.exists(p):
        for r in csv.DictReader(open(p, encoding='utf-8')):
            if r.get('md5'):
                public = r['path'].split('/')[0] == 'PUBLIC'
                if r['md5'] not in out or public:   # a public copy wins
                    key = f"?resourcekey={r['resource_key']}" if r.get('resource_key') else ''
                    out[r['md5']] = {'id': r['id'], 'path': r['path'], 'name': r['name'], 'modified': r['modified'],
                                     'mime': r['mime'], 'public': public,
                                     'view': f"https://drive.google.com/file/d/{r['id']}/view{key}",
                                     'preview': f"https://drive.google.com/file/d/{r['id']}/preview{key}",
                                     'thumbnail': f"https://drive.google.com/thumbnail?sz=w640&id={r['id']}"
                                                  + (f"&resourcekey={r['resource_key']}" if r.get('resource_key') else '')}
    return out


def read_text(path, reader):
    """PDF text layer first; otherwise EasyOCR on the image (first page of a scanned PDF), with word boxes."""
    ext = os.path.splitext(path)[1].lower()
    if ext == '.pdf':
        t = subprocess.run(['pdftotext', '-l', '3', '-layout', path, '-'], capture_output=True, text=True).stdout
        if len(t.strip()) > 40:
            return t, [], 'pdf text layer', None, None
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    with tempfile.TemporaryDirectory() as tmp:
        img = os.path.join(tmp, 'p.png')
        if ext == '.pdf':
            subprocess.run(['pdftoppm', '-r', '150', '-gray', '-png', '-f', '1', '-l', '1', '-singlefile', path, img[:-4]], capture_output=True)
            if not os.path.exists(img):
                return '', [], 'unreadable', None, None
            im = Image.open(img).convert('L')
        elif ext in ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.gif', '.webp'):
            im = ImageOps.exif_transpose(Image.open(path)).convert('L')
        else:
            return '', [], 'not an image or PDF', None, None
        im.thumbnail((2200, 2200))
        rot = rotation(reader, im)   # read the sheet the right way up: an upside-down title block reads as nonsense
        if rot and rot['verdict'].startswith('rotate'):
            im = im.rotate(rot['rotate'], expand=True)
        im.save(img)
        res = reader.readtext(img)
        W, H = im.size
    boxes = [{'x0': round(min(p[0] for p in b) / W, 4), 'y0': round(min(p[1] for p in b) / H, 4),
              'x1': round(max(p[0] for p in b) / W, 4), 'y1': round(max(p[1] for p in b) / H, 4), 'text': t, 'conf': round(float(c), 3)}
             for b, t, c in res]
    return '\n'.join(t for _, t, _ in res), boxes, 'EasyOCR' + (f" (turned {rot['rotate']}°)" if rot and rot['verdict'].startswith('rotate') else ''), im, rot


def rotation(reader, im):
    if im is None:
        return None
    import numpy as np
    small = im.copy()
    small.thumbnail((ar.SIDE, ar.SIDE))
    hl, _ = reader.detect(np.array(small), min_size=12)
    boxes = [b for b in (hl[0] if hl else []) if (b[1] - b[0]) * (b[3] - b[2]) > 150]
    if len(boxes) < 4:
        return {'verdict': 'no text', 'rotate': 0}
    big = sorted(boxes, key=lambda b: -(b[1] - b[0]) * (b[3] - b[2]))[:14]
    sc = {a: ar.score(reader, small, big, a)[0] for a in (0, 90, 180, 270)}
    best = max(sc, key=sc.get)
    margin = sc[best] - max(v for a, v in sc.items() if a != best)
    verdict = 'upright' if best == 0 else ('unsure' if margin < 3 or sc[best] < 6 or sc[best] < 1.3 * sc[0] else f'rotate {best}')
    return {'verdict': verdict, 'rotate': best, 'scores': {str(a): round(v, 2) for a, v in sc.items()}}


def dates_in(text):
    out = []
    for kind, score, rx in fd.PATTERNS:
        for m in rx.finditer(text):
            try:
                y = fd.parse(kind, m)
            except Exception:
                y = None
            y = y[0] if isinstance(y, tuple) else y
            if y:
                out.append({'kind': kind, 'year': y, 'text': m.group(0)[:60]})
    return out[:20]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('files', nargs='+', metavar='FILE', help='scans or PDFs to read')
    a = ap.parse_args()
    load_modules()
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    known = {c for (c,) in con.execute('SELECT code FROM modules')}
    drive = drive_by_md5()
    import easyocr
    reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    results = []
    for path in a.files:
        name = os.path.basename(path)
        sha, md5 = hashes(path)
        r = {'file': name, 'size': os.path.getsize(path), 'sha256': sha, 'md5': md5}
        r['in_archive'] = [d for (d,) in con.execute('SELECT dest FROM files WHERE sha256 = ?', (sha,))]
        r['drive'] = drive.get(md5)
        try:
            text, boxes, how, im, rot = read_text(path, reader)
        except RuntimeError as e:   # the GPU is busy (an archive OCR pass): read it on the CPU instead
            if 'out of memory' not in str(e).lower():
                raise
            import torch
            torch.cuda.empty_cache()
            reader = easyocr.Reader(['en'], gpu=False, verbose=False)
            text, boxes, how, im, rot = read_text(path, reader)
            how += ' on the CPU (the GPU was busy)'
        r['text'], r['boxes'], r['read_by'] = text[:20000], boxes[:600], how
        r['rotation'] = rot
        r['title_block'] = tb.parse(text, fallback_number=name) if text else {}
        codes = list(dict.fromkeys(([r['title_block']['model']] if r['title_block'].get('model') else [])
                                   + bd.products_in(name + ' ' + text) + bd.codes_in(name + ' ' + text)))
        r['models'] = [{'code': c, 'known': c in known, 'page': f'PAGES/{c}.html' if c in known else ''} for c in codes[:30]]
        r['dates'] = dates_in(text)
        t = r['title_block']
        year = t.get('year') or next((d['year'] for d in r['dates'] if d['kind'] in ('labelled', 'copyright')), None)
        code = next((m['code'] for m in r['models'] if m['known']), '') or t.get('model', '')
        label = t.get('number') or code or 'DOC'
        good = lambda x: x and sum(bool(re.search(r'[AEIOUY]', w, re.I)) for w in x.split()) >= len(x.split()) * .8
        title = t.get('title') if good(t.get('title')) else os.path.splitext(name)[0]
        folder = bd.device_folder(code, bd.category(code)) if code and code in known else 'DOCUMENTS/_scanned'
        r['filing'] = {'name': bd.safe(f"{year or '19xx'} - {label} - {title}") + os.path.splitext(name)[1].lower(),
                       'folder': folder, 'year': year, 'code': code}
        results.append(r)
    print(json.dumps(results, ensure_ascii=False))


if __name__ == '__main__':
    main()
