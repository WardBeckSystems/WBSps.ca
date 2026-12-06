"""The archive's extractors, in run_all.sh order, with what each one does and what it has found so far (JSON).

The extractor suite (2026/extractors) shows this as its Extractors panel: GET /api/extractors.

usage: python3 -I extractors.py [DB_PATH]
"""
import json, os, sqlite3, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'wbs_timeline.db')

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
    try:
        con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=5)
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
