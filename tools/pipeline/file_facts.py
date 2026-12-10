#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Show everything the archive's extractors know about one filed file, as JSON, for the extractor suite's inspector.

Given a path relative to 2026/ (the pipeline's working tree, as in the files table), it looks the file up and gathers,
from every table that exists: its pages of text, title blocks, rotation verdict, dates, modules it names, viewer hover
boxes, manual sections, parts list, Google Drive copy (with view / preview links) and the models it is filed under.
The database is opened read-only. A path that is not filed gives {"dest": ..., "filed": false}.
The extractor suite (2026/extractors) calls it for GET /api/file?path=.

Reads:   DB (default tools/pipeline/wbs_timeline.db), read-only
Writes:  nothing; JSON on stdout
Status:  active (the extractor suite's /api/file; its vite.config.ts still runs it from 2026/timelines)
Rerun:   yes, read-only
Needs:   standard library only

Usage:
    python3 tools/pipeline/file_facts.py --help
    python3 tools/pipeline/file_facts.py "Modules/AMPLIFIERS/M124/MANUALS/1968 - M124 - WBS_M124_Docs.pdf"
    python3 tools/pipeline/file_facts.py PATH --db path/to/other.db

Tutorial:
    1. Copy a path from data/files.csv (the dest column) or from the site URL below 2026/.
    2. Run it and pipe through "python3 -m json.tool"; "filed": false means build.py did not file that path.
    3. Empty lists mean that stage found nothing for this file, or has not run yet.

Related: tools/pipeline/extractors.py, tools/pipeline/build.py, tools/pipeline/scan_one.py
"""
import argparse, json, os, sqlite3

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, 'wbs_timeline.db')


def rows(con, sql, args=()):
    cur = con.execute(sql, args)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('path', help='a filed path relative to 2026/ (files.dest)')
    ap.add_argument('--db', default=DB, help='the timeline database (default: %(default)s)')
    a = ap.parse_args()
    dest = a.path.strip('/')
    con = sqlite3.connect(f'file:{a.db}?mode=ro', uri=True, timeout=5)
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    f = rows(con, 'SELECT dest, source, sha256, kind, item, year, year_source, project FROM files WHERE dest = ?', (dest,))
    if not f:
        print(json.dumps({'dest': dest, 'filed': False}))
        return
    f = f[0]
    h = f['sha256']
    out = {'filed': True, **f}
    q = lambda name, sql, args=(h,): rows(con, sql, args) if name in have else []
    out['pages'] = q('pages', '''SELECT p.page, p.method, substr(p.text, 1, 4000) AS text FROM pages p JOIN documents d ON d.id = p.doc_id
                                 WHERE d.sha256 = ? ORDER BY p.page LIMIT 40''')
    out['title_blocks'] = q('title_blocks', 'SELECT page, number, dtype_name, sheet, title, date, year, drawn, checked, approved, engineer, issue FROM title_blocks WHERE sha256 = ?')
    out['rotation'] = (q('rotation_audit', 'SELECT verdict, rotate, scores, margin, tall FROM rotation_audit WHERE sha256 = ?') or [None])[0]
    out['dates'] = q('dates', '''SELECT dt.page, dt.kind, dt.year, dt.raw FROM dates dt JOIN documents d ON d.id = dt.doc_id
                                 WHERE d.sha256 = ? ORDER BY dt.score DESC LIMIT 20''')
    out['modules_named'] = q('mentions', 'SELECT page, code FROM mentions WHERE sha256 = ? ORDER BY page, code')
    out['hover_boxes'] = [{'page': r['page'], 'w': r['w'], 'h': r['h'], 'boxes': json.loads(r['data'])}
                          for r in q('hot_boxes', 'SELECT page, w, h, data FROM hot_boxes WHERE sha256 = ?')]
    out['sections'] = q('sections', 'SELECT kind, heading, page, substr(own_text, 1, 1500) AS text FROM sections WHERE sha256 = ? ORDER BY page LIMIT 20')
    out['parts_list'] = q('bom', 'SELECT board, ref, part, value, manufacturer, mpn FROM bom WHERE source = ? OR source LIKE ? LIMIT 400',
                          (f['dest'], h + '#%'))
    out['drive'] = (q('drive_links', 'SELECT id, resource_key, public, how FROM drive_links WHERE dest = ? LIMIT 1', (dest,)) or [None])[0]
    if out['drive']:
        d = out['drive']
        key = f"?resourcekey={d['resource_key']}" if d['resource_key'] else ''
        d.update(view=f"https://drive.google.com/file/d/{d['id']}/view{key}", preview=f"https://drive.google.com/file/d/{d['id']}/preview{key}")
    for code in (f['item'] or '').split(','):
        code = code.strip()
        m = q('modules', 'SELECT code, category, year, year_source, year_detail, confidence, name FROM modules WHERE code = ?', (code,))
        if m:
            out.setdefault('models', []).append(m[0])
    print(json.dumps(out, ensure_ascii=False, default=str))


if __name__ == '__main__':
    main()
