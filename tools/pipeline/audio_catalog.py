"""Catalogue the archive's audio files: table `audio` and data/audio.csv.

WAV / BWF: duration, sample rate, bit depth, channels, and Broadcast-WAV `bext` description / originator / origination
date when present. MP3: duration estimate from size and bitrate, ID3v1/ID3v2 title / artist when present.

usage: python3 audio_catalog.py ARCHIVE_DIR DB_PATH OUT_DIR
"""
import csv, hashlib, os, re, sqlite3, struct, sys

ARCHIVE, DB, OUT = sys.argv[1:4]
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
    data = open(path, 'rb').read()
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


def main():
    con = sqlite3.connect(DB, timeout=60)
    con.executescript('''DROP TABLE IF EXISTS audio;
        CREATE TABLE audio (path TEXT, sha256 TEXT, format TEXT, seconds REAL, rate INTEGER, bits INTEGER, channels INTEGER,
                            kbps INTEGER, title TEXT, artist TEXT, description TEXT, originator TEXT, origination TEXT, folder TEXT);''')
    seen = set()
    for root, _, files in os.walk(ARCHIVE):
        if SKIP.search(root):
            continue
        for fn in sorted(files):
            ext = os.path.splitext(fn)[1].lower()
            if ext not in ('.wav', '.mp3'):
                continue
            p = os.path.join(root, fn)
            h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
            if h in seen:
                continue
            seen.add(h)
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
