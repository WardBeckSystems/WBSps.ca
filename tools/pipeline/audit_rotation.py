#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Find the drawing scans that are turned on their side or upside down, so they can be shown upright. Rotates nothing.

For every drawing image (a drawing number in its name, or filed in a module's SCHEMATICS / MECHANICAL / PINOUTS
folder) EasyOCR finds the text and the script measures how its lines run: lines that run up and down mean the sheet is
turned 90 degrees one way or the other. The largest pieces of text are then read under each turn (0, 90, 180, 270) and
scored by how confidently they read and how many title-block words they give (WARD-BECK, DRN, SCALE, ISSUE ...). The
turn that reads best is the verdict; a close call is "unsure". rotate = degrees counter-clockwise that make it upright.
Only drawings not audited before are read, unless --redo. ROOT_2026 is the pipeline's working tree WBSps.ca/2026
(untracked; not the site root); the files table's dest paths are relative to it.

Reads:   DB table files (dest, sha256), the images under ROOT_2026 (2026/Modules/... are links into the module repos)
Writes:  DB table rotation_audit (sha256, dest, width, height, boxes, tall, verdict, rotate, scores, margin, sample),
         tools/pipeline/data/rotation_audit.csv, ROOT_2026/rotation_audit.html (every suspect shown turned, to check by eye)
Status:  active (run_all.sh, new drawings only; scan_one.py imports SIDE and score())
Rerun:   yes; audited drawings are skipped (--redo reads them all again); the CSV and the page are rewritten
Needs:   the OCR venv: easyocr, torch, numpy, Pillow (2026/extractors/ocr_tool/venv-gpu); OCR_GPU=1 for the GPU

Usage:
    python3 tools/pipeline/audit_rotation.py --help
    python3 tools/pipeline/audit_rotation.py DB ROOT_2026 --dry-run   # how many drawings would be read, nothing written
    python3 tools/pipeline/audit_rotation.py DB ROOT_2026 --report    # the CSV and the page again from the table, no OCR
    OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/audit_rotation.py tools/pipeline/wbs_timeline.db 2026

Tutorial:
    1. Run after build.py has filed the drawings (the files table); run_all.sh does it on every rebuild.
    2. To try it on a few first: AUDIT_SAMPLE=50 (a spread across the archive) in the environment.
    3. Open 2026/rotation_audit.html: each suspect is shown as it would look turned. A wrong one goes in
       data/rotation_overrides.json; make_rotation.py then shows the rest upright on the site.

