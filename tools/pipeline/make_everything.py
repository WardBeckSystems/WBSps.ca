#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""An archive-wide finder: one page listing every distinct file in the archive, whether or not it was filed in 2026/.

Walks the archive (sidecars and Thumbs.db left out), hashes each file (SHA-256; files over 400 MB are keyed by path)
and keeps each distinct file once. Each row: name, folder, type, size, the original save date (file_mtimes), a
snippet of its recovered text (text layer, OCR, title-block OCR, or the text of its converted PNG), the model codes
and years found in its name and text, the manual sections it holds (make_sections.py), and links to its 2026 copy
(via viewer.html; or its home from archive_store.py) and to the original. The page itself is a fixed template that
loads the data file.

Root mode (2026-12-06): both files are written in place at the site root (the WBSps.ca repo) through the publishing
gate (make_site.publish: the records of private and banned files left out, texts scrubbed), the page with the chrome
page_chrome.py gives it. When the archive drop folder is missing or empty (between runs) the data file is left as it
is: a finder with no records would drop every one.

Reads:   every file under ARCHIVE (hashed); DB tables documents, pages, tb_ocr, converted, sections, files, originals,
         file_mtimes (opened read-only); tools/pipeline/everything_template.html; the gate's ban list
Writes:  SITE/_catalog/everything.js (window.EVERYTHING = [...]) and SITE/everything.html, each only when it changed
         (SITE: the WBSps.ca repo root); nothing with --dry-run or --check
Status:  active (run_all.sh); root mode since 2026-12-06
Rerun:   safe: both files are rewritten every run; the database is not changed
Needs:   standard library only

DB is the timeline database (tools/pipeline/wbs_timeline.db). ROOT is the archive working tree, WBSps.ca/2026
(run_all.sh: tools/pipeline/../../2026). The archive read is the folder WBSps.env beside ROOT (WBSps.ca/WBSps.env),
the drop folder archive_store.py view lays out during run_all.sh: run between runs, it finds nothing.

Usage:
    python3 tools/pipeline/make_everything.py --help
    python3 tools/pipeline/make_everything.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # count, nothing written
    python3 tools/pipeline/make_everything.py tools/pipeline/wbs_timeline.db 2026 --check     # exit 1 when a file would change
    python3 tools/pipeline/make_everything.py tools/pipeline/wbs_timeline.db 2026             # write the finder at the root

Tutorial:
    1. Run it inside a run_all.sh run, after the OCR and archive_store.py (WBSps.env laid out).
    2. Read the counts: distinct files, how many with text, how many filed in 2026, and the records published now
       against before. 0 files means WBSps.env is empty: the data file is then left alone.
    3. Open everything.html at the root and search for a model number; commit both files with explicit paths.

Related: tools/pipeline/everything_template.html, tools/pipeline/archive_store.py, tools/pipeline/make_sections.py,
         tools/pipeline/make_site.py, tools/pipeline/page_chrome.py, tools/pipeline/run_all.sh
"""
import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SIDE = ('.meta.json', '.exif.json', '.ocr.json')
CODE = re.compile(r'\b(R?M\d{3,4}[A-Z]{0,3}|POD\d{1,2}[A-Z]?|AMS\d+[-\w]*|D\d{4}[A-Z]?|SA ?14-\d{3})\b')
YEAR = re.compile(r'\b(19[6-9]\d|20[0-2]\d)\b')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('root', help='the archive working tree (WBSps.ca/2026); the archive is WBSps.env beside it')
    ap.add_argument('--site', default=os.path.dirname(os.path.dirname(HERE)), help='the site root written (default: the WBSps.ca repo)')
    ap.add_argument('--dry-run', action='store_true', help='count the distinct files, write nothing')
    ap.add_argument('--check', action='store_true', help='write nothing; exit 1 when a file differs from what this would write')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    ARCHIVE = os.path.join(os.path.dirname(ROOT), 'WBSps.env')
    con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True)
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
                if size < 400_000_000:
                    with open(p, 'rb') as fh:
                        h = hashlib.sha256(fh.read()).hexdigest()
                else:
                    h = f'big:{p}'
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
    sys.path.insert(0, HERE)
    import make_site, page_chrome   # the publishing gate and the shared page chrome
    make_site.configure(ROOT, a.site)
    quiet = a.dry_run or a.check
    with open(os.path.join(HERE, 'everything_template.html'), encoding='utf-8') as f:
        states = {'everything.html': make_site.publish('everything.html', page_chrome.stamp(f.read(), 'everything.html'),
                                                       dry_run=quiet)}
    data = os.path.join(a.site, '_catalog', 'everything.js')
    before = _count(data)
    if rows:
        states['_catalog/everything.js'] = make_site.publish(
            '_catalog/everything.js', 'window.EVERYTHING = ' + json.dumps(rows, ensure_ascii=False, separators=(',', ':')) + ';\n',
            dry_run=quiet)
    with_text = sum(1 for r in rows if r['t'])
    print(f'everything: {len(rows)} distinct files, {with_text} with text, {sum(1 for r in rows if r["k"])} filed in 2026; '
          + ('; '.join(f'{k} {v}' for k, v in states.items()))
          + (f'; records published {before} -> {_count(data)}' if rows and not quiet else '')
          + ('' if rows else f'; {ARCHIVE} is empty or missing, so _catalog/everything.js ({before} records) is left as it is')
          + ('; nothing written' if quiet else ''))
    if a.check:
        sys.exit(0 if all(v in ('same', None) for v in states.values()) else 1)


def _count(path):
    """How many records a published everything.js holds."""
    try:
        t = open(path, encoding='utf-8').read()
        return len(json.loads(t[t.index('=') + 1:].strip().rstrip(';')))
    except (OSError, ValueError):
        return 0


if __name__ == '__main__':
    main()
