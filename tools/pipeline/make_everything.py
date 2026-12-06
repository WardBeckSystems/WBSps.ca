"""Archive-wide finder: 2026/everything.html + 2026/_catalog/everything.js — every distinct file in WBSps.env, whether or not
it was filed into 2026/: type, size, folder, original save date, a snippet of its recovered text, codes and years found in it,
and links to the 2026 copy (via viewer.html) and to the original.

usage: python3 make_everything.py DB_PATH ROOT_2026
"""
import hashlib, json, os, re, sqlite3, sys

DB, ROOT = sys.argv[1], os.path.abspath(sys.argv[2])
ARCHIVE = os.path.join(os.path.dirname(ROOT), 'WBSps.env')
HERE = os.path.dirname(os.path.abspath(__file__))
SIDE = ('.meta.json', '.exif.json', '.ocr.json')
CODE = re.compile(r'\b(R?M\d{3,4}[A-Z]{0,3}|POD\d{1,2}[A-Z]?|AMS\d+[-\w]*|D\d{4}[A-Z]?|SA ?14-\d{3})\b')
YEAR = re.compile(r'\b(19[6-9]\d|20[0-2]\d)\b')


def main():
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    text = {}
    for h, t in con.execute('SELECT d.sha256, group_concat(p.text, " ") FROM documents d JOIN pages p ON p.doc_id = d.id GROUP BY d.sha256'):
        text[h] = re.sub(r'\s+', ' ', t or '').strip()
    for h, t in con.execute('SELECT sha256, text FROM tb_ocr'):
        text.setdefault(h, re.sub(r'\s+', ' ', t or '').strip())
    for o, png in con.execute('SELECT c.orig_sha, c.png_sha FROM converted c') if con.execute(
            "SELECT name FROM sqlite_master WHERE name='converted'").fetchone() else []:
        if png in text:
            text.setdefault(o, text[png])
    secs = {}   # make_sections.py: which manual sections each file holds
    if con.execute("SELECT name FROM sqlite_master WHERE name='sections'").fetchone():
        for h, k in con.execute('SELECT DISTINCT sha256, kind FROM sections ORDER BY kind'):
            secs.setdefault(h, []).append(k)
    copy = {}
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        copy.setdefault(h, d)
    if con.execute("SELECT name FROM sqlite_master WHERE name='originals'").fetchone():   # its home in 2026 (archive_store.py)
        for h, home in con.execute('SELECT sha256, home FROM originals'):
            copy.setdefault(h, home)
    mtime = {h: m[:10] for h, m in con.execute('SELECT sha256, MIN(mtime) FROM file_mtimes GROUP BY sha256')}
    rows, seen = [], set()
    for root, _, files in os.walk(ARCHIVE):
        for fn in files:
            if fn.endswith(SIDE) or fn == 'Thumbs.db':
                continue
            p = os.path.join(root, fn)
            try:
                size = os.path.getsize(p)
                h = hashlib.sha256(open(p, 'rb').read()).hexdigest() if size < 400_000_000 else f'big:{p}'
            except OSError:
                continue
            if h in seen:
                continue
            seen.add(h)
            rel = os.path.relpath(p, ARCHIVE)
            t = text.get(h, '')
            blob = fn + ' ' + t[:4000]
            rows.append({'n': fn, 'f': os.path.dirname(rel), 'e': os.path.splitext(fn)[1].lower().lstrip('.'), 's': size,
                         'd': mtime.get(h, ''), 'c': sorted(set(CODE.findall(blob)))[:12],
                         'y': sorted(set(YEAR.findall(blob)))[:8], 't': t[:360], 'k': copy.get(h, ''), 'o': rel, 'x': secs.get(h, [])})
    rows.sort(key=lambda r: (r['f'], r['n']))
    os.makedirs(os.path.join(ROOT, '_catalog'), exist_ok=True)
    with open(os.path.join(ROOT, '_catalog', 'everything.js'), 'w', encoding='utf-8') as f:
        f.write('window.EVERYTHING = ' + json.dumps(rows, ensure_ascii=False, separators=(',', ':')) + ';\n')
    page = open(os.path.join(HERE, 'everything_template.html'), encoding='utf-8').read()
    with open(os.path.join(ROOT, 'everything.html'), 'w', encoding='utf-8') as f:
        f.write(page)
    with_text = sum(1 for r in rows if r['t'])
    print(f'everything.html: {len(rows)} distinct files, {with_text} with text, {sum(1 for r in rows if r["k"])} filed in 2026')


if __name__ == '__main__':
    main()