Related: tools/pipeline/make_rotation.py, tools/pipeline/reread_turned.py, tools/pipeline/scan_one.py
"""
import argparse, csv, html, json, os, re, sqlite3
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
DB = ROOT = ''   # set by main() from the command line
DRAW = re.compile(r'\d{3,6}[-_ .]0[1-9][-_ .]\d{3}')
KIND_DIR = re.compile(r'^Modules/[^/]+/[^/]+/(SCHEMATICS|MECHANICAL|PINOUTS)/[^/]+$')   # a module's drawing folders
KEY = re.compile(r'WARD|BECK|SYSTEMS|\bWBS\b|DRN|DRAWN|CKD|CHECKED|SCALE|ISSUE|TITLE|TOLERANCE|MATERIAL|DATE|FINISH|REVISION|APP\b|ENG\b', re.I)
SIDE = 1280      # the scan is read at this size: enough to find text, quick to read


def score(reader, im, boxes, angle):
    """How well the largest pieces of text read when the crops are turned by `angle` degrees (counter-clockwise)."""
    import numpy as np
    total, hits, texts = 0.0, 0, []
    for (x0, x1, y0, y1) in boxes:
        crop = im.crop((max(0, x0 - 3), max(0, y0 - 3), x1 + 3, y1 + 3)).rotate(angle, expand=True)
        if crop.width < 8 or crop.height < 8:
            continue
        for _, t, c in reader.recognize(np.array(crop)):
            alnum = sum(ch.isalnum() for ch in t) / max(1, len(t))
            words = len(re.findall(r'[A-Za-z]{3,}', t))
            total += c * alnum * (1 + min(3, words))
            hits += len(KEY.findall(t))
            texts.append(t)
    return total + 6 * hits, ' | '.join(texts)[:200]   # the title block decides: its words count most


def audit(redo=False, dry_run=False):
    if dry_run:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=120)
        have = con.execute("SELECT name FROM sqlite_master WHERE name='rotation_audit'").fetchone()
    else:
        con = sqlite3.connect(DB, timeout=120)
        con.execute('''CREATE TABLE IF NOT EXISTS rotation_audit (sha256 TEXT PRIMARY KEY, dest TEXT, width INTEGER, height INTEGER,
                       boxes INTEGER, tall REAL, verdict TEXT, rotate INTEGER, scores TEXT, margin REAL, sample TEXT)''')
        have = True
    done = set() if redo or not have else {h for (h,) in con.execute('SELECT sha256 FROM rotation_audit')}
    todo, seen = [], set()
    for dest, h in con.execute('SELECT dest, sha256 FROM files ORDER BY dest'):
        if dest.lower().endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp')) and h not in seen and \
                (DRAW.search(os.path.basename(dest)) or KIND_DIR.match(dest)):   # drawings only, not photos
            seen.add(h)
            if h not in done and os.path.exists(os.path.join(ROOT, dest)):
                todo.append((h, dest))
    if os.environ.get('AUDIT_SAMPLE'):   # a spread across the archive, to try the audit out
        step = max(1, len(todo) // int(os.environ['AUDIT_SAMPLE']))
        todo = todo[::step][:int(os.environ['AUDIT_SAMPLE'])]
    print(f'{len(todo)} drawing images to audit ({len(done)} done before)', flush=True)
    if dry_run:
        return
    import easyocr
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    for i, (h, dest) in enumerate(todo, 1):
        try:
            im = ImageOps.exif_transpose(Image.open(os.path.join(ROOT, dest))).convert('L')
            W, H = im.size
            im.thumbnail((SIDE, SIDE))
            import numpy as np
            hl, fl = reader.detect(np.array(im), min_size=12)
            boxes = [b for b in (hl[0] if hl else []) if (b[1] - b[0]) * (b[3] - b[2]) > 150]
        except Exception as e:
            con.execute('INSERT OR REPLACE INTO rotation_audit VALUES (?,?,?,?,?,?,?,?,?,?,?)', (h, dest, 0, 0, 0, 0, 'unreadable', 0, '{}', 0, str(e)[:120]))
            continue
        if len(boxes) < 4:
            con.execute('INSERT OR REPLACE INTO rotation_audit VALUES (?,?,?,?,?,?,?,?,?,?,?)', (h, dest, W, H, len(boxes), 0, 'no text', 0, '{}', 0, ''))
        else:
            tall = sum(1 for b in boxes if (b[3] - b[2]) > 1.4 * (b[1] - b[0])) / len(boxes)
            big = sorted(boxes, key=lambda b: -(b[1] - b[0]) * (b[3] - b[2]))[:14]
            angles = (0, 90, 180, 270)   # every turn: side notes can run up the page on an upright drawing
            sc = {a: score(reader, im, big, a) for a in angles}
            best = max(sc, key=lambda a: sc[a][0])
            margin = sc[best][0] - max(s[0] for a, s in sc.items() if a != best)   # over the runner-up
            rotate = best
            if rotate == 0:
                verdict = 'upright'
            elif margin < 3 or sc[best][0] < 6 or sc[best][0] < 1.3 * sc[0][0]:
                verdict = 'unsure'
            else:
                verdict = f'rotate {rotate}'
            con.execute('INSERT OR REPLACE INTO rotation_audit VALUES (?,?,?,?,?,?,?,?,?,?,?)',
                        (h, dest, W, H, len(boxes), round(tall, 2), verdict, rotate,
                         json.dumps({a: round(s[0], 2) for a, s in sc.items()}), round(margin, 2), sc[best][1]))
        if i % 25 == 0 or i == len(todo):
            con.commit()
            print(f'audited {i}/{len(todo)}', flush=True)
    con.commit()
    report(con)


def report(con):
    rows = con.execute('SELECT dest, width, height, boxes, tall, verdict, rotate, scores, margin, sample FROM rotation_audit ORDER BY verdict, dest').fetchall()
    os.makedirs(os.path.join(HERE, 'data'), exist_ok=True)
    with open(os.path.join(HERE, 'data', 'rotation_audit.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['dest', 'width', 'height', 'boxes', 'tall', 'verdict', 'rotate', 'scores', 'margin', 'sample'])
        w.writerows(rows)
    counts = {}
    for r in rows:
        counts[r[5]] = counts.get(r[5], 0) + 1
    sus = [r for r in rows if r[5].startswith('rotate') or r[5] == 'unsure']
    cards = ''.join(
        f'<figure><a href="viewer.html?f={quote(d)}"><img loading="lazy" src="{quote(d)}" alt="" style="transform:rotate({-rot}deg)"></a>'
        f'<figcaption><b>{html.escape(v)}</b> · {html.escape(os.path.basename(d))}<br><small>text lines running up and down: {tall:.0%} · '
        f'scores {html.escape(sc)}</small></figcaption></figure>'
        for d, W, H, n, tall, v, rot, sc, m, s in sus)
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Rotation Audit</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">
<style>
:root {{ --vinyl:#151515; --paper:#fbfaf4; --type:#1f1e1c; --faint:#6d6a63; --rule:#d6d0c0; }}
html {{ background:var(--vinyl) }} body {{ margin:0; padding:28px 16px; color:var(--type); font:14px/1.5 "Courier Prime","Courier New",monospace }}
.page {{ max-width:1100px; margin:0 auto; background:var(--paper); padding:40px clamp(16px,5vw,60px); box-shadow:0 18px 40px rgba(0,0,0,.55) }}
h1 {{ font-size:18px; text-transform:uppercase; letter-spacing:.08em; text-decoration:underline; text-underline-offset:6px }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(230px, 1fr)); gap:18px }}
figure {{ margin:0 }} figure a {{ display:grid; place-items:center; height:230px; background:#fff; border:1px solid var(--rule); overflow:hidden }}
figure img {{ max-width:200px; max-height:200px }} figcaption {{ font-size:12px; margin-top:4px; word-break:break-word }} small {{ color:var(--faint) }}
</style></head><body><article class="page">
<p><a href="index.html">← Index</a></p>
<h1>Rotation audit of the drawing scans</h1>
<p>{len(rows):,} drawing images read. {", ".join(f"{v}: {n:,}" for v, n in sorted(counts.items()))}.</p>
<p>Below, every scan that reads better turned, shown <b>as it would be after turning</b>. If one looks wrong, it stays as it is.
Nothing has been rotated yet.</p>
<div class="grid">{cards}</div></article></body></html>'''
    with open(os.path.join(ROOT, 'rotation_audit.html'), 'w', encoding='utf-8') as f:
        f.write(page)
    print('audit:', ', '.join(f'{v} {n}' for v, n in sorted(counts.items())), f'→ {os.path.join(ROOT, "rotation_audit.html")}')


def main():
    global DB, ROOT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('root', help='the pipeline working tree, WBSps.ca/2026')
    ap.add_argument('--redo', action='store_true', help='read every drawing again, not only new ones')
    ap.add_argument('--report', action='store_true', help='only write the CSV and the page again from the table')
    ap.add_argument('--dry-run', action='store_true', help='count the drawings it would read, write nothing')
    a = ap.parse_args()
    DB, ROOT = a.db, os.path.abspath(a.root)
    if a.report:
        report(sqlite3.connect(DB))
    else:
        audit(redo=a.redo, dry_run=a.dry_run)


if __name__ == '__main__':
    main()
