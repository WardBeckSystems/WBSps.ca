"""Unpack every .zip in the archive (once per distinct zip) so its contents can be read and OCR'd.

  timelines/data/unzipped/<first 12 hex of the zip's sha256>/<members…>
  table zip_members: zip_sha, zip_path (relative to WBSps.env), member, member_sha
WBSps.env is only read. Re-runnable: zips already unpacked are skipped.

usage: python3 unzip_all.py ARCHIVE_DIR DB_PATH OUT_DIR
"""
import hashlib, os, re, sqlite3, subprocess, sys, zipfile

ARCHIVE, DB, OUT = sys.argv[1:4]
SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def main():
    con = sqlite3.connect(DB, timeout=60)
    con.execute('CREATE TABLE IF NOT EXISTS zip_members (zip_sha TEXT, zip_path TEXT, member TEXT, member_sha TEXT, '
                'PRIMARY KEY (zip_sha, member))')
    zips = files = 0
    for root, _, names in os.walk(ARCHIVE):
        if SKIP.search('/' + os.path.relpath(root, ARCHIVE) + '/'):
            continue
        for fn in names:
            if not fn.lower().endswith('.zip'):
                continue
            p = os.path.join(root, fn)
            zsha = sha_bytes(open(p, 'rb').read())
            dest = os.path.join(OUT, zsha[:12])
            if con.execute('SELECT 1 FROM zip_members WHERE zip_sha=? LIMIT 1', (zsha,)).fetchone():
                continue
            try:
                z = zipfile.ZipFile(p)
                members = [i for i in z.infolist() if not i.is_dir()]
            except zipfile.BadZipFile:
                continue
            os.makedirs(dest, exist_ok=True)
            try:
                for info in members:
                    name = os.path.normpath(info.filename).lstrip('./')
                    if name.startswith('..') or os.path.isabs(name):
                        continue   # never write outside the cache
                    data = z.read(info)
                    target = os.path.join(dest, name)
                    os.makedirs(os.path.dirname(target), exist_ok=True)
                    with open(target, 'wb') as f:
                        f.write(data)
            except NotImplementedError:   # DOS PKZIP shrink / implode: Info-ZIP's unzip still reads them
                subprocess.run(['unzip', '-o', '-qq', p, '-d', dest], capture_output=True)
            for r, _, fs in os.walk(dest):
                for f in fs:
                    full = os.path.join(r, f)
                    con.execute('INSERT OR IGNORE INTO zip_members VALUES (?,?,?,?)',
                                (zsha, os.path.relpath(p, ARCHIVE), os.path.relpath(full, dest), sha_bytes(open(full, 'rb').read())))
                    files += 1
            zips += 1
            con.commit()
    print(f'{zips} zips unpacked, {files} files into {OUT}')


if __name__ == '__main__':
    main()
