#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Make the archive pipeline follow moved module files: every path that named a moved file names its new place.

The pipeline still thinks in 2026-relative module paths (Modules/<CAT>/<M>/...; 2026/Modules is a folder of links
into the module clones, tools/modules_home.py). Given a list of moves (old <TAB> new, both 2026-relative), it
rewrites, as whole file names only (raw, or URL-encoded with %20 / quote()):
  the timeline database   every text column of every table that holds a "Modules/" path
  2026/_catalog/drive and 2026/_catalog/traces   the 256-slice maps keyed by path, re-sharded (FNV-1a, as
                          make_drive_links.py / drive_lookup.js)
  every .md .html .js .json .csv .svg .txt file under 2026/ (the pipeline's working tree; links are not followed,
                          so the clones themselves are not touched)
The site's own pages at the WBSps.ca root link the clones by their WBSps.ca/Github.WardBeckSystems/ paths: those are
fixed by tools/relink_media.py, not here.

Reads:   tools/module_moves.tsv (tools/sort_module_folders.py) or the --moves file (e.g. tools/module_category_moves.tsv
         from tools/recategorize_modules.py); tools/pipeline/wbs_timeline.db (-> 2026/timelines/); 2026/
Writes:  the database rows, 2026/_catalog/drive/*.json and traces/*.json, the text files under 2026/ (in place)
Status:  active (pipeline follow-up of tools/sort_module_folders.py and tools/recategorize_modules.py; first run
         2026-11-25, the module files sorted into kind folders)
Rerun:   yes; a path already moved no longer matches an old name. --dry-run counts without writing
Needs:   standard library only (sqlite3)

Usage:
    python3 tools/apply_module_moves.py --help
    python3 tools/apply_module_moves.py --dry-run                     # counts per table / map / files, nothing written
    python3 tools/apply_module_moves.py                               # database, catalog maps and 2026 files
    python3 tools/apply_module_moves.py --moves tools/module_category_moves.tsv --db-only

Tutorial:
    1. Run it right after the tool that moved the files and wrote the moves list (sort_module_folders.py,
       recategorize_modules.py), and after tools/modules_home.py has rebuilt the 2026/Modules links.
    2. Stop any pipeline run that writes the database first; then try --dry-run and read the counts.
    3. Run it. The database is changed in place: keep a copy if the counts look surprising.
    4. Then fix the site's links with tools/relink_media.py and check with tools/audit_site.py --only offline.

Related: tools/sort_module_folders.py, tools/recategorize_modules.py, tools/modules_home.py, tools/relink_media.py
"""
import argparse
import json
import os
import sqlite3
from collections import defaultdict
from urllib.parse import quote

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y2026 = os.path.join(ROOT, '2026')   # the pipeline's working tree (untracked), where its paths are relative to
DB = os.path.join(ROOT, 'tools', 'pipeline', 'wbs_timeline.db')   # a link to 2026/timelines/wbs_timeline.db
MOVES = os.path.join(ROOT, 'tools', 'module_moves.tsv')   # set from --moves in main()
DRY = False                                                # set from --dry-run in main()
TEXT_EXT = {'.md', '.html', '.js', '.json', '.csv', '.svg', '.txt'}
SKIP_DIRS = {'.git', 'node_modules', 'venv', 'venv-gpu', '__pycache__', 'extractors', '_packages', 'target', 'thumbs', 'pdfjs'}
DELIM = set('"\'\n\t`|)],;#?&<>') | {'\r'}


def load():
    raw, enc = {}, {}
    with open(MOVES, encoding='utf-8') as fh:
        for line in fh:
            a, b = line.rstrip('\n').split('\t')
            if a != b:
                raw[a] = b
                enc[quote(a, safe='/()')] = quote(b, safe='/()')
                enc[quote(a, safe='/')] = quote(b, safe='/')
                enc[a.replace(' ', '%20')] = b.replace(' ', '%20')
    return raw, enc


def remap(s, maps):
    """Replace every whole module path in s (raw or encoded) by its new path."""
    if 'Modules/' not in s:
        return s
    out, i = [], 0
    while True:
        j = s.find('Modules/', i)
        if j < 0:
            out.append(s[i:])
            break
        out.append(s[i:j])
        best = None
        # candidate ends: every delimiter (and the string end) within 400 characters; the first exact hit wins
        k = j + 8
        lim = min(len(s), j + 400)
        while k <= lim:
            if k == len(s) or s[k] in DELIM:
                cand = s[j:k]
                for m in maps:
                    if cand in m:
                        best = (k, m[cand])
                        break
                if best:
                    break
            k += 1
        if best:
            out.append(best[1])
            i = best[0]
        else:
            out.append('Modules/')
            i = j + 8
    return ''.join(out)


def fix_db(raw, enc):
    con = sqlite3.connect(DB)
    n = 0
    for (t,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        cols = [r[1] for r in con.execute(f'PRAGMA table_info("{t}")') if (r[2] or '').upper() in ('TEXT', '')]
        for c in cols:
            rows = con.execute(f'SELECT rowid, "{c}" FROM "{t}" WHERE typeof("{c}")=\'text\' AND "{c}" LIKE \'%Modules/%\'').fetchall()
            ch = []
            for rid, v in rows:
                w = remap(v, (raw, enc))
                if w != v:
                    ch.append((w, rid))
            if ch:
                print(f'  db {t}.{c}: {len(ch)} rows')
                n += len(ch)
                if not DRY:
                    try:
                        con.executemany(f'UPDATE "{t}" SET "{c}"=? WHERE rowid=?', ch)
                    except sqlite3.IntegrityError:   # a primary key: one row at a time, keep the first
                        for w, rid in ch:
                            con.execute(f'UPDATE OR IGNORE "{t}" SET "{c}"=? WHERE rowid=?', (w, rid))
    if not DRY:
        con.commit()
    con.close()
    print(f'database: {n} values')


def fix_drive(which='drive'):
    """_catalog/drive/ and _catalog/traces/: maps keyed by 2026 path (traces also "<path>#p3"), in 256 slices by key."""
    d = os.path.join(Y2026, '_catalog', which)
    if not os.path.isdir(d):
        return
    raw, _ = load()
    m = {}
    for f in os.listdir(d):
        if f.endswith('.json'):
            with open(os.path.join(d, f), encoding='utf-8') as fh:
                m.update(json.load(fh))
    moved = 0
    out = {}
    for k, v in m.items():
        base, sep, frag = k.partition('#')
        nk = raw.get(base, base) + sep + frag
        moved += nk != k
        out[nk] = v
    print(f'{which} map: {moved} of {len(m)} keys moved')
    if DRY:
        return
    h = lambda key: f'{_fnv(key) & 0xFF:02x}'
    shards = defaultdict(dict)
    for k, v in out.items():
        shards[h(k)][k] = v
    for f in os.listdir(d):
        if f.endswith('.json'):
            os.remove(os.path.join(d, f))
    for s, vals in shards.items():
        with open(os.path.join(d, s + '.json'), 'w', encoding='utf-8') as fh:
            json.dump(vals, fh, ensure_ascii=False, separators=(',', ':'))


def _fnv(key):   # make_drive_links.shard_of / drive_lookup.js
    x = 0x811C9DC5
    for b in key.encode('utf-8'):
        x = ((x ^ b) * 0x01000193) & 0xFFFFFFFF
    return x


def fix_files(raw, enc):
    n = 0
    for top, dirs, names in os.walk(Y2026):
        dirs[:] = [x for x in dirs if x not in SKIP_DIRS and not x.startswith('_old_')]
        if os.path.relpath(top, Y2026).replace(os.sep, '/').startswith(('_catalog/drive', '_catalog/traces')):
            continue
        for name in names:
            if os.path.splitext(name)[1].lower() not in TEXT_EXT:
                continue
            p = os.path.join(top, name)
            try:
                if os.path.getsize(p) > 200_000_000:
                    continue
                with open(p, encoding='utf-8') as fh:
                    t = fh.read()
            except (UnicodeDecodeError, OSError):
                continue
            if 'Modules/' not in t:
                continue
            w = remap(t, (raw, enc))
            if w != t:
                n += 1
                if not DRY:
                    with open(p, 'w', encoding='utf-8') as fh:
                        fh.write(w)
    print(f'pages and catalogs: {n} files')


def main():
    global MOVES, DRY
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--moves', default=MOVES, help='the moves list, old<TAB>new (default: tools/module_moves.tsv)')
    only = ap.add_mutually_exclusive_group()
    only.add_argument('--db-only', action='store_true', help='only the timeline database')
    only.add_argument('--files-only', action='store_true', help='only the catalog maps and the files under 2026/')
    ap.add_argument('--dry-run', '--dry', action='store_true', help='count what would change; nothing written')
    a = ap.parse_args()
    MOVES, DRY = a.moves, a.dry_run
    raw, enc = load()
    print(f'{len(raw)} moves')
    if not a.files_only:
        fix_db(raw, enc)
    if not a.db_only:
        fix_drive('drive')
        fix_drive('traces')
        fix_files(raw, enc)


if __name__ == '__main__':
    main()
