#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""List the archive's extractors in run_all.sh order, with what each does and what it has found so far, as JSON.

Each step has its script, a plain description and a count query against the timeline database (pages of text, date
mentions, files filed, title blocks read ...). The database is opened read-only; a table that is missing gives a
null count. The extractor suite (2026/extractors, a local Vite app) shows this as its Extractors panel:
GET /api/extractors runs "python3 -I extractors.py".

Reads:   DB (default tools/pipeline/wbs_timeline.db, a link to 2026/timelines/wbs_timeline.db), read-only
Writes:  nothing; JSON on stdout: [{step, script, what, count, unit}, ...]
Status:  active (the extractor suite's /api/extractors; its vite.config.ts still runs it from 2026/timelines)
Rerun:   yes, read-only
Needs:   standard library only

Usage:
    python3 tools/pipeline/extractors.py --help
    python3 tools/pipeline/extractors.py                 # JSON for the default database
    python3 tools/pipeline/extractors.py path/to/other.db

Tutorial:
    1. Run it any time; it is quick and changes nothing. Pipe it through "python3 -m json.tool" to read it.
    2. A count of null means that table does not exist yet: that stage has not run on this database.
    3. When a stage is added to run_all.sh, add its row to STEPS here too.

Related: tools/pipeline/run_all.sh, tools/pipeline/file_facts.py, tools/pipeline/scan_one.py
"""
import argparse, json, os, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, 'wbs_timeline.db')

# (step, script, what it does, count query, what the count is)
STEPS = [
    ('Text', 'extract_docs.py', 'PDF text layers and Word / WordPerfect text', "SELECT COUNT(*) FROM pages WHERE method != 'ocr'", 'pages of text'),
    ('Text', 'ocr_media.py', 'EasyOCR on the GPU: every scan, photo and image-only PDF page', "SELECT COUNT(*) FROM pages WHERE method = 'ocr'", 'pages read by OCR'),
    ('Text', 'unzip_all.py · extract_office.py · extract_cad.py', 'zip members, Office files, CAD drawings (DXF / DWG / OrCAD / Tango PCB) read for their text', 'SELECT COUNT(*) FROM zip_members', 'files inside zips'),
    ('Dates', 'find_dates.py', 'every date written in a document: labelled, manual issue, copyright, month, year', 'SELECT COUNT(*) FROM dates', 'date mentions'),
    ('Filing', 'build.py', 'files every copy as YEAR - CODE - title under its module, product, console or job', 'SELECT COUNT(*) FROM files', 'files filed in 2026'),
    ('Drawings', 'title_blocks.py', 'drawing title blocks: number, type, title, date, drawn / checked / approved, issue', 'SELECT COUNT(*) FROM title_blocks', 'title blocks read'),
    ('Drawings', 'audit_rotation.py', 'which scans are turned on their side or upside down, read by the title block', 'SELECT COUNT(*) FROM rotation_audit', 'drawings audited'),
    ('Drawings', 'hotspots.py', 'where each module number is printed on a drawing: hover links in the viewer', 'SELECT COUNT(*) FROM hot_boxes', 'pages with word positions'),
    ('Parts', 'make_bom.py · bom_ocr.py', 'parts lists from manuals and scans, with word positions for scanned tables', 'SELECT COUNT(*) FROM bom', 'parts-list rows'),
    ('Parts', 'make_registers.py', "Ward-Beck part numbers: 60/70/80-n transformers, SA14 boards, sub-assemblies, A 9xxx; and where each is used", 'SELECT COUNT(*) FROM reg_items', 'register items'),
    ('Manuals', 'make_sections.py', 'manuals split into their sections, with the boilerplate stored once', 'SELECT COUNT(*) FROM sections', 'manual sections'),
    ('Links', 'make_mentions.py', 'modules named inside other drawings; consoles connected to the modules they show', 'SELECT COUNT(*) FROM mentions', 'mentions'),
    ('Dating', 'make_dates_infer.py', 'a year for every model, project and console folder, traced through everything linked to it', "SELECT COUNT(*) FROM modules WHERE year IS NOT NULL", 'models dated'),
    ('People', 'people.json · prices.py', 'who drew and checked the drawings; list prices and used values by year', 'SELECT COUNT(*) FROM people', 'people'),
    ('Consoles', 'make_consoles.py', 'console lives: re-homed consoles and the Members\' user consoles', 'SELECT COUNT(*) FROM consoles', 'console lives'),
    ('Drive', 'make_drive_links.py', "each file's copy on the archive's Google Drive (MD5 match), public or private", 'SELECT COUNT(DISTINCT dest) FROM drive_links WHERE dest != ""', 'filed files with a Drive copy'),
    ('Audio', 'audio_catalog.py', 'recordings: length, format, what they are', 'SELECT COUNT(*) FROM audio', 'recordings'),
    ('Pages', 'make_wiki.py · make_html.py · make_index.py · make_timeline.py', 'the wiki, the binder index, the timeline, the live module circuits', None, ''),
    ('Scanner', 'scan_one.py', 'all of the above on a new scan, from the suite\'s scanner page', None, ''),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=DB, help='the timeline database (default: %(default)s)')
    db = ap.parse_args().db
    try:
        con = sqlite3.connect(f'file:{db}?mode=ro', uri=True, timeout=5)
    except sqlite3.Error:
        con = None
    out = []
    for step, script, what, q, unit in STEPS:
        n = None
        if con and q:
            try:
                n = con.execute(q).fetchone()[0]
            except sqlite3.Error:
                n = None
        out.append({'step': step, 'script': script, 'what': what, 'count': n, 'unit': unit})
    print(json.dumps(out, ensure_ascii=False))


if __name__ == '__main__':
    main()
