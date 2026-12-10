#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Catalogue the archive's audio recordings so the wiki can list them: table `audio` and data/audio.csv.

Walks the archive for .wav and .mp3 files (each distinct file once, by SHA-256) and reads their headers, no decoding:
WAV / BWF gives duration, sample rate, bit depth, channels and the Broadcast-WAV `bext` description, originator and
origination date; MP3 gives a duration estimate from size and bitrate and the ID3v1 / ID3v2 title and artist.
The table is dropped and written again on every run.

Reads:   ARCHIVE_DIR (WBSps.ca/WBSps.env during run_all.sh), skipping /compiled/ folders
Writes:  DB table audio (replaced), OUT_DIR/data/audio.csv (OUT_DIR is tools/pipeline, so 2026/timelines/data/audio.csv)
Status:  active (run_all.sh, after the curve notes)
Rerun:   yes; the table and the CSV are rebuilt from scratch each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/audio_catalog.py --help
    python3 tools/pipeline/audio_catalog.py ARCHIVE_DIR DB OUT_DIR --dry-run   # count the recordings, nothing written
    python3 tools/pipeline/audio_catalog.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline   # rebuild it

Tutorial:
    1. run_all.sh runs it with the drop folder laid out (archive_store.py view); by hand, lay the view out first.
    2. Check the printed line: N distinct audio files, H hours. A big drop means the archive view is incomplete.
    3. make_wiki.py turns the table into the Recordings wiki page; open data/audio.csv to see each file's facts.

Related: tools/pipeline/run_all.sh, tools/pipeline/archive_store.py, tools/pipeline/make_wiki.py
"""
import argparse, csv, hashlib, os, re, sqlite3, struct

SKIP = re.compile(r'/compiled/', re.I)


def wav_info(path):
    info = {}
    with open(path, 'rb') as f:
        head = f.read(12)
        if head[:4] not in (b'RIFF', b'RF64') or head[8:12] != b'WAVE':
            return info
        while True:
            h = f.read(8)
            if len(h) < 8:
                break
            cid, size = h[:4], struct.unpack('<I', h[4:])[0]
            if cid == b'fmt ':
                d = f.read(size)
                fmt, ch, rate, _, _, bits = struct.unpack('<HHIIHH', d[:16])
                info.update(channels=ch, rate=rate, bits=bits)
            elif cid == b'data':
                info['data'] = size
                f.seek(size + (size & 1), 1)
            elif cid == b'bext':
                d = f.read(size)
                info['description'] = d[:256].split(b'\0')[0].decode('latin-1').strip()
                info['originator'] = d[256:288].split(b'\0')[0].decode('latin-1').strip()
                info['origination'] = (d[320:330].decode('latin-1') + ' ' + d[330:338].decode('latin-1')).strip()
            else:
                f.seek(size + (size & 1), 1)
    if info.get('rate') and info.get('bits') and info.get('channels') and info.get('data'):
        info['seconds'] = round(info['data'] / (info['rate'] * info['channels'] * info['bits'] / 8), 1)
    return info


def mp3_info(path):
    info = {}
    with open(path, 'rb') as f:
        data = f.read()
    if data[-128:-125] == b'TAG':
        info['title'] = data[-125:-95].split(b'\0')[0].decode('latin-1').strip()
        info['artist'] = data[-95:-65].split(b'\0')[0].decode('latin-1').strip()
    m = re.search(rb'TIT2....\x00\x00?([^\x00]{1,80})', data[:4096])
    if m and not info.get('title'):
        info['title'] = m.group(1).decode('latin-1', 'ignore').strip()
    i = data.find(b'\xff\xfb')
    if i >= 0 and i + 4 <= len(data):
        rates = [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 0]
        kbps = rates[data[i + 2] >> 4]
        if kbps:
            info.update(kbps=kbps, seconds=round(len(data) * 8 / (kbps * 1000), 1))
    return info


def audio_files(archive):
    """(path, folder, ext, sha256) of each distinct .wav / .mp3 in the archive."""
    seen = set()
    for root, _, files in os.walk(archive):
        if SKIP.search(root):
            continue
        for fn in sorted(files):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in ('.wav', '.mp3'):
                continue
            p = os.path.join(root, fn)
            h = sha(p)
            if h in seen:
                continue
            seen.add(h)
            yield p, root, ext, h


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('archive', help='the archive view, WBSps.ca/WBSps.env')
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('out', help='where data/audio.csv goes (tools/pipeline)')
    ap.add_argument('--dry-run', action='store_true', help='count the recordings, write nothing')
    a = ap.parse_args()
    ARCHIVE, DB, OUT = a.archive, a.db, a.out
    if a.dry_run:
        n = sum(1 for _ in audio_files(ARCHIVE))
        print(f'{n} distinct audio files would be catalogued (nothing written)')
        return
    con = sqlite3.connect(DB, timeout=60)
    con.executescript('''DROP TABLE IF EXISTS audio;
        CREATE TABLE audio (path TEXT, sha256 TEXT, format TEXT, seconds REAL, rate INTEGER, bits INTEGER, channels INTEGER,
                            kbps INTEGER, title TEXT, artist TEXT, description TEXT, originator TEXT, origination TEXT, folder TEXT);''')
    for p, root, ext, h in audio_files(ARCHIVE):
        i = wav_info(p) if ext == '.wav' else mp3_info(p)
        con.execute('INSERT INTO audio VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)',
                    (os.path.relpath(p, ARCHIVE), h, ext[1:].upper(), i.get('seconds'), i.get('rate'), i.get('bits'), i.get('channels'),
                     i.get('kbps'), i.get('title'), i.get('artist'), i.get('description'), i.get('originator'), i.get('origination'),
                     os.path.relpath(root, ARCHIVE)))
    con.commit()
    os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)
    cur = con.execute('SELECT * FROM audio ORDER BY folder, path')
    with open(os.path.join(OUT, 'data', 'audio.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow([c[0] for c in cur.description])
        w.writerows(cur.fetchall())
    n, secs = con.execute('SELECT COUNT(*), SUM(seconds) FROM audio').fetchone()
    print(f'{n} distinct audio files, {(secs or 0) / 3600:.1f} hours')


if __name__ == '__main__':
    main()
