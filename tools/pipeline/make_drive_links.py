#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Find the Google Drive copy of every archive file, so the site can show a file from Drive when it is not on the site.

The Drive listing (data/drive_listing.csv, the "files" tab of the sheet drive/drive_listing.gs writes in Google Apps
Script: path, name, id, resource_key, size, md5, mime, modified) is matched to every file in the archive, strongest
first: the MD5 of the archive file (byte for byte; computed once and cached in table file_md5 by size and mtime),
then the same folder path and name (the Drive folder may sit at the archive root or a level inside it), then the same
name and size when only one Drive file has them. The Drive's PUBLIC/ folder is shared with anyone who has the link,
so those copies show for every visitor; a file with a public and a private copy uses the public one. The map is keyed
by the filed 2026 path and by "../WBSps.env/<archive path>", and also split into 256 small slices (FNV-1a of the key,
low byte, as drive_lookup.js computes it) so a page fetches only the slice it needs, when an image needs it.

Reads:   tools/pipeline/data/drive_listing.csv; every file under ARCHIVE_DIR (hashed); DB tables files, file_md5
Writes:  DB tables file_md5 (cache, added to) and drive_links (dropped and made again); ROOT/_catalog/drive.js
         (window.DRIVE = {...}), ROOT/_catalog/drive/xx.json (the 256 slices, the folder emptied first) and
         ROOT/_catalog/drive_lookup.js (a copy of tools/pipeline/drive_lookup.js)
         Root mode (--site, --check): no hashing; SITE/_catalog/drive/xx.json (merged into the live slices, each file
         also under its path now: tools/where_now.py) and SITE/_catalog/drive_lookup.js, through make_site.publish
Status:  active (run_all.sh, when data/drive_listing.csv exists; root mode after it)
Rerun:   safe: the table and the files are rebuilt; only new or changed archive files are hashed again
Needs:   standard library only; a fresh drive_listing.csv downloaded by hand from the Apps Script sheet

DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder
archive_store.py view lays out during run_all.sh (empty or missing between runs). ROOT is the archive working tree
that gets _catalog/: by default WBSps.ca/2026 (tools/pipeline/../../2026, the same root run_all.sh uses). Until
2026-12-06 it was the folder above this script's own (2026/timelines/..); after the move to tools/pipeline that
would have been tools/, so --root now names it.

Usage:
    python3 tools/pipeline/make_drive_links.py --help
    python3 tools/pipeline/make_drive_links.py tools/pipeline/wbs_timeline.db WBSps.env             # ROOT: 2026
    python3 tools/pipeline/make_drive_links.py tools/pipeline/wbs_timeline.db WBSps.env --root 2026
    python3 tools/pipeline/make_drive_links.py tools/pipeline/wbs_timeline.db --site     # root mode: the site's slices
    python3 tools/pipeline/make_drive_links.py tools/pipeline/wbs_timeline.db --check    # exit 1 on drift

Tutorial:
    1. In Google Apps Script run drive/drive_listing.gs over the archive's Drive folder; download its "files" tab
       as CSV to tools/pipeline/data/drive_listing.csv.
    2. Run it inside a run_all.sh run (WBSps.env laid out). The first run hashes every file (it prints every 500).
    3. Read the last line: how many matched, by MD5 / path / name and size, how many public.
    4. Open a picture that is not on the website in viewer.html: it should load from Drive.

Related: tools/pipeline/drive_lookup.js, tools/pipeline/drive/drive_listing.gs, tools/make_module_readmes.py,
         tools/pipeline/trace_drawings.py (same 256-slice hash), tools/pipeline/run_all.sh
