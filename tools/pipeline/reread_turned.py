#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Read the title blocks of turned drawings again, the right way up, so they are named from what they really say.

The first title-block pass read every scan as it lay, so a drawing on its side or upside down gave nonsense
("OOSL OOVL OOSL", "SUAAVJ LNDNI GNNDOW"). For every drawing the rotation audit (table rotation_audit, verdict
"rotate N") says to turn, this turns the sheet upright, reads its title-block corner with EasyOCR as title_blocks.py
does, and replaces its tb_ocr text. Table tb_reread remembers which were read at which angle, so each is read once.

Reads:   wbs_timeline.db (files, rotation_audit, tb_reread, tb_ocr); the drawing images under ROOT
Writes:  wbs_timeline.db tables tb_ocr (rows replaced) and tb_reread
Status:  active (run_all.sh, after make_rotation.py; run with the OCR venv)
Rerun:   safe: drawings already re-read at the same angle are skipped; a changed angle is read again.
Needs:   the OCR venv (easyocr, torch, Pillow); OCR_GPU=1 to use the GPU

Usage:
    python3 tools/pipeline/reread_turned.py --help
    python3 tools/pipeline/reread_turned.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # how many, nothing written
    OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/reread_turned.py \
        tools/pipeline/wbs_timeline.db 2026                                                   # read them upright

Tutorial:
    1. Run after audit_rotation.py and make_rotation.py have filled rotation_audit (run_all.sh does it in order).
    2. --dry-run prints how many turned drawings are waiting (no OCR loaded, nothing written).
    3. Run it with the OCR venv; it prints "read upright i/n" every 25 drawings and commits as it goes.
    4. Then `title_blocks.py parse` and the next build.py name the files from the new readings.

Related: tools/pipeline/title_blocks.py, tools/pipeline/audit_rotation.py, tools/pipeline/make_rotation.py
"""
import argparse
import os
import sqlite3
import tempfile


def corner_text(reader, path, deg):
    from PIL import Image, ImageOps
    Image.MAX_IMAGE_PIXELS = None
    im = Image.open(path)
    im.draft('L', (4000, 4000))
    im = ImageOps.exif_transpose(im).convert('L').rotate(deg, expand=True)
    w, h = im.size
    if h > w:   # still portrait when upright: the title block is at the foot of the sheet
        boxes = [im.crop((0, int(h * 0.62), w, h))]
    else:       # landscape: Ward-Beck's title block sits bottom right
        boxes = [im.crop((int(w * 0.48), int(h * 0.66), w, h))]
    lines = []
    with tempfile.TemporaryDirectory() as tmp:
        for n, c in enumerate(boxes):
            c.thumbnail((1800, 1800))
            if c.width < 900:
                c = c.resize((c.width * 2, c.height * 2))
            p = os.path.join(tmp, f'{n}.png')
            c.save(p)
            lines += reader.readtext(p, detail=0, paragraph=False)
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the archive database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('root', help='the archive tree the files table is relative to (2026)')
    ap.add_argument('--dry-run', action='store_true', help='count the turned drawings waiting; write nothing')
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    if a.dry_run:
        con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True, timeout=120)
        have = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        done = dict(con.execute('SELECT sha256, rotate FROM tb_reread')) if 'tb_reread' in have else {}
    else:
        con = sqlite3.connect(a.db, timeout=120)
        con.execute('CREATE TABLE IF NOT EXISTS tb_reread (sha256 TEXT PRIMARY KEY, rotate INTEGER)')
        con.execute('CREATE TABLE IF NOT EXISTS tb_ocr (sha256 TEXT PRIMARY KEY, path TEXT, text TEXT)')
        done = dict(con.execute('SELECT sha256, rotate FROM tb_reread'))
    dest_of = {}
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        dest_of.setdefault(h, d)
    todo = [(h, r) for h, r in con.execute("SELECT sha256, rotate FROM rotation_audit WHERE verdict LIKE 'rotate %'")
            if done.get(h) != r and h in dest_of and os.path.exists(os.path.join(root, dest_of[h]))]
    print(f'{len(todo)} turned drawings to read again upright', flush=True)
    if not todo or a.dry_run:
        return
    import easyocr
    reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    for i, (h, deg) in enumerate(todo, 1):
        dest = dest_of[h]
        try:
            text = corner_text(reader, os.path.join(root, dest), deg)
        except Exception as e:
            print('skip', dest, e, flush=True)
            continue
        con.execute('INSERT OR REPLACE INTO tb_ocr VALUES (?,?,?)', (h, dest, text))
        con.execute('INSERT OR REPLACE INTO tb_reread VALUES (?,?)', (h, deg))
        if i % 25 == 0 or i == len(todo):
            con.commit()
            print(f'read upright {i}/{len(todo)}', flush=True)
    con.commit()


if __name__ == '__main__':
    main()
