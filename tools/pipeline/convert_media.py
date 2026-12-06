"""Convert archive images that OCR can't open into PNGs, so ocr_media.py can read them.

  .psd .pct .pict .cr2 .bmp     -> ImageMagick
  .wpg .cdr (and CorelDraw .bak) -> LibreOffice
Output timelines/data/converted/<first 12 hex of the original's sha256>.png, and table `converted`
(orig_sha, orig_path relative to WBSps.env, png_path, png_sha) so OCR text can be traced back to the original file.
Re-runnable: originals already converted are skipped.

usage: python3 convert_media.py ARCHIVE_DIR DB_PATH OUT_DIR
"""
import hashlib, os, re, shutil, sqlite3, subprocess, sys, tempfile

ARCHIVE, DB, OUT = sys.argv[1:4]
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
        head = open(path, 'rb').read(16)
        if head.startswith(b'RIFF') and b'CDR' in head:
            return 'office:.cdr'
    return None


def main():
    con = sqlite3.connect(DB, timeout=60)
    con.execute('CREATE TABLE IF NOT EXISTS converted (orig_sha TEXT PRIMARY KEY, orig_path TEXT, png_path TEXT, png_sha TEXT)')
    os.makedirs(OUT, exist_ok=True)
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
            if con.execute('SELECT 1 FROM converted WHERE orig_sha=?', (h,)).fetchone():
                continue
            png = os.path.join(OUT, h[:12] + '.png')
            if k == 'magick':
                subprocess.run(['convert', p + '[0]', '-flatten', '-resize', '2400x2400>', png], capture_output=True, timeout=300)
                if os.path.exists(png):
                    con.execute('INSERT OR REPLACE INTO converted VALUES (?,?,?,?)', (h, os.path.relpath(p, ARCHIVE), png, sha(png)))
                    con.commit()   # short transactions: the OCR processes share this database
                    n += 1
            else:
                office.append((h, p, '.cdr' if k == 'office:.cdr' else ext, png))
        con.commit()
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
