#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Convert the archive images OCR cannot open (Photoshop, PICT, Canon raw, WordPerfect and CorelDRAW art) into PNGs.

ImageMagick converts .psd .pct .pict .cr2 .bmp (first layer, flattened, at most 2400 px); LibreOffice converts .wpg
and .cdr in batches of 30, and also CorelDRAW backups (.bak, .$$$) recognised by their RIFF/CDR header. Each PNG is
named by the first 12 hex digits of its original's SHA-256, and the table `converted` ties it back to the original so
ocr_media.py can read it and its text be traced to the right file. Originals already converted are skipped.

Reads:   ARCHIVE_DIR (WBSps.ca/WBSps.env), skipping forum / attachments / gallery / compiled folders
Writes:  OUT_DIR/<sha12>.png (normally tools/pipeline/data/converted, i.e. 2026/timelines/data/converted),
         DB table converted (orig_sha, orig_path relative to ARCHIVE_DIR, png_path, png_sha)
Status:  active (by hand, before ocr_media.py, when new art arrives; not in run_all.sh)
Rerun:   yes; converted originals are skipped, a PNG of the same name is overwritten
Needs:   ImageMagick (convert), LibreOffice (libreoffice --headless)

Usage:
    python3 tools/pipeline/convert_media.py --help
    python3 tools/pipeline/convert_media.py ARCHIVE_DIR DB OUT_DIR --dry-run   # how many it would convert, nothing written
    python3 tools/pipeline/convert_media.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline/data/converted

Tutorial:
    1. Lay the archive view out first (archive_store.py view), so WBSps.env holds every original.
    2. Run it; a PNG that did not appear means the converter could not read that file (try it by hand to see why).
    3. Then run ocr_media.py: it reads the converted PNGs and stores their text against the original.

Related: tools/pipeline/ocr_media.py, tools/pipeline/archive_store.py
"""
import argparse, hashlib, os, re, shutil, sqlite3, subprocess, tempfile

SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)
MAGICK = {'.psd', '.pct', '.pict', '.cr2', '.bmp'}
OFFICE = {'.wpg', '.cdr'}


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def kind(path, ext):
    if ext in MAGICK:
        return 'magick'
    if ext in OFFICE:
        return 'office'
    if ext in ('.bak', '.$$$'):
        with open(path, 'rb') as f:
            head = f.read(16)
        if head.startswith(b'RIFF') and b'CDR' in head:
            return 'office:.cdr'
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('archive', help='the archive view, WBSps.ca/WBSps.env')
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('out', help='where the PNGs go, tools/pipeline/data/converted')
    ap.add_argument('--dry-run', action='store_true', help='count what it would convert, write nothing')
    a = ap.parse_args()
    ARCHIVE, DB, OUT = a.archive, a.db, a.out
    if a.dry_run:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=60)
        have = con.execute("SELECT name FROM sqlite_master WHERE name='converted'").fetchone()
    else:
        con = sqlite3.connect(DB, timeout=60)
        con.execute('CREATE TABLE IF NOT EXISTS converted (orig_sha TEXT PRIMARY KEY, orig_path TEXT, png_path TEXT, png_sha TEXT)')
        os.makedirs(OUT, exist_ok=True)
        have = True
    office, n = [], 0
    for root, _, files in os.walk(ARCHIVE):
        if SKIP.search('/' + os.path.relpath(root, ARCHIVE) + '/'):
            continue
        for fn in files:
            p = os.path.join(root, fn)
            ext = os.path.splitext(fn)[1].lower()
            k = kind(p, ext)
            if not k:
                continue
            h = sha(p)
            if have and con.execute('SELECT 1 FROM converted WHERE orig_sha=?', (h,)).fetchone():
                continue
            png = os.path.join(OUT, h[:12] + '.png')
            if a.dry_run:
                n += 1
                continue
            if k == 'magick':
                subprocess.run(['convert', p + '[0]', '-flatten', '-resize', '2400x2400>', png], capture_output=True, timeout=300)
                if os.path.exists(png):
                    con.execute('INSERT OR REPLACE INTO converted VALUES (?,?,?,?)', (h, os.path.relpath(p, ARCHIVE), png, sha(png)))
                    con.commit()   # short transactions: the OCR processes share this database
                    n += 1
            else:
                office.append((h, p, '.cdr' if k == 'office:.cdr' else ext, png))
        if not a.dry_run:
            con.commit()
    if a.dry_run:
        print(f'{n} images would be converted to PNG in {OUT} (nothing written)')
        return
    for i in range(0, len(office), 30):   # LibreOffice: batches with unique names
        with tempfile.TemporaryDirectory() as tmp:
            for h, p, ext, png in office[i:i + 30]:
                shutil.copy(p, os.path.join(tmp, h[:12] + ext))
            subprocess.run(['libreoffice', '--headless', '--convert-to', 'png', '--outdir', OUT]
                           + [os.path.join(tmp, f) for f in os.listdir(tmp)], capture_output=True, timeout=1800)
        for h, p, ext, png in office[i:i + 30]:
            if os.path.exists(png):
                con.execute('INSERT OR REPLACE INTO converted VALUES (?,?,?,?)', (h, os.path.relpath(p, ARCHIVE), png, sha(png)))
                n += 1
        con.commit()
    print(f'{n} images converted to PNG in {OUT}')


if __name__ == '__main__':
    main()
