#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Recover the original modification dates of archive files from their Google Drive downloads, matched by SHA-256.

The copies in WBSps.env were re-copied and show 2026, but a Google Drive download keeps each file's original
modification time (1995 for a DOS-era PCB file, say), on disk and inside the downloaded .zip files. This walks the
given folders and zips, hashes every file dated before 2026-01-01 (newer is a copy or download date, ignored) and
stores (sha256, mtime, year, name, source) in table `file_mtimes`. build.py then dates engineering files by it
("original file date").

Reads:   the download folders and .zip files named on the command line (they were in ~/Downloads)
Writes:  DB table file_mtimes (created if missing; rows added, never removed)
Status:  one-off (done 2026-10-18: 1,830 original dates, 1980-2024, from the H drive, ADVERTISEMENTS and WBS-INVENTORY downloads)
Rerun:   yes, safe: INSERT OR IGNORE on (sha256, mtime); run it again on any new Drive download
Needs:   standard library only

Usage:
    python3 tools/pipeline/file_dates.py --help
    python3 tools/pipeline/file_dates.py DB DIR_OR_ZIP [...] --dry-run   # count the dated entries, nothing written
    python3 tools/pipeline/file_dates.py tools/pipeline/wbs_timeline.db ~/Downloads/ADVERTISEMENTS-2026...zip

Tutorial:
    1. Download the folder from Google Drive (zip or unpacked); do not open or copy the files first (that resets dates).
    2. Run it on the folder or zip; it prints how many entries it read and how many match files filed in 2026/.
    3. Run build.py (run_all.sh) again so the files get their original dates.

Related: tools/pipeline/build.py, tools/pipeline/make_dates_infer.py
"""
import argparse, datetime, hashlib, os, sqlite3, zipfile

CUTOFF = datetime.datetime(2026, 1, 1)   # anything newer is a copy/download date, not the original


def sha_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('sources', nargs='+', help='downloaded folders and .zip files')
    ap.add_argument('--dry-run', action='store_true', help='count the dated entries, write nothing (hashes nothing)')
    a = ap.parse_args()
    if a.dry_run:
        n = 0
        for src in a.sources:
            if src.lower().endswith('.zip') and os.path.isfile(src):
                with zipfile.ZipFile(src) as z:
                    n += sum(1 for i in z.infolist() if not i.is_dir() and datetime.datetime(*i.date_time) < CUTOFF)
            else:
                n += sum(1 for root, _, files in os.walk(src) for fn in files
                         if datetime.datetime.fromtimestamp(os.path.getmtime(os.path.join(root, fn))) < CUTOFF)
        print(f'{n} dated entries would be read (nothing written)')
        return
    con = sqlite3.connect(a.db)
    con.execute('''CREATE TABLE IF NOT EXISTS file_mtimes (sha256 TEXT, mtime TEXT, year INTEGER, name TEXT, source TEXT,
                   PRIMARY KEY (sha256, mtime))''')
    n = 0
    for src in a.sources:
        if src.lower().endswith('.zip') and os.path.isfile(src):
            with zipfile.ZipFile(src) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    dt = datetime.datetime(*info.date_time)
                    if dt >= CUTOFF:
                        continue
                    con.execute('INSERT OR IGNORE INTO file_mtimes VALUES (?,?,?,?,?)',
                                (sha_bytes(z.read(info)), dt.isoformat(), dt.year, os.path.basename(info.filename),
                                 os.path.basename(src) + ':' + info.filename))
                    n += 1
        else:
            for root, _, files in os.walk(src):
                for fn in files:
                    p = os.path.join(root, fn)
                    dt = datetime.datetime.fromtimestamp(os.path.getmtime(p))
                    if dt >= CUTOFF:
                        continue
                    con.execute('INSERT OR IGNORE INTO file_mtimes VALUES (?,?,?,?,?)',
                                (sha_file(p), dt.isoformat(timespec='seconds'), dt.year, fn, p))
                    n += 1
        con.commit()
    total, y0, y1 = con.execute('SELECT COUNT(DISTINCT sha256), MIN(year), MAX(year) FROM file_mtimes').fetchone()
    matched = con.execute('SELECT COUNT(DISTINCT m.sha256) FROM file_mtimes m JOIN files f ON f.sha256 = m.sha256').fetchone()[0] \
        if con.execute("SELECT name FROM sqlite_master WHERE name='files'").fetchone() else 0
    print(f'{n} dated entries read; {total} distinct files dated {y0}–{y1}; {matched} match files in 2026/')


if __name__ == '__main__':
    main()
