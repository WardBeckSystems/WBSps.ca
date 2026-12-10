#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Unpack every .zip in the archive (once per distinct zip) so its contents can be read and OCR'd.

Walks ARCHIVE_DIR for .zip files (forum attachments, galleries and compiled output are skipped), hashes each, and
unpacks a zip not seen before into OUT_DIR/<first 12 hex of its SHA-256>/; members that would land outside that
folder are refused. Old DOS PKZIP methods (shrink / implode) fall back to Info-ZIP's unzip. Every member is listed
in table zip_members with its own SHA-256. The archive itself is only read.

Reads:   every .zip under ARCHIVE_DIR (WBSps.env); wbs_timeline.db (zip_members)
Writes:  OUT_DIR/<sha12>/<members> (data/unzipped in run_all.sh); wbs_timeline.db table zip_members (rows added)
Status:  active (run_all.sh, after extract_docs.py; extract_office.py and extract_cad.py then read OUT_DIR)
Rerun:   safe: zips already in zip_members are skipped; nothing is deleted.
Needs:   standard library only; `unzip` (Info-ZIP) for old PKZIP methods

Usage:
    python3 tools/pipeline/unzip_all.py --help
    python3 tools/pipeline/unzip_all.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline/data/unzipped --dry-run
    python3 tools/pipeline/unzip_all.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline/data/unzipped

Tutorial:
    1. run_all.sh runs it once archive_store.py has laid the archive out in WBSps.env.
    2. --dry-run lists the zips not yet unpacked (it still hashes each zip, so it reads them all); nothing written.
    3. Run it; it prints how many zips and files it unpacked. Re-running unpacks only new zips.
    4. Then extract_office.py and extract_cad.py read the unpacked folder (run_all.sh does both).

Related: tools/pipeline/extract_office.py, tools/pipeline/extract_cad.py, tools/pipeline/run_all.sh
"""
import argparse
import hashlib
import os
import re
import sqlite3
import subprocess
import zipfile

SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)


def sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('archive', help='the archive drop folder to walk (WBSps.env)')
    ap.add_argument('db', help='the archive database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('out', help='where zips are unpacked (tools/pipeline/data/unzipped)')
    ap.add_argument('--dry-run', action='store_true', help='list the zips not yet unpacked; write nothing')
    a = ap.parse_args()
    ARCHIVE, OUT = a.archive, a.out
    if a.dry_run:
        con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True, timeout=60)
        if not con.execute("SELECT 1 FROM sqlite_master WHERE name = 'zip_members'").fetchone():
            con = sqlite3.connect(':memory:')
    else:
        con = sqlite3.connect(a.db, timeout=60)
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
            with open(p, 'rb') as fh:
                zsha = sha_bytes(fh.read())
            dest = os.path.join(OUT, zsha[:12])
            if con.execute('SELECT 1 FROM zip_members WHERE zip_sha=? LIMIT 1', (zsha,)).fetchone():
                continue
            if a.dry_run:
                print('would unpack', os.path.relpath(p, ARCHIVE))
                zips += 1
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
    print(f'{zips} zips {"would be unpacked" if a.dry_run else "unpacked"}, {files} files into {OUT}')


if __name__ == '__main__':
    main()
