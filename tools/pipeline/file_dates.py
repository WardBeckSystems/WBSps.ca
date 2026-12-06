"""Record original file modification dates, matched to archive files by SHA-256.

Google Drive downloads keep each file's original modification time (e.g. 1995 for a DOS-era PCB file), but the copies
inside WBSps.env were re-copied and show 2026. This reads the dates from the downloaded folders and from inside the
downloaded .zip files, and stores them in table `file_mtimes`. Dates within a day of the download itself are ignored.

usage: python3 file_dates.py DB_PATH DIR_OR_ZIP [DIR_OR_ZIP ...]
"""
import datetime, hashlib, os, sqlite3, sys, zipfile

DB, SOURCES = sys.argv[1], sys.argv[2:]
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
    con = sqlite3.connect(DB)
    con.execute('''CREATE TABLE IF NOT EXISTS file_mtimes (sha256 TEXT, mtime TEXT, year INTEGER, name TEXT, source TEXT,
                   PRIMARY KEY (sha256, mtime))''')
    n = 0
    for src in SOURCES:
        if src.lower().endswith('.zip') and os.path.isfile(src):
            z = zipfile.ZipFile(src)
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
