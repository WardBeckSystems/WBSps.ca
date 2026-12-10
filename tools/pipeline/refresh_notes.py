#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Put the full recovered text of each archive file into its .md note, so the note can be read and searched.

For every file in the database that has recovered pages and a note, the note's "## Full text" section is replaced:
its pages in order, each marked with how the text was obtained (PDF text layer, Word document, OCR). OCR pages that
ocr_spell.py corrected show the spell-checked text, with the text as read folded beneath it. A note whose pages are
not all read yet says so. Module files keep their note in <M>/OCR/ (tools/module_layout.py note_for); others sit
beside the file. Uses only the database and the archive tree, not WBSps.env.

Reads:   wbs_timeline.db (files, documents, pages, pages_spell); the .md notes under ROOT
Writes:  the "## Full text" section of each note (everything before it is kept)
Status:  active (run_all.sh, after ingest_json.py)
Rerun:   safe and idempotent: the section is replaced, never duplicated.
Needs:   standard library only (tools/module_layout.py)

Usage:
    python3 tools/pipeline/refresh_notes.py --help
    python3 tools/pipeline/refresh_notes.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # count, nothing written
    python3 tools/pipeline/refresh_notes.py tools/pipeline/wbs_timeline.db 2026             # rewrite the sections

Tutorial:
    1. Run after OCR (extract_text.py, ocr_media.py, ocr_spell.py) has added pages to the database.
    2. --dry-run prints how many notes would get their full text; nothing is written.
    3. Run it; it prints how many notes carry their full text and how many are still partial.
    4. Open a note and check the "## Full text" section is at the end and the part above it is untouched.

Related: tools/pipeline/ocr_spell.py, tools/module_layout.py, tools/pipeline/make_curve_notes.py
"""
import argparse
import os
import sqlite3
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))   # tools/
from module_layout import note_for  # noqa: E402  module files: note in <M>/OCR/, files in kind folders; else beside it

MARK = '\n## Full text\n'
METHOD = {'text': 'PDF text layer', 'docx': 'Word document', 'ocr': 'OCR'}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the archive database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('root', help='the archive tree the files table is relative to (2026)')
    ap.add_argument('--dry-run', action='store_true', help='count the notes it would rewrite; write nothing')
    a = ap.parse_args()
    root = a.root
    con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True)
    spell = {}   # ocr_spell.py: the OCR spell-checked, beside the text as read
    if con.execute("SELECT 1 FROM sqlite_master WHERE name = 'pages_spell'").fetchone():
        spell = {(d, pg): (t, n) for d, pg, t, n in con.execute('SELECT doc_id, page, text, fixes FROM pages_spell')}
    pages_of = {}
    for h, pages, doc, page, method, text in con.execute(
            'SELECT d.sha256, d.pages, p.doc_id, p.page, p.method, p.text FROM pages p JOIN documents d ON d.id = p.doc_id '
            'ORDER BY d.sha256, p.page'):
        pages_of.setdefault(h, (pages, []))[1].append((page, method, text or '', spell.get((doc, page))))
    done = partial = 0
    for dest, h in con.execute('SELECT dest, sha256 FROM files').fetchall():
        note = note_for(os.path.join(root, dest))
        if h not in pages_of or not os.path.exists(note):
            continue
        total, pages = pages_of[h]
        with open(note, encoding='utf-8') as f:
            body = f.read().split(MARK)[0].rstrip('\n')
        have = len(pages)
        lines = [MARK.strip(), '']
        if total and have < total:
            lines += [f'_Text recovered for {have} of {total} pages so far._', '']
            partial += 1
        for page, method, text, fixed in pages:
            if fixed and fixed[1]:
                lines += [f'### Page {page} (OCR, spell-checked: {fixed[1]} words corrected)', '', '```text', fixed[0].strip(), '```', '',
                          '<details><summary>As read by the OCR</summary>', '', '```text', text.strip(), '```', '', '</details>', '']
            else:
                lines += [f'### Page {page} ({METHOD.get(method, method)})', '', '```text', text.strip() or '(no text found)', '```', '']
        if not a.dry_run:
            with open(note, 'w', encoding='utf-8') as f:
                f.write(body + '\n\n' + '\n'.join(lines))
        done += 1
    print(f'{done} notes {"would carry" if a.dry_run else "now carry"} their full text ({partial} still partial)')


if __name__ == '__main__':
    main()
