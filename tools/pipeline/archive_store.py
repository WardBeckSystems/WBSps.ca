#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Keep 2026/ the master copy of the archive, with WBSps.env only a drop folder that is empty between runs.

Every original file the archive ever held keeps its archive path (the key the database, the Drive links and the notes
use) and one home in 2026/: the copy build.py filed, the same bytes filed elsewhere, or, for what the filing rules do
not place, a sorted folder (Engineering/H drive, WEBSITE HISTORY, DOCUMENTS/Members, _inbox, _private ...). The table
`originals` (src relative to WBSps.env, sha256, size, home relative to 2026/, how) records it, and sidecars
(.meta.json, .exif.json, .ocr.json, .md beside an original) are kept in 2026/_sidecars/<archive path>. Four commands:
  view    lay the archive out in WBSps.env again as hard links to the homes (no disk space), so every stage of
          run_all.sh reads it as before; files already there (new material) are left alone.
  settle  every file in WBSps.env gets a home: new material is sorted in, filed copies become the home, a home a
          rebuild removed is linked again. Stops (exit 1) if any original is left without a home.
  clear   empty WBSps.env: only files whose bytes are safe in their home are removed; anything else stops it.
  check   every original's home exists with its size (with --hash, also its SHA-256).
ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root), ENV is WBSps.ca/WBSps.env, DB is
tools/pipeline/wbs_timeline.db (a link to 2026/timelines/wbs_timeline.db). 2026/Modules/<CAT>/<M> are links into the
module repos in Github.WardBeckSystems/, so a home there is inside the module's repo.

Reads:   ENV (the drop folder), ROOT (2026/), DB tables originals and files
Writes:  view: hard links in ENV; settle: new homes in ROOT, ROOT/_sidecars, table originals, 2026/timelines/data/originals.csv;
         clear: deletes files (and empty folders) from ENV; check: nothing
Status:  active (run_all.sh: view first, settle twice, check, clear last)
Rerun:   yes, idempotent; view and settle never overwrite a home, clear removes only what is safe elsewhere
Needs:   standard library only

Usage:
    python3 tools/pipeline/archive_store.py --help
    python3 tools/pipeline/archive_store.py settle ENV ROOT DB --dry-run   # what it would sort in, nothing written
    python3 tools/pipeline/archive_store.py check ENV ROOT DB --hash       # every home there, bytes compared

Tutorial:
    1. run_all.sh calls it; by hand use the same three paths: WBSps.ca/WBSps.env, WBSps.ca/2026, tools/pipeline/wbs_timeline.db.
    2. To add new material, drop it in WBSps.env and run run_all.sh; settle sorts what build.py did not file into _inbox/ etc.
    3. Before trusting a clear, run "check" (add --hash after a disk move): it must report "problems: none".
    4. If settle or clear stops, read the files it lists, give them a home (or fix the rule in RULES/PRIVATE), run again.
    5. data/originals.csv is the readable list of every original and where it lives.

