#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Decide which drawings are shown turned, and by how much, so scans filed on their side are seen upright.

Takes the rotation audit's clear verdicts (audit_rotation.py: "rotate 90 / 180 / 270", never "unsure") for every
filed copy of a file, then lays your corrections from data/rotation_overrides.json over them ({"<2026 path>": 0 | 90 |
180 | 270}; your word wins, 0 = leave it as it is). Nothing is turned in the files themselves: the pages, the viewer
and the thumbnails turn the picture when they show it.

Reads:   DB tables rotation_audit (if present) and files; tools/pipeline/data/rotation_overrides.json (2026/timelines/data)
Writes:  DB table rotation(dest, rotate, how), dropped and rebuilt; ROOT_2026/_catalog/rotation.js
         (window.ROTATE = {"<2026 path>": degrees counter-clockwise}); ROOT_2026 is WBSps.ca/2026 by default
Status:  active (run_all.sh, after audit_rotation.py)
Rerun:   safe; the table and rotation.js are written fresh each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_rotation.py --help
    python3 tools/pipeline/make_rotation.py --dry-run          # how many copies would be shown turned, nothing written
    python3 tools/pipeline/make_rotation.py [DB_PATH] [--root ROOT_2026]

Tutorial:
    1. A drawing shows sideways on the site? Add its 2026 path to data/rotation_overrides.json with the degrees
       counter-clockwise that make it upright (or 0 to stop the audit turning it).
    2. Run this; the line printed says how many copies are shown turned and how many by your corrections.
    3. Then run make_html.py (thumbnails) and make_site.py so the pages pick up the new rotation.js.

Related: tools/pipeline/audit_rotation.py, tools/pipeline/make_html.py, tools/pipeline/make_training.py
"""
import argparse, json, os, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
OVERRIDES = os.path.join(HERE, 'data', 'rotation_overrides.json')


def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--root', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count, write nothing')
    args = ap.parse_args()
    # was dirname(HERE)/_catalog when this lived in 2026/timelines; after the move to tools/pipeline it must name 2026
    out = os.path.join(os.path.abspath(args.root), '_catalog', 'rotation.js')
    con = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True) if args.dry_run else sqlite3.connect(args.db, timeout=120)
    by_sha = {}
    if con.execute("SELECT name FROM sqlite_master WHERE name='rotation_audit'").fetchone():
        by_sha = {h: r for h, r in con.execute("SELECT sha256, rotate FROM rotation_audit WHERE verdict LIKE 'rotate %'")}
    rot = {}
    for dest, h in con.execute('SELECT dest, sha256 FROM files'):
        if h in by_sha:
            rot[dest] = (by_sha[h], 'audit')
    if os.path.exists(OVERRIDES):
        for dest, deg in _load(OVERRIDES).items():
            rot[dest] = (int(deg) % 360, 'you')
    if args.dry_run:
        print(f'dry run: {sum(1 for r, _ in rot.values() if r)} filed copies would be shown turned '
              f'({sum(1 for _, h in rot.values() if h == "you")} by your corrections); nothing written')
        return
    con.executescript('DROP TABLE IF EXISTS rotation; CREATE TABLE rotation (dest TEXT PRIMARY KEY, rotate INTEGER, how TEXT);')
    con.executemany('INSERT INTO rotation VALUES (?,?,?)', [(d, r, how) for d, (r, how) in rot.items()])
    con.commit()
    shown = {d: r for d, (r, _) in rot.items() if r}
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, 'w', encoding='utf-8') as f:
        f.write('window.ROTATE = ' + json.dumps(shown, separators=(',', ':')) + ';\n')
    print(f'{len(shown)} filed copies shown turned ({sum(1 for _, h in rot.values() if h == "you")} by your corrections)')


if __name__ == '__main__':
    main()
