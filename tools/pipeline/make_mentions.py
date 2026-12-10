#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Find modules named inside other files, so device pages can say "shown in other drawings" and consoles know their modules.

Reads the text of every page (OCR, text layers, Word text) and looks for module numbers (M460A, RM 520, M4O6 read as
M406). A number that is a known module and is not the folder the file is filed in becomes a mention. When the file
belongs to a job or a console, the job is taken to use that module: a `connected` row, also added to job_modules.
hotspots.py imports CODE and canon() from here, so they stay at the top level.

Reads:   DB tables modules, files, pages, documents, job_modules
Writes:  DB tables mentions(sha256, page, code, owner) and connected(job, code, dest, page), both dropped and rebuilt;
         new rows in job_modules (INSERT OR IGNORE, never removed)
Status:  active (run_all.sh, after make_sections.py); library (hotspots.py imports CODE, canon)
Rerun:   safe; mentions and connected are rebuilt from scratch, job_modules only grows
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_mentions.py --help
    python3 tools/pipeline/make_mentions.py --dry-run     # count what would be written, nothing changed
    python3 tools/pipeline/make_mentions.py [DB_PATH]     # rebuild the tables (DB default: tools/pipeline/wbs_timeline.db)

Tutorial:
    1. Run it after OCR and after build.py has filed the files (run_all.sh does this for you).
    2. Read the two printed lines: how many jobs/modules got linked, and how many mentions were found.
    3. A wrong link (a console said to use a module it never had) comes from OCR text; fix the reading, not the table.
    4. Then run make_wiki.py and make_html.py so the device pages show "shown in other drawings".

Related: tools/pipeline/hotspots.py, tools/pipeline/make_wiki.py, tools/engineering/make_index.py
"""
import argparse, os, re, sqlite3
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = re.compile(r'(?<![A-Z0-9])(R?M\s?[0-9OIl]{3,4}[A-Z]{0,2})(?![a-z0-9])')


def canon(t):
    t = t.replace(' ', '').upper()
    head, num = ('RM', t[2:]) if t.startswith('RM') else ('M', t[1:])
    m = re.match(r'[0-9OIL]+', num)
    if not m:
        return ''
    digits = m.group(0)
    return head + digits.translate(str.maketrans('OIL', '011')) + num[len(digits):]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--dry-run', action='store_true', help='count the mentions and links, write nothing')
    args = ap.parse_args()
    con = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True) if args.dry_run else sqlite3.connect(args.db, timeout=120)
    known = {c for (c,) in con.execute('SELECT code FROM modules')}
    owners = defaultdict(set)
    for dest, h in con.execute('SELECT dest, sha256 FROM files'):
        p = dest.split('/')
        if len(p) > 3:
            owners[h].add(p[2])
    rows = set()
    for h, page, text in con.execute('SELECT d.sha256, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id'):
        for m in CODE.finditer(text or ''):
            c = canon(m.group(1))
            if c not in known:
                c = re.sub(r'[A-Z]+$', '', c)   # M466A not a module of its own: M466
            if c in known and c not in owners.get(h, ()):
                rows.add((h, page, c, ','.join(sorted(owners.get(h, ())))))
    if not args.dry_run:
        con.executescript('DROP TABLE IF EXISTS mentions; CREATE TABLE mentions (sha256 TEXT, page INTEGER, code TEXT, owner TEXT);')
        con.executemany('INSERT INTO mentions VALUES (?,?,?,?)', sorted(rows))
    # a console drawing that names M470A: the job uses an M470A
    files_of = defaultdict(list)
    for dest, h, kind, item in con.execute("SELECT dest, sha256, kind, item FROM files WHERE kind IN ('job', 'console')"):
        files_of[h].append((dest, kind, item))
    links = set()
    for h, page, code, _ in rows:
        for dest, kind, item in files_of.get(h, []):
            p = dest.split('/')
            owner = item if kind == 'job' else (p[2] if p[:2] == ['Consoles', 'Models'] and len(p) > 3 else item)
            for job in (owner or '').replace(' ', '').split(','):
                if job:
                    links.add((job, code, dest, page))
    if args.dry_run:
        print(f'dry run: {len(rows)} mentions of {len({r[2] for r in rows})} modules; {len(links)} job/console links '
              f'({len({l[0] for l in links})} jobs); nothing written')
        return
    con.executescript('DROP TABLE IF EXISTS connected; CREATE TABLE connected (job TEXT, code TEXT, dest TEXT, page INTEGER);')
    con.executemany('INSERT INTO connected VALUES (?,?,?,?)', sorted(links))
    con.executemany('INSERT OR IGNORE INTO job_modules VALUES (?,?)', sorted({(j, c) for j, c, _, _ in links}))
    con.commit()
    print(con.execute('SELECT COUNT(DISTINCT job), COUNT(DISTINCT code), COUNT(*) FROM connected').fetchone(),
          'consoles/jobs → modules named in their drawings (jobs, modules, links)')
    n, f, c = con.execute('SELECT COUNT(*), COUNT(DISTINCT sha256), COUNT(DISTINCT code) FROM mentions').fetchone()
    print(f'{n} mentions of {c} modules on pages of {f} files that are not their own')


if __name__ == '__main__':
    main()
