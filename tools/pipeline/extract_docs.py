#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Read the text of every Word (.docx) document in the archive into the timeline database, so it can be dated and searched.

A .docx is a zip: the text of word/document.xml, then its headers and footers, is taken with the tags stripped (one
`pages` row per document, method 'docx'). The document's own created / modified dates from docProps/core.xml are kept
in documents.pdf_creation_date as "created=... modified=...". Word lock files (~$...) and the old site's forum,
attachments, gallery and compiled folders are skipped.

Reads:   ARCHIVE_DIR (WBSps.ca/WBSps.env during run_all.sh)
Writes:  DB tables documents (category 'docx') and pages (method 'docx'); new documents only
Status:  active (run_all.sh, right after archive_store.py view)
Rerun:   yes, resumable: a document already stored (same SHA-256) is skipped
Needs:   standard library only

Usage:
    python3 tools/pipeline/extract_docs.py --help
    python3 tools/pipeline/extract_docs.py ARCHIVE_DIR DB --dry-run   # how many new documents, nothing written
    python3 tools/pipeline/extract_docs.py WBSps.env tools/pipeline/wbs_timeline.db

Tutorial:
    1. Lay the archive view out first (archive_store.py view); run_all.sh does both.
    2. It prints "N Word documents read"; 0 on a rerun is normal (nothing new).
    3. find_dates.py then reads the new text for dates.

Related: tools/pipeline/extract_office.py, tools/pipeline/extract_cad.py, tools/pipeline/find_dates.py
"""
import argparse, hashlib, html, os, re, sqlite3, zipfile

SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        parts = [n for n in z.namelist() if re.match(r'word/(document|header\d*|footer\d*)\.xml$', n)]
        text = []
        for n in sorted(parts, key=lambda n: n != 'word/document.xml'):
            x = z.read(n).decode('utf-8', 'replace')
            x = re.sub(r'</w:p>|<w:br/>|<w:tab/>', '\n', x)
            text.append(html.unescape(re.sub(r'<[^>]+>', '', x)))
        meta = ''
        if 'docProps/core.xml' in z.namelist():
            core = z.read('docProps/core.xml').decode('utf-8', 'replace')
            got = dict(re.findall(r'<dcterms:(created|modified)[^>]*>([^<]*)<', core))
            meta = ' '.join(f'{k}={v}' for k, v in sorted(got.items()))
    return '\n'.join(text), meta


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('archive', help='the archive view, WBSps.ca/WBSps.env')
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('--dry-run', action='store_true', help='count the new documents, write nothing')
    a = ap.parse_args()
    ARCHIVE, DB = a.archive, a.db
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True) if a.dry_run else sqlite3.connect(DB)
    n = 0
    for root, _, files in os.walk(ARCHIVE):
        if SKIP.search('/' + os.path.relpath(root, ARCHIVE) + '/'):
            continue
        for fn in files:
            if not fn.lower().endswith('.docx') or fn.startswith('~$'):
                continue
            path = os.path.join(root, fn)
            h = sha(path)
            if con.execute('SELECT 1 FROM documents WHERE sha256=?', (h,)).fetchone():
                continue
            if a.dry_run:
                n += 1
                continue
            try:
                text, meta = docx_text(path)
            except (zipfile.BadZipFile, KeyError) as e:
                text, meta = f'[unreadable: {e}]', ''
            cur = con.execute('INSERT INTO documents (sha256, path, code, category, pages, has_text_layer, '
                              'pdf_creation_date) VALUES (?,?,?,?,?,?,?)',
                              (h, os.path.relpath(path, ARCHIVE), '', 'docx', 1, 1, meta))
            con.execute('INSERT INTO pages VALUES (?,?,?,?)', (cur.lastrowid, 1, 'docx', text))
            n += 1
    if a.dry_run:
        print(n, 'new Word documents would be read (nothing written)')
        return
    con.commit()
    print(n, 'Word documents read')


if __name__ == '__main__':
    main()
