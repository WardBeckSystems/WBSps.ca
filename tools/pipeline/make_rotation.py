"""Which drawings to show turned, and by how much: the rotation audit's clear verdicts, plus your corrections.

In:  table rotation_audit (audit_rotation.py) — only "rotate 90 / 180 / 270" verdicts, never "unsure";
     data/rotation_overrides.json — {"<2026 path>": 0 | 90 | 180 | 270, …}: your word wins (0 = leave it as it is).
Out: table rotation (dest, rotate, how) for every filed copy, and _catalog/rotation.js
     window.ROTATE = {"<2026 path>": degrees counter-clockwise, …}
Nothing is turned in the files: the pages, the viewer and the thumbnails turn the picture when they show it.

usage: python3 -I make_rotation.py DB_PATH
"""
import json, os, sqlite3, sys

DB = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
OVERRIDES = os.path.join(HERE, 'data', 'rotation_overrides.json')
OUT = os.path.join(os.path.dirname(HERE), '_catalog', 'rotation.js')


def main():
    con = sqlite3.connect(DB, timeout=120)
    con.executescript('DROP TABLE IF EXISTS rotation; CREATE TABLE rotation (dest TEXT PRIMARY KEY, rotate INTEGER, how TEXT);')
    by_sha = {}
    if con.execute("SELECT name FROM sqlite_master WHERE name='rotation_audit'").fetchone():
        by_sha = {h: r for h, r in con.execute("SELECT sha256, rotate FROM rotation_audit WHERE verdict LIKE 'rotate %'")}
    rot = {}
    for dest, h in con.execute('SELECT dest, sha256 FROM files'):
        if h in by_sha:
            rot[dest] = (by_sha[h], 'audit')
    if os.path.exists(OVERRIDES):
        for dest, deg in json.load(open(OVERRIDES, encoding='utf-8')).items():
            rot[dest] = (int(deg) % 360, 'you')
    con.executemany('INSERT INTO rotation VALUES (?,?,?)', [(d, r, how) for d, (r, how) in rot.items()])
    con.commit()
    shown = {d: r for d, (r, _) in rot.items() if r}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('window.ROTATE = ' + json.dumps(shown, separators=(',', ':')) + ';\n')
    print(f'{len(shown)} filed copies shown turned ({sum(1 for _, h in rot.values() if h == "you")} by your corrections)')


if __name__ == '__main__':
    main()