"""
import argparse
import csv
import hashlib
import json
import os
import sqlite3
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
LISTING = os.path.join(HERE, 'data', 'drive_listing.csv')
ROOT_2026 = os.path.normpath(os.path.join(HERE, '..', '..', '2026'))   # the archive working tree (as run_all.sh)
OUT_JS = os.path.join(ROOT_2026, '_catalog', 'drive.js')   # main() follows --root
SITE = os.path.normpath(os.path.join(HERE, '..', '..', 'WBSps.ca'))   # the site root (root mode)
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


def site_lookup(db):
    """The Drive map as the site serves it, from the drive_links table (no hashing): {path: [id, key(, 1 = public)]}
    under every name a page may ask by: its 2026 path, its archive path (../WBSps.env/...) and its path now in the repos
    (tools/where_now.py: what the wiki's data-f holds since the root mode)."""
    sys.path.insert(0, os.path.join(HERE, '..'))
    import where_now
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    js = {}
    for src, d, i, key, pub in con.execute('SELECT source, dest, id, resource_key, public FROM drive_links ORDER BY source, dest'):
        v = [i, key, 1] if pub else [i, key]
        if d:
            js[d] = v
            q = where_now.where(d)
            if q:
                js.setdefault(q, v)
        js['../WBSps.env/' + src] = v
    return js


def site_main(a):
    """Root mode: _catalog/drive/xx.json and _catalog/drive_lookup.js at the site root, through the publishing gate
    (no Drive IDs of private or banned files). The slices there are merged into (paths older pages ask by stay; the
    database's paths win); a file that is not a slice is removed. --check: exit 1 on drift."""
    from collections import Counter
    import make_site
    make_site.configure(ROOT_2026, a.site)
    js = site_lookup(a.db)
    shards = defaultdict(dict)
    d = os.path.join(a.site, '_catalog', 'drive')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:   # merged: paths older pages still ask by are kept
        try:
            with open(os.path.join(d, f), encoding='utf-8') as fh:
                shards[f[:-5]].update(json.load(fh))
        except (OSError, ValueError):
            pass
    for k, v in js.items():
        shards[shard_of(k)][k] = v
    want = {f'_catalog/drive/{sh}.json': json.dumps(m, separators=(',', ':')) for sh, m in shards.items()}
    with open(os.path.join(HERE, 'drive_lookup.js'), encoding='utf-8') as f:
        want['_catalog/drive_lookup.js'] = f.read()
    quiet = a.check or a.dry_run
    states = Counter()
    for rel, text in sorted(want.items()):
        states[make_site.publish(rel, text, out=a.site, dry_run=quiet) or 'not published'] += 1
    stale = [f for f in (os.listdir(d) if os.path.isdir(d) else []) if f'_catalog/drive/{f}' not in want]
    if stale and not quiet:
        for f in stale:
            os.remove(os.path.join(d, f))   # a generated slice, not archive material
    print(f'{len(js)} Drive paths in {len(shards)} slices + drive_lookup.js at {a.site}: '
          + ', '.join(f'{v} {k}' for k, v in sorted(states.items())) + (f', {len(stale)} stale slices' if stale else '')
          + ('; nothing written' if quiet else ''))
    if a.check:
        sys.exit(0 if set(states) <= {'same', 'not published'} and not stale else 1)


def main():
    global OUT_JS
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('archive', nargs='?', help='the archive drop folder (WBSps.ca/WBSps.env, laid out by archive_store.py view)')
    ap.add_argument('--root', default=ROOT_2026, help=f'the tree whose _catalog/ gets drive.js (default {ROOT_2026})')
    ap.add_argument('--site', nargs='?', const=SITE, default=None,
                    help=f'root mode: write the Drive slices at this site root from the drive_links table (default {SITE})')
    ap.add_argument('--check', action='store_true', help='root mode: write nothing; exit 1 when a slice differs')
    ap.add_argument('--dry-run', action='store_true', help='root mode: say what would change; write nothing')
    a = ap.parse_args()
    if a.site or a.check or a.dry_run:
        a.site = a.site or SITE
        return site_main(a)
    if not a.archive:
        ap.error('the archive folder is needed (or --site for the root mode)')
    DB, ARCHIVE = a.db, os.path.abspath(a.archive)
    OUT_JS = os.path.join(os.path.abspath(a.root), '_catalog', 'drive.js')
    if not os.path.exists(LISTING):
        sys.exit(f'no {LISTING}: run drive/drive_listing.gs in Google Apps Script and download its "files" tab as CSV')
    con = sqlite3.connect(DB, timeout=120)
    con.execute('CREATE TABLE IF NOT EXISTS file_md5 (source TEXT PRIMARY KEY, size INTEGER, mtime REAL, md5 TEXT)')
    cached = {s: (z, t, m) for s, z, t, m in con.execute('SELECT source, size, mtime, md5 FROM file_md5')}
    with open(LISTING, encoding='utf-8') as f:
        drive = list(csv.DictReader(f))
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
    with open(os.path.join(HERE, 'drive_lookup.js'), encoding='utf-8') as src, \
            open(os.path.join(os.path.dirname(OUT_JS), 'drive_lookup.js'), 'w', encoding='utf-8') as f:
        f.write(src.read())
    hows = defaultdict(int)
    for *_, how, pub in links:
        hows[how] += 1
    print(f'{sum(1 for l in links if l[4])} of them public; {len(links)} archive files matched on the Drive ({", ".join(f"{v} by {k}" for k, v in hows.items())}) '
          f'of {len(drive)} listed; {OUT_JS}')


if __name__ == '__main__':
    main()
