"""Everything the archive's extractors know about one filed file, as JSON (the extractor suite's inspector: GET /api/file).

usage: python3 -I file_facts.py "<path inside 2026>"
"""
import json, os, sqlite3, sys

HERE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(HERE, 'wbs_timeline.db')


def rows(con, sql, args=()):
    cur = con.execute(sql, args)
    cols = [c[0] for c in cur.description]
    return [dict(zip(cols, r)) for r in cur.fetchall()]


def main():
    dest = sys.argv[1].strip('/')
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=5)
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
