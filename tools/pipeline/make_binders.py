#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Put every Ward-Beck job binder photographed on the shelf into the project list, named from its spine.

The spine photos sit in WBSps.env/Binder Spines, each named from its spine: "860401 - RNZ WELLINGTON - R1400 RADIO
CONSOLE (02).jpg". For each job number on a spine (a spine can name two: "890220 & 890221"):
  jobs     the job gets the spine's words as its name (the customer and what was built: what Ward-Beck called it),
           and its year from the job number (86xxxx -> 1986) when it has none; a job not yet known is added, so it is
           on the timeline, in the index and has its wiki page.
  files    the photos are copied into the job's folder under Consoles/<decade>/ (an existing folder for that job
           number is used), named "<year> - <job> - Binder spine - <words> (n).jpg", each with a note, as files of
           that job.
  models   the console or system the spine names (R1000, MicroCOM II, MiniCOM, Renaissance ...) is linked to the job
           when the archive has it as a model.
Spines that could not be read ("Unreadable spine", the logo close-up) are filed under Consoles/Binder spines.

Reads:   ARCHIVE_DIR/Binder Spines/*.jpg|png; DB tables jobs, modules, files
Writes:  ROOT/Consoles/<decade>/<job folder>/<photo> and <photo>.md (only when missing); DB tables files, jobs,
         job_modules (rows added or replaced)
Status:  active (run_all.sh, right after build.py, which rebuilds the jobs and files tables)
Rerun:   once per build.py run. Photos and notes already filed are kept, but each run adds the spine photos to the
         jobs' file counts again, so running it twice without build.py in between counts them twice
Needs:   standard library only

DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder
archive_store.py view lays out during run_all.sh (empty or missing between runs). ROOT is the archive working tree,
WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026), where Consoles/ is built.

Usage:
    python3 tools/pipeline/make_binders.py --help
    python3 tools/pipeline/make_binders.py WBSps.env 2026 tools/pipeline/wbs_timeline.db --dry-run   # counts only
    python3 tools/pipeline/make_binders.py WBSps.env 2026 tools/pipeline/wbs_timeline.db             # file + record

Tutorial:
    1. Name a new spine photo after its spine (job number(s) - words (n)) and drop it in WBSps.env/Binder Spines.
    2. Run it after build.py (run_all.sh does). --dry-run counts what it would file and add; nothing is written and
       the database changes are rolled back.
    3. Check the job's wiki page (PAGES/Job-<job>.md, after make_wiki.py) shows the spine's name and the photo.

Related: tools/pipeline/build.py, tools/pipeline/make_wiki.py, tools/pipeline/make_timeline.py, tools/pipeline/run_all.sh
"""
import argparse
import hashlib
import os
import re
import sqlite3

NAME = re.compile(r'^(?P<jobs>\d{6}(?:\s*(?:&|and|,)\s*\d{6})*)\s+-\s+(?P<words>.+?)(?:\s+\((?P<n>[^)]*)\))?$')
# what the spines call the products (matched to the archive's console / product models)
SYSTEMS = [(r'\bR\s?(\d{3,4})\b', lambda m: f'R{m.group(1)}'), (r'MICRO\s?COM\s?II|MicroCOM II', 'MicroCOM II'),
           (r'MICRO\s?COM|MicroCOM', 'microCOM'), (r'MINI\s?COM|MiniCOM', 'MiniCOM'),
           (r'RENAISSANCE\s+MK\s?II', 'Renaissance MKII'), (r'RENAISSANCE\s+MK\s?I\b', 'Renaissance MKI'), (r'RENAISSANCE', 'Renaissance')]


def year_of(job):
    y = 1900 + int(job[:2])
    return y if 1967 <= y <= 1999 else (2000 + int(job[:2]) if int(job[:2]) < 30 else None)


def decade_dir(y):
    d = y // 10 * 10
    return f'{d}-{d + 9}'


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('archive', help='the archive drop folder (WBSps.ca/WBSps.env), holding Binder Spines/')
    ap.add_argument('root', help='the archive working tree (WBSps.ca/2026), where Consoles/ is')
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('--dry-run', action='store_true', help='count what it would file and add; write no file, roll back the database')
    a = ap.parse_args()
    ARCHIVE, ROOT, DB = os.path.abspath(a.archive), os.path.abspath(a.root), a.db
    SRC = os.path.join(ARCHIVE, 'Binder Spines')
    if not os.path.isdir(SRC):
        print('no Binder Spines folder')
        return
    con = sqlite3.connect(DB, timeout=120)
    jobs = {j: (y, n, f) for j, y, n, f in con.execute('SELECT job, year, name, files FROM jobs')}
    models = {c for c, in con.execute('SELECT code FROM modules')}
    lower = {c.lower(): c for c in models}
    have = {d for d, in con.execute('SELECT dest FROM files')}
    added = named = filed = 0
    for f in sorted(os.listdir(SRC)):
        p = os.path.join(SRC, f)
        if not os.path.isfile(p) or not f.lower().endswith(('.jpg', '.jpeg', '.png')):
            continue
        stem = os.path.splitext(f)[0]
        m = NAME.match(stem)
        with open(p, 'rb') as fh:
            data = fh.read()
        sha = hashlib.sha256(data).hexdigest()
        if not m:   # unreadable spines, the logo
            dest = f'Consoles/Binder spines/{f}'
            job_list, words, year = [], stem, None
        else:
            job_list = re.findall(r'\d{6}', m.group('jobs'))
            words = re.sub(r'\s+', ' ', m.group('words')).strip(' -')
            year = year_of(job_list[0])
            n = m.group('n')
            first = job_list[0]
            dec = os.path.join(ROOT, 'Consoles', decade_dir(year)) if year else os.path.join(ROOT, 'Consoles', 'Binder spines')
            existing = next((d for d in (os.listdir(dec) if os.path.isdir(dec) else []) if d.startswith(first)), None)
            safe = re.sub(r'[^\w .&+,()-]+', '_', words)[:80]
            folder = existing or f'{first} - {safe}'
            rel_dir = os.path.relpath(os.path.join(dec, folder), ROOT).replace(os.sep, '/')
            name = f'{year or "19xx"} - {" & ".join(job_list)} - Binder spine - {words[:90]}{f" ({n})" if n else ""}.jpg'
            dest = rel_dir + '/' + re.sub(r'[\\/:*?"<>|]', '_', name)
        full = os.path.join(ROOT, dest)
        if not a.dry_run:
            os.makedirs(os.path.dirname(full), exist_ok=True)
        if not a.dry_run and not os.path.exists(full):
            with open(full, 'wb') as fh:
                fh.write(data)
        src_rel = os.path.relpath(p, ARCHIVE)
        if not a.dry_run and not os.path.exists(full + '.md'):
            lines = [f'# {os.path.basename(dest)}', '']
            if job_list:
                lines += [' · '.join(f'Wiki page: [Job-{j}](../../../PAGES/Job-{j}.md)' for j in job_list), '',
                          f'- **Year:** {year} (job number)', f'- **Job / serial number:** {", ".join(job_list)}',
                          f'- **On the spine:** {words}', '- **What it is:** a photograph of the job\'s binder on the shelf']
            lines += ['', f'- **Original file:** `WBSps.env/{src_rel}`', f'- **SHA-256:** `{sha}`', f'- **Size:** {len(data):,} bytes']
            with open(full + '.md', 'w', encoding='utf-8') as fh:
                fh.write('\n'.join(lines) + '\n')
        if dest not in have:
            con.execute('INSERT OR REPLACE INTO files VALUES (?,?,?,?,?,?,?,?)',
                        (dest, src_rel, sha, 'job' if job_list else 'doc', ','.join(job_list), year, 'job number' if year else None, words if job_list else ''))
            have.add(dest)
            filed += 1
        for j in job_list:
            y0, n0, f0 = jobs.get(j, (None, None, 0))
            if j not in jobs:
                added += 1
            named += (n0 or '') != words
            jobs[j] = (y0 or year_of(j), words, (f0 or 0) + 1)
            con.execute('INSERT OR REPLACE INTO jobs VALUES (?,?,?,?)', (j, jobs[j][0], words, jobs[j][2]))
            for pat, code in SYSTEMS:   # the system it names, when the archive has it as a model
                mm = re.search(pat, words, re.I)
                if mm:
                    c = code(mm) if callable(code) else code
                    c = c if c in models else lower.get(c.lower())
                    if c:
                        con.execute('INSERT OR IGNORE INTO job_modules VALUES (?,?)', (j, c))
                    break
    if a.dry_run:
        con.rollback()
    else:
        con.commit()
    print(f'binder spines{" (dry run, nothing kept)" if a.dry_run else ""}: {filed} photos filed, {added} jobs added to the project list, {named} named from their spine')


if __name__ == '__main__':
    main()
