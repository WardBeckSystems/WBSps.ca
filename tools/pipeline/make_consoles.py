"""Console lives: a console's story continues when it is re-homed, into the hands of the users who keep them running.

From console_lives.json (what the archivist knows: WILMA …) and the archive's PUBLIC/Members/<owner>/ folders (user
consoles: one owner per folder; the year comes from the photos' EXIF dates, the models from the file names).
Tables consoles(name, model, owner, kind, note, modules, folders, files: [[archive path, filed copy or ""], …]) and
       console_life(name, seq, year, what, place, source)   (seq orders a console's life; year may be NULL)

usage: python3 make_consoles.py DB_PATH ARCHIVE_DIR
"""
import json, os, re, sqlite3, sys
from collections import Counter

DB, ARCHIVE = sys.argv[1], sys.argv[2]
HERE = os.path.dirname(os.path.abspath(__file__))
MEMBERS = os.path.join('PUBLIC', 'Members')
MODEL = re.compile(r'(?:(?<=WBS)|(?<![A-Za-z0-9]))((?:R?M|L|T|ST|RM)\s?\d{3,4}[A-Z]?|POD\s?\d{1,2}|\d{2}x\d{1,2}(?:x\d)?)(?![0-9])', re.I)


def exif_years(folder):
    ys = Counter()
    for root, _, files in os.walk(folder):
        for fn in files:
            if fn.endswith('.exif.json'):
                try:
                    s = open(os.path.join(root, fn), encoding='utf-8').read()
                except OSError:
                    continue
                m = re.search(r'"(?:DateTimeOriginal|DateTime|CreateDate)"\s*:\s*"(\d{4})', s)
                if m and 1967 <= int(m.group(1)) <= 2026:
                    ys[int(m.group(1))] += 1
    return ys


def archive_files(rels):
    """The photos and documents in these archive folders (archive-relative paths), sidecars left out."""
    out = []
    for rel in rels:
        for root, _, fs in os.walk(os.path.join(ARCHIVE, rel)):
            out += [os.path.relpath(os.path.join(root, fn), ARCHIVE) for fn in sorted(fs)
                    if not fn.endswith('.json') and fn != 'Thumbs.db']
    return sorted(out)


def main():
    con = sqlite3.connect(DB, timeout=120)
    con.executescript('''DROP TABLE IF EXISTS consoles; DROP TABLE IF EXISTS console_life;
        CREATE TABLE consoles (name TEXT PRIMARY KEY, model TEXT, owner TEXT, kind TEXT, note TEXT, modules TEXT, folders TEXT, files TEXT);
        CREATE TABLE console_life (name TEXT, seq INTEGER, year INTEGER, what TEXT, place TEXT, source TEXT);''')
    dest_of = {}
    for dest, src in con.execute('SELECT dest, source FROM files'):
        dest_of.setdefault(src, dest)
    facts = json.load(open(os.path.join(HERE, 'console_lives.json'), encoding='utf-8'))
    claimed = set()
    for c in facts.get('consoles', []):
        files = [[p, dest_of.get(p, '')] for p in archive_files([f for f in c.get('folders', []) if 'Members' in f])
                 + sorted(s for s in dest_of if any(m.lower() in s.lower() for m in c.get('match', [])))]
        files = list({p: [p, d] for p, d in files}.values())
        claimed |= {f for f in c.get('folders', []) if 'Members' in f}
        con.execute('INSERT INTO consoles VALUES (?,?,?,?,?,?,?,?)',
                    (c['name'], c.get('model', ''), c.get('owner', ''), c.get('kind', ''), c.get('note', ''),
                     json.dumps(c.get('modules', [])), json.dumps(c.get('folders', [])), json.dumps(files)))
        for i, ev in enumerate(c.get('life', [])):
            con.execute('INSERT INTO console_life VALUES (?,?,?,?,?,?)',
                        (c['name'], i, ev.get('year'), ev.get('what', ''), ev.get('where', ''), ev.get('source', '')))
    # user consoles: every member folder that is not already a curated console's
    root = os.path.join(ARCHIVE, MEMBERS)
    for owner in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        folder = os.path.join(root, owner)
        rel = os.path.join(MEMBERS, owner)
        if not os.path.isdir(folder) or rel in claimed:
            continue
        files = [[p, dest_of.get(p, '')] for p in archive_files([rel])]
        names = [fn for _, _, fs in os.walk(folder) for fn in fs if not fn.endswith('.json') and fn != 'Thumbs.db']
        if not names:
            continue
        models = Counter(re.sub(r'\s', '', m.group(1)).upper() for n in names for m in MODEL.finditer(n))
        ys = exif_years(folder)
        name = f"{owner}'s console" if not owner.lower().endswith('console') else owner
        con.execute('INSERT INTO consoles VALUES (?,?,?,?,?,?,?,?)',
                    (name, ', '.join(m for m, _ in models.most_common(4)), owner, 'user console', '',
                     json.dumps([m for m, _ in models.most_common(12) if re.match(r'R?M\d', m)]), json.dumps([rel]), json.dumps(files)))
        seq = 0
        con.execute('INSERT INTO console_life VALUES (?,?,?,?,?,?)', (name, seq, None, 'Built by Ward-Beck Systems', '', ''))
        if ys:
            seq += 1
            first = min(ys)
            con.execute('INSERT INTO console_life VALUES (?,?,?,?,?,?)',
                        (name, seq, first, f're-homed: with {owner}' if not owner.lower().endswith('console') else 're-homed: photographed in use', '',
                         f'{sum(ys.values())} photos in Members/{owner}, the first taken {first}'))
        # dated sub-folders tell their own story (APK: Take down - May 9 - 2003, The move - May 14, the setup - May 19)
        for sub in sorted(os.listdir(folder)):
            m = re.search(r'(19[6-9]\d|20[0-2]\d)', sub)
            if os.path.isdir(os.path.join(folder, sub)) and m:
                seq += 1
                con.execute('INSERT INTO console_life VALUES (?,?,?,?,?,?)',
                            (name, seq, int(m.group(1)), re.sub(r'[_]+', ' ', sub).strip(' -'), '', f'Members/{owner}/{sub}'))
    con.commit()
    n, l = con.execute('SELECT COUNT(*), (SELECT COUNT(*) FROM console_life) FROM consoles').fetchone()
    print(f'{n} console lives ({l} events)')


if __name__ == '__main__':
    main()
