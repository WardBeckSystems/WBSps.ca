"""Match the Google Drive copy of every archive file, so the site can embed it from Drive.

In:  data/drive_listing.csv: the "files" tab of the sheet that drive/drive_listing.gs writes (path, name, id,
     resource_key, size, md5, mime, modified).
Match, strongest first: the MD5 of the archive file (byte for byte; computed once and cached in table file_md5), then the
     same folder path and name, then the same name and size.
Out: table drive_links(source, dest, id, resource_key, how) and _catalog/drive.js
     window.DRIVE = {"<2026 path or ../WBSps.env/archive path>": ["<id>", "<resource key>", 1 if public], …}
Public: the Drive's PUBLIC/ folder is shared with anyone who has the link (checked: its thumbnails load signed out),
     so those copies show for every visitor; a file with a public and a private copy uses the public one.
     which the viewer and the picture grids use for files that are not on the website.

usage: python3 -I make_drive_links.py DB_PATH ARCHIVE_DIR
"""
import csv, hashlib, json, os, sqlite3, sys
from collections import defaultdict

DB, ARCHIVE = sys.argv[1], os.path.abspath(sys.argv[2])
HERE = os.path.dirname(os.path.abspath(__file__))
LISTING = os.path.join(HERE, 'data', 'drive_listing.csv')
OUT_JS = os.path.join(os.path.dirname(HERE), '_catalog', 'drive.js')
SKIP = ('.json', 'Thumbs.db')   # sidecars are not on the Drive


def shard_of(key):
    """Which of the 256 small lookup files a path is in: FNV-1a over its UTF-8 bytes, low byte (drive_lookup.js does the same)."""
    h = 0x811C9DC5
    for b in key.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xFFFFFFFF
    return f'{h & 0xFF:02x}'


def write_shards(js):
    """_catalog/drive/xx.json: the Drive map split so a page fetches only the slice it needs, when an image needs it."""
    shards = defaultdict(dict)
    for k, v in js.items():
        shards[shard_of(k)][k] = v
    d = os.path.join(os.path.dirname(OUT_JS), 'drive')
    os.makedirs(d, exist_ok=True)
    for name in os.listdir(d):
        os.remove(os.path.join(d, name))
    for sh, m in shards.items():
        with open(os.path.join(d, sh + '.json'), 'w', encoding='utf-8') as f:
            json.dump(m, f, separators=(',', ':'))


def is_public(r):
    return r['path'].split('/')[0] == 'PUBLIC'


def md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def main():
    if not os.path.exists(LISTING):
        sys.exit(f'no {LISTING}: run drive/drive_listing.gs in Google Apps Script and download its "files" tab as CSV')
    con = sqlite3.connect(DB, timeout=120)
    con.execute('CREATE TABLE IF NOT EXISTS file_md5 (source TEXT PRIMARY KEY, size INTEGER, mtime REAL, md5 TEXT)')
    cached = {s: (z, t, m) for s, z, t, m in con.execute('SELECT source, size, mtime, md5 FROM file_md5')}
    drive = list(csv.DictReader(open(LISTING, encoding='utf-8')))
    by_md5, by_path, by_name = {}, {}, defaultdict(list)
    drive.sort(key=lambda r: not is_public(r))   # public copies first, so they win every match
    for r in drive:
        if r.get('md5'):
            by_md5.setdefault(r['md5'], r)
        by_path[(r['path'].strip('/') + '/' + r['name']).lower()] = r
        by_name[(r['name'].lower(), str(r.get('size') or ''))].append(r)
    dest_of = defaultdict(list)
    for dest, src in con.execute('SELECT dest, source FROM files'):
        dest_of[src].append(dest)
    links, n_hash = [], 0
    for root, _, fs in os.walk(ARCHIVE):
        for fn in fs:
            if fn.endswith(SKIP):
                continue
            p = os.path.join(root, fn)
            rel = os.path.relpath(p, ARCHIVE).replace(os.sep, '/')
            st = os.stat(p)
            hit, how = None, ''
            if by_md5:
                c = cached.get(rel)
                if c and c[0] == st.st_size and abs(c[1] - st.st_mtime) < 1:
                    m = c[2]
                else:
                    m = md5(p)
                    n_hash += 1
                    con.execute('INSERT OR REPLACE INTO file_md5 VALUES (?,?,?,?)', (rel, st.st_size, st.st_mtime, m))
                    if n_hash % 500 == 0:
                        con.commit()
                        print(f'  {n_hash} archive files hashed', flush=True)
                hit, how = by_md5.get(m), 'md5'
            if not hit:   # the Drive folder may sit at the archive root or one level inside it
                parts = rel.lower().split('/')
                for k in range(len(parts)):
                    hit = by_path.get('/'.join(parts[k:]))
                    if hit:
                        how = 'path'
                        break
            if not hit:
                cands = by_name.get((fn.lower(), str(st.st_size)), [])
                if len(cands) == 1:
                    hit, how = cands[0], 'name and size'
            if hit:
                links.append((rel, hit['id'], hit.get('resource_key', ''), how, is_public(hit)))
    con.executescript('DROP TABLE IF EXISTS drive_links; CREATE TABLE drive_links (source TEXT, dest TEXT, id TEXT, resource_key TEXT, how TEXT, public INTEGER);')
    js = {}
    for rel, i, key, how, pub in links:
        v = [i, key, 1] if pub else [i, key]
        for d in dest_of.get(rel, []) or ['']:
            con.execute('INSERT INTO drive_links VALUES (?,?,?,?,?,?)', (rel, d, i, key, how, int(pub)))
            if d:
                js[d] = v
        js['../WBSps.env/' + rel] = v
    con.commit()
    os.makedirs(os.path.dirname(OUT_JS), exist_ok=True)
    with open(OUT_JS, 'w', encoding='utf-8') as f:
        f.write('window.DRIVE = ' + json.dumps(js, separators=(',', ':')) + ';\n')
    write_shards(js)
    with open(os.path.join(os.path.dirname(OUT_JS), 'drive_lookup.js'), 'w', encoding='utf-8') as f:
        f.write(open(os.path.join(HERE, 'drive_lookup.js'), encoding='utf-8').read())
    hows = defaultdict(int)
    for *_, how, pub in links:
        hows[how] += 1
    print(f'{sum(1 for l in links if l[4])} of them public; {len(links)} archive files matched on the Drive ({", ".join(f"{v} by {k}" for k, v in hows.items())}) '
          f'of {len(drive)} listed; {OUT_JS}')


if __name__ == '__main__':
    main()