Related: tools/pipeline/run_all.sh, tools/pipeline/build.py, tools/pipeline/make_everything.py
"""
import argparse, collections, csv, hashlib, os, re, shutil, sqlite3, sys

ENV = ROOT = DB = ''   # set by main() from the command line
DRY = HASH = False
SIDE = re.compile(r'\.(meta|exif|ocr)\.json$|\.md$')
JUNK = {'Thumbs.db', '.DS_Store', 'desktop.ini', '.ftpquota'}
OUT_OF_ARCHIVE = ('wbsPS-NOT UPLOADED/Microcom software/',)   # its own project now: WBSps.ca/microcom
SIDECARS = '_sidecars'

# where the filing rules' leftovers go, first match wins: (archive path pattern, folder in 2026/)
PRIVATE = [r'^wbsPS-NOT UPLOADED/Broadcaster magazine/', r'^wbsPS-NOT UPLOADED/ward-beck \.html$',
           r'^wbsPS-NOT UPLOADED/knit dwgs psd\.zip$', r'^WBSps Engineering from H drive[^/]*/(?:WBSps Engineering from H drive/)?DO NOT UPLOAD',
           r'^wbsps - website ARCHIVE/FORUM/', r'(?i)/forum/', r'(?i)\.sql(\.gz)?$', r'(?i)config[^/]*\.php$|/conf/|Settings(_bak)?\.php$',
           r'^doners\.xlsx$', r'Archive adding', r'\.(eml|msg)$']   # the old site's forum, database dump and configs: members and passwords
RULES = [
    (r'^WBSps Engineering from H drive(?:-[^/]+/WBSps Engineering from H drive)?/(?:WBSps - )?([^/]+)/(.*)$', r'Engineering/H drive/\1/\2'),
    (r'^WBSps Engineering from H drive(?:-[^/]+/WBSps Engineering from H drive)?/([^/]+)$', r'Engineering/H drive/\1'),
    (r'^wbsps - website ARCHIVE/(.*)$', r'WEBSITE HISTORY/\1'),
    (r'^PUBLIC/Members/(.*)$', r'DOCUMENTS/Members/\1'),
    (r'^WBS - AES67 recording session/(.*)$', r'Products/RAVENNA AES67/AES67 recording session/\1'),
    (r'^WARREN MARCH 20 2012/(.*)$', r'DOCUMENTS/WARREN MARCH 20 2012/\1'),
    (r'^(.*)$', r'_inbox/\1'),   # the rest waits for you: PUBLIC/RECENT SCANS, unplaced photos and documents, loose files
]


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def same_bytes(a, b):
    with open(a, 'rb') as fa, open(b, 'rb') as fb:
        return fa.read() == fb.read()


def fallback_home(src):
    if any(re.search(rx, src) for rx in PRIVATE):
        return '_private/' + re.sub(r'^wbsPS-NOT UPLOADED/', '', src)
    for rx, to in RULES:
        if re.match(rx, src):
            return re.sub(rx, to, src, count=1)


def free_path(rel, digest):
    """rel, or "name (2).ext" ... when another file already sits there (the same bytes there: that file is the home)."""
    base, ext = os.path.splitext(rel)
    n, cand = 2, rel
    while os.path.exists(os.path.join(ROOT, cand)):
        if sha(os.path.join(ROOT, cand)) == digest:
            return cand, True
        cand, n = f'{base} ({n}){ext}', n + 1
    return cand, False


def link_or_copy(a, b):
    os.makedirs(os.path.dirname(b), exist_ok=True)
    try:
        os.link(a, b)
    except OSError:
        shutil.copy2(a, b)


def env_files():
    for r, ds, fs in os.walk(ENV):
        ds[:] = [d for d in ds if d != '.git']
        rel_root = os.path.relpath(r, ENV).replace(os.sep, '/')
        if any((rel_root + '/').startswith(o) for o in OUT_OF_ARCHIVE):
            ds[:] = []
            continue
        for f in fs:
            yield ('' if rel_root == '.' else rel_root + '/') + f


def open_db():
    con = sqlite3.connect(DB)
    con.execute('CREATE TABLE IF NOT EXISTS originals (src TEXT PRIMARY KEY, sha256 TEXT, size INTEGER, home TEXT, how TEXT)')
    return con


def export(con):
    with open(os.path.join(ROOT, 'timelines', 'data', 'originals.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['src', 'sha256', 'size', 'home', 'how'])
        w.writerows(con.execute('SELECT src, sha256, size, home, how FROM originals ORDER BY src'))


def view():
    con = open_db()
    made = kept = 0
    for src, home in con.execute('SELECT src, home FROM originals'):
        dst, h = os.path.join(ENV, src), os.path.join(ROOT, home)
        if os.path.exists(dst):
            kept += 1
            continue
        if not os.path.exists(h):
            sys.exit(f'view: the home of {src} is missing: {home}  (run "check"; restore it before going on)')
        if not DRY:
            link_or_copy(h, dst)
        made += 1
    side = os.path.join(ROOT, SIDECARS)
    for r, _, fs in os.walk(side):
        for f in fs:
            p = os.path.join(r, f)
            dst = os.path.join(ENV, os.path.relpath(p, side))
            if not os.path.exists(dst) and not DRY:
                link_or_copy(p, dst)
    print(f'view: {made} originals laid out in {ENV}, {kept} already there')


def settle():
    """Give every file in WBSps.env a home in 2026 (moved in when it is new), and every original a home that exists."""
    con = open_db()
    orig = {s: (h, z, home) for s, h, z, home in con.execute('SELECT src, sha256, size, home FROM originals')}
    filed = collections.defaultdict(list)   # archive path -> 2026 copies build.py / make_binders filed
    by_sha = collections.defaultdict(list)
    for dest, src, h in con.execute('SELECT dest, source, sha256 FROM files'):
        filed[src].append(dest)
        if h:
            by_sha[h].append(dest)
    homes_by_sha = {h: home for _, (h, _, home) in orig.items() if os.path.exists(os.path.join(ROOT, home))}
    stats, moved = collections.Counter(), []
    for src in sorted(env_files()):
        p = os.path.join(ENV, src)
        name = os.path.basename(src)
        if SIDE.search(name):   # a sidecar: kept under _sidecars/
            keep = os.path.join(ROOT, SIDECARS, src)
            if not (os.path.exists(keep) and os.path.samefile(keep, p)):
                if os.path.exists(keep) and same_bytes(keep, p):
                    pass
                elif not DRY:
                    os.makedirs(os.path.dirname(keep), exist_ok=True)
                    if os.path.exists(keep):
                        os.remove(keep)
                    os.link(p, keep)
                stats['sidecar'] += 1
            continue
        if name in JUNK:
            stats['junk'] += 1
            continue
        st = os.stat(p)
        old = orig.get(src)
        if old and old[1] == st.st_size:
            h, home = old[0], old[2]
            hp = os.path.join(ROOT, home)
            if os.path.exists(hp) and os.path.samefile(hp, p):
                stats['home ok'] += 1
                continue
        else:
            h, home = sha(p), None
        # where its bytes already are in 2026: a filed copy of this very path, else any filed copy, else a known home
        cands = [d for d in filed.get(src, []) if os.path.exists(os.path.join(ROOT, d))] + \
                [d for d in by_sha.get(h, []) if os.path.exists(os.path.join(ROOT, d))] + \
                ([homes_by_sha[h]] if h in homes_by_sha else [])
        how = None
        for d in cands:
            dp = os.path.join(ROOT, d)
            if os.path.samefile(dp, p) or (os.path.getsize(dp) == st.st_size and sha(dp) == h):
                home, how = d, 'filed copy' if d in filed.get(src, []) or d in by_sha.get(h, []) else 'same bytes'
                break
        if not how:
            target = fallback_home(src)
            if home and os.path.exists(os.path.join(ROOT, home)) and sha(os.path.join(ROOT, home)) == h:
                how = 'kept'
            else:
                home, same = free_path(target, h)
                how = 'same bytes' if same else 'sorted in'
                if not same:
                    moved.append((src, home))
                    if not DRY:
                        link_or_copy(p, os.path.join(ROOT, home))   # a link: the view (or the drop folder) still holds it
        homes_by_sha.setdefault(h, home)
        stats[how] += 1
        if not DRY:
            con.execute('INSERT OR REPLACE INTO originals VALUES (?,?,?,?,?)', (src, h, st.st_size, home, how))
    if not DRY:
        con.commit()
        export(con)
    print('settle:', dict(stats))
    for src, home in moved[:20]:
        print('  sorted in:', src, '->', home)
    if len(moved) > 20:
        print(f'  ... and {len(moved) - 20} more (timelines/data/originals.csv)')
    # every original must have a home that exists
    missing = [s for s, home in con.execute('SELECT src, home FROM originals') if not os.path.exists(os.path.join(ROOT, home))]
    if missing and not DRY:
        sys.exit(f'settle: {len(missing)} originals have no home, e.g. {missing[:3]}; WBSps.env is left as it is')


def clear():
    con = open_db()
    orig = {s: (z, home) for s, h, z, home in con.execute('SELECT src, sha256, size, home FROM originals')}
    left, removed = [], 0
    for src in env_files():
        p = os.path.join(ENV, src)
        name = os.path.basename(src)
        if name in JUNK:
            ok = True
        elif SIDE.search(name):
            keep = os.path.join(ROOT, SIDECARS, src)
            ok = os.path.exists(keep) and (os.path.samefile(keep, p) or same_bytes(keep, p))
        else:
            o = orig.get(src)
            hp = o and os.path.join(ROOT, o[1])
            ok = bool(o) and os.path.exists(hp) and (os.path.samefile(hp, p) or
                                                    (os.path.getsize(hp) == os.path.getsize(p) and sha(hp) == sha(p)))
        if ok:
            if not DRY:
                os.remove(p)
            removed += 1
        else:
            left.append(src)
    for r, ds, fs in os.walk(ENV, topdown=False):   # the empty folders
        if r != ENV and not os.listdir(r) and not DRY:
            os.rmdir(r)
    print(f'clear: {removed} files removed from {ENV}; {len(left)} left (no safe home)')
    for s in left[:20]:
        print('  left:', s)
    if left:
        sys.exit(1)


def check():
    con = open_db()
    bad = collections.Counter()
    for src, h, z, home in con.execute('SELECT src, sha256, size, home FROM originals'):
        hp = os.path.join(ROOT, home)
        if not os.path.exists(hp):
            bad['missing'] += 1
            print('missing:', src, '->', home)
        elif os.path.getsize(hp) != z:
            bad['size differs'] += 1
            print('size differs:', src, '->', home)
        elif HASH and sha(hp) != h:
            bad['bytes differ'] += 1
            print('bytes differ:', src, '->', home)
    n = con.execute('SELECT COUNT(*) FROM originals').fetchone()[0]
    print(f'check: {n} originals, problems: {dict(bad) or "none"}')
    if bad:
        sys.exit(1)


def main():
    global ENV, ROOT, DB, DRY, HASH
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('cmd', choices=('view', 'settle', 'clear', 'check'))
    ap.add_argument('env', help='the drop folder, WBSps.ca/WBSps.env')
    ap.add_argument('root', help='the pipeline working tree, WBSps.ca/2026')
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('--dry-run', action='store_true', help='report what would change, write nothing')
    ap.add_argument('--hash', action='store_true', help='check: compare SHA-256 too (slow)')
    a = ap.parse_args()
    ENV, ROOT, DB, DRY, HASH = os.path.abspath(a.env), os.path.abspath(a.root), a.db, a.dry_run, a.hash
    {'view': view, 'settle': settle, 'clear': clear, 'check': check}[a.cmd]()


if __name__ == '__main__':
    main()
