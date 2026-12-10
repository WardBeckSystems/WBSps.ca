#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Console lives: carry a console's story on after it is re-homed, into the hands of the users who keep it running.

Two sources. console_lives.json holds what the archivist knows (WILMA ...): each console's model, owner, note,
modules, archive folders, name matches and its life as dated events; its files are the Members folders it names plus
every archive file whose path matches. Then every archive folder PUBLIC/Members/<owner>/ not already claimed is a user
console: one owner per folder, the models from the file names, a "re-homed" event dated by the earliest photo's
EXIF year (from the .exif.json sidecars), and an event for each sub-folder with a year in its name ("Take down - May 9
- 2003", "The move ..."). Each file is paired with its filed copy in 2026 where there is one.

Reads:   tools/pipeline/console_lives.json; ARCHIVE_DIR/PUBLIC/Members/** (names and .exif.json sidecars); DB table files
Writes:  DB tables consoles(name, model, owner, kind, note, modules, folders, files) and
         console_life(name, seq, year, what, place, source) (both dropped and made again)
Status:  active (run_all.sh); make_wiki.py and make_timeline.py read the tables
Rerun:   safe: both tables are rebuilt from scratch
Needs:   standard library only

DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder
archive_store.py view lays out during run_all.sh (empty or missing between runs: then only console_lives.json counts).

Usage:
    python3 tools/pipeline/make_consoles.py --help
    python3 tools/pipeline/make_consoles.py tools/pipeline/wbs_timeline.db WBSps.env   # rebuild consoles, console_life

Tutorial:
    1. To tell a console's story, add or edit its entry in tools/pipeline/console_lives.json (name, model, owner,
       folders, match, life: [{year, what, where, source}]).
    2. Run it inside a run_all.sh run (WBSps.env laid out); read the count of console lives and events.
    3. After make_wiki.py and make_timeline.py, check the console's page and its lifeline on the timeline.

Related: tools/pipeline/console_lives.json, tools/pipeline/make_wiki.py, tools/pipeline/make_timeline.py,
         tools/pipeline/make_dates_infer.py, tools/pipeline/run_all.sh
"""
import argparse
import json
import os
import re
import sqlite3
from collections import Counter

ARCHIVE = ''   # set by main(): the archive drop folder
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
    global ARCHIVE
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('archive', help='the archive drop folder (WBSps.ca/WBSps.env), holding PUBLIC/Members/')
    a = ap.parse_args()
    ARCHIVE = a.archive
    con = sqlite3.connect(a.db, timeout=120)
    con.executescript('''DROP TABLE IF EXISTS consoles; DROP TABLE IF EXISTS console_life;
        CREATE TABLE consoles (name TEXT PRIMARY KEY, model TEXT, owner TEXT, kind TEXT, note TEXT, modules TEXT, folders TEXT, files TEXT);
        CREATE TABLE console_life (name TEXT, seq INTEGER, year INTEGER, what TEXT, place TEXT, source TEXT);''')
    dest_of = {}
    for dest, src in con.execute('SELECT dest, source FROM files'):
        dest_of.setdefault(src, dest)
    with open(os.path.join(HERE, 'console_lives.json'), encoding='utf-8') as f:
        facts = json.load(f)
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
