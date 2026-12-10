#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Decide which drawings are shown turned, and by how much, so scans filed on their side are seen upright.

Takes the rotation audit's clear verdicts (audit_rotation.py: "rotate 90 / 180 / 270", never "unsure") for every
filed copy of a file, then lays your corrections from data/rotation_overrides.json over them ({"<2026 path>": 0 | 90 |
180 | 270}; your word wins, 0 = leave it as it is). Nothing is turned in the files themselves: the pages, the viewer
and the thumbnails turn the picture when they show it.

Reads:   DB tables rotation_audit (if present) and files; tools/pipeline/data/rotation_overrides.json (2026/timelines/data)
Writes:  DB table rotation(dest, rotate, how), dropped and rebuilt; ROOT_2026/_catalog/rotation.js
         (window.ROTATE = {"<2026 path>": degrees counter-clockwise}); ROOT_2026 is WBSps.ca/2026 by default
         Root mode (--site, --check): SITE/_catalog/rotation.js from the rotation table (read only), merged into the live
         map, each file also under its path now (tools/where_now.py), through make_site.publish
Status:  active (run_all.sh, after audit_rotation.py)
Rerun:   safe; the table and rotation.js are written fresh each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_rotation.py --help
    python3 tools/pipeline/make_rotation.py --dry-run          # how many copies would be shown turned, nothing written
    python3 tools/pipeline/make_rotation.py [DB_PATH] [--root ROOT_2026]
    python3 tools/pipeline/make_rotation.py --site     # root mode (after a normal run has filled the rotation table)
    python3 tools/pipeline/make_rotation.py --check    # exit 1 on drift

Tutorial:
    1. A drawing shows sideways on the site? Add its 2026 path to data/rotation_overrides.json with the degrees
       counter-clockwise that make it upright (or 0 to stop the audit turning it).
    2. Run this; the line printed says how many copies are shown turned and how many by your corrections.
    3. Then run make_html.py (thumbnails) and make_site.py so the pages pick up the new rotation.js.

Related: tools/pipeline/audit_rotation.py, tools/pipeline/make_html.py, tools/pipeline/make_training.py
"""
import argparse, json, os, re, sqlite3, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
OVERRIDES = os.path.join(HERE, 'data', 'rotation_overrides.json')
SITE = os.path.join(TOP, 'WBSps.ca')   # the site root (root mode)


def site_main(args):
    """Root mode: _catalog/rotation.js at the site root from the rotation table (read only), through the publishing
    gate. The live map is merged into (paths older pages ask by stay; the table's paths win) and every file is also
    named by its path now in the repos (tools/where_now.py), as the wiki's pages and thumbnails ask since the root mode."""
    sys.path.insert(0, os.path.dirname(HERE))
    import where_now, make_site
    con = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True)
    shown = {}
    live = os.path.join(args.site, '_catalog', 'rotation.js')
    if os.path.exists(live):
        m = re.match(r'window\.ROTATE = (.*);\s*$', open(live, encoding='utf-8').read(), re.S)
        shown.update(json.loads(m.group(1)) if m else {})
    for d, r in con.execute('SELECT dest, rotate FROM rotation ORDER BY dest'):
        if r:
            shown[d] = r
            q = where_now.where(d)
            if q:
                shown[q] = r
        else:
            shown.pop(d, None)
    make_site.configure(os.path.join(TOP, '2026'), args.site)
    st = make_site.publish('_catalog/rotation.js', 'window.ROTATE = ' + json.dumps(shown, separators=(',', ':')) + ';\n',
                           out=args.site, dry_run=args.check or args.dry_run)
    print(f'{len(shown)} paths shown turned -> {live} ({st or "not published"})' + ('; nothing written' if args.check or args.dry_run else ''))
    if args.check:
        sys.exit(0 if st in ('same', None) else 1)


def _load(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--root', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count, write nothing')
    ap.add_argument('--site', nargs='?', const=SITE, default=None,
                    help=f'root mode: write _catalog/rotation.js at this site root from the rotation table (default {SITE})')
    ap.add_argument('--check', action='store_true', help='root mode: write nothing; exit 1 when rotation.js differs')
    args = ap.parse_args()
    if args.site or args.check:
        args.site = args.site or SITE
        return site_main(args)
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
