"""What each file holds, in the order it holds it: a "Contents (JSON)" block at the end of every file's note.

For every filed file with a note (<file>.md beside it, or <M>/OCR/<file>.md in a module folder; written by build.py), the block lists, page by page in the order of the
document (or, on a sheet, top to bottom and left to right, the way it reads):
  title_block   the drawing's title block (number, title, date, drawn / checked …)
  sections      the manual's headings on that page (make_sections.py)
  modules       the model numbers named there (make_mentions.py), with their boxes on a sheet
  parts         the parts-list lines read there (make_bom.py)
  dates         the dates found there
  connections   inputs / outputs / power / control named there (make_io.py)
  text          on a sheet, its words in reading order (the training set's word boxes)
and, for a traced drawing, "drawing": the vector line drawing itself (trace_drawings.py): its sheet (viewBox in pixels
of the upright sheet, turn, size letter), the traced ink outlines as SVG path data per layer (line, text, tb), the
centre lines (cl-line, cl-text, cl-tb), the blocks of a functional diagram and the words typed in. The overlay
_traces/<sha16>.svg is the same drawing, ready to show.

The device pages (PAGES/<code>.md) get one too: the device's connections, what it is made of, what it is part of and
its documents in the archive's order, each with its own contents in brief.

Run after build.py, trace_drawings.py and make_wiki.py, and before make_html.py; written again on every run.
usage: python3 -I make_contents.py DB_PATH ROOT_2026
"""
import json, os, re, sqlite3, sys
from collections import defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import note_for   # module files: note in <M>/OCR/, files in kind folders; elsewhere beside the file

DB, ROOT = sys.argv[1], os.path.abspath(sys.argv[2])
HEAD = '## Contents (JSON)'
BLOCK = re.compile(r'\n## Contents \(JSON\)\n.*?\n```\n', re.S)
TRAIN = os.path.join(ROOT, 'extractors', 'training', 'drawings.json')


def put(md_path, data):
    """Replace (or add) the note's Contents block."""
    try:
        text = open(md_path, encoding='utf-8').read()
    except OSError:
        return False
    text = BLOCK.sub('\n', text).rstrip('\n') + '\n'
    body = json.dumps(data, ensure_ascii=False, separators=(',', ':') if 'drawing' in data else (',', ': '),
                      indent=None if 'drawing' in data else 1)   # a drawing's note: compact (its line drawing is long)
    open(md_path, 'w', encoding='utf-8').write(text + f'\n{HEAD}\n\n```json\n{body}\n```\n')
    return True


def reading_order(words):
    """Word boxes [x0, y0, x1, y1, text] (fractions) → lines of text, top to bottom, left to right."""
    rows = []
    for w in sorted(words, key=lambda w: ((w[1] + w[3]) / 2, w[0])):
        cy, h = (w[1] + w[3]) / 2, max(.004, w[3] - w[1])
        if rows and abs(rows[-1]['y'] - cy) < h * .6:
            rows[-1]['w'].append(w)
        else:
            rows.append({'y': cy, 'w': [w]})
    return [' '.join(x[4] for x in sorted(r['w'], key=lambda x: x[0])) for r in rows]


def drawing(sha):
    """The traced drawing, from its SVG: the line drawing kept in the JSON."""
    f = os.path.join(ROOT, '_traces', sha[:16] + '.svg')
    if not os.path.exists(f):
        return None
    svg = open(f, encoding='utf-8').read()
    root = re.search(r'<svg\b[^>]*>', svg).group(0)
    attr = lambda n: (re.search(rf'\s{n}="([^"]*)"', root) or [None, ''])[1]
    vb = [int(float(v)) for v in attr('viewBox').split()[2:]]
    out = {'svg': f'_traces/{sha[:16]}.svg', 'viewBox': vb, 'rotate': int(attr('data-rotate') or 0), 'size': attr('data-size'),
           'number': attr('data-number'), 'title': attr('data-title'), 'dtype': attr('data-dtype'),
           'outlines': {m[1]: m[2] for m in re.finditer(r'<path class="(line|text|tb)" d="([^"]*)"', svg)},
           'centre_lines': {m[1]: m[2] for m in re.finditer(r'<path class="cl-(line|text|tb)" d="([^"]*)"', svg)},
           'blocks': [[int(float(v)) for v in m.groups()] for m in
                      re.finditer(r'<rect class="block" x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)"', svg)],
           'words': [[int(float(m[1])), int(float(m[2])), m[4]] for m in
                     re.finditer(r'<text class="ocr" x="([\d.]+)" y="([\d.]+)" font-size="([\d.]+)"[^>]*>([^<]*)</text>', svg)]}
    return {k: v for k, v in out.items() if v not in ({}, [], '', None)}


def main():
    con = sqlite3.connect(DB, timeout=120)
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    q = lambda name, sql, a=(): con.execute(sql, a).fetchall() if name in have else []
    by_page = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))   # sha → page → what → [...]
    for sha, page, number, dtype, title, date, year, drawn, checked, approved, issue in q('title_blocks',
            'SELECT sha256, page, number, dtype_name, title, date, year, drawn, checked, approved, issue FROM title_blocks'):
        tb = {k: v for k, v in (('number', number), ('type', dtype), ('title', title), ('date', date), ('year', year),
                                ('drawn', drawn), ('checked', checked), ('approved', approved), ('issue', issue)) if v}
        by_page[sha][page or 1]['title_block'].append(tb)
    for sha, page, kind, heading in q('sections', 'SELECT sha256, page, kind, heading FROM sections ORDER BY rowid'):
        by_page[sha][page or 1]['sections'].append({'heading': heading, 'kind': kind})
    for sha, page, code in q('mentions', 'SELECT sha256, page, code FROM mentions ORDER BY rowid'):
        if code not in by_page[sha][page or 1]['modules']:
            by_page[sha][page or 1]['modules'].append(code)
    for sha, page, kind, year, raw in q('dates', 'SELECT d.sha256, dt.page, dt.kind, dt.year, dt.raw FROM dates dt '
                                                 'JOIN documents d ON d.id = dt.doc_id ORDER BY dt.page, dt.score DESC'):
        if len(by_page[sha][page or 1]['dates']) < 8:
            by_page[sha][page or 1]['dates'].append({'year': year, 'kind': kind, 'text': raw})
    for src, ref, part, value, mpn in q('bom_ocr', 'SELECT source, ref, part, value, mpn FROM bom_ocr ORDER BY rowid'):
        if '#' in src:
            sha, page = src.split('#')
            by_page[sha][int(page)]['parts'].append({k: v for k, v in (('ref', ref), ('part', part), ('value', value), ('mpn', mpn)) if v})
    for code, kind, signal, pin, sha, page in q('io_ports', 'SELECT code, kind, signal, pin, sha256, page FROM io_ports ORDER BY rowid'):
        by_page[sha][page or 1]['connections'].append({k: v for k, v in (('kind', kind), ('signal', signal), ('pin', pin)) if v})
    hot = {}
    for sha, page, w, h, data in q('hot_boxes', 'SELECT sha256, page, w, h, data FROM hot_boxes'):
        hot[(sha, page)] = [{'code': t, 'box': [round(x0 / w, 4), round(y0 / h, 4), round(x1 / w, 4), round(y1 / h, 4)]}
                            for (x0, y0, x1, y1), t in json.loads(data)]
    words = {}
    if os.path.exists(TRAIN):
        words = {r['path']: r['text'] for r in json.load(open(TRAIN, encoding='utf-8'))}
    npages = dict(q('documents', 'SELECT sha256, pages FROM documents'))
    files = q('files', 'SELECT dest, sha256, kind, item, year FROM files ORDER BY dest')
    n = nd = 0
    summary = {}   # sha → brief contents, for the device pages
    for dest, sha, kind, item, year in files:
        pages = by_page.get(sha, {})
        order = []
        for p in sorted(set(pages) | ({(sha, 1)[1]} if dest in words else set())):
            e = {'page': p, **{k: v for k, v in pages.get(p, {}).items() if v}}
            if (sha, p) in hot:
                e['module_boxes'] = hot[(sha, p)]
            if p == 1 and dest in words and words[dest]:
                e['text'] = reading_order(words[dest])
            order.append(e)
        data = {'file': dest, 'sha256': sha, 'kind': kind, 'models': [c.strip() for c in (item or '').split(',') if c.strip()],
                'year': year, 'pages': npages.get(sha) or (1 if order else None), 'order': order}
        dr = drawing(sha)
        if dr:
            data['drawing'] = dr
        data = {k: v for k, v in data.items() if v not in (None, [], '')}
        summary[sha] = {'file': dest, 'year': year, 'pages': data.get('pages'),
                        'holds': sorted({k for e in order for k in e if k not in ('page', 'module_boxes')} | ({'drawing'} if dr else set()))}
        if put(note_for(os.path.join(ROOT, dest)), data):
            n += 1
            nd += bool(dr)
    # device pages: the device's own containment
    io_dir, rto_dir = os.path.join(ROOT, 'Engineering', 'IO'), os.path.join(ROOT, 'Engineering', 'RTO-144')
    by_code = defaultdict(list)
    for dest, sha, kind, item, year in files:
        for c in (item or '').split(','):
            if c.strip():
                by_code[c.strip()].append(sha)
    parts = defaultdict(list)
    for it, code in q('reg_used', 'SELECT item, code FROM reg_used'):
        parts[code].append(it)
    jobs_of = defaultdict(list)
    for job, code in q('job_modules', 'SELECT job, code FROM job_modules'):
        jobs_of[code].append(job)
    nm = 0
    for code, name, cat, year in q('modules', 'SELECT code, name, category, year FROM modules'):
        md = os.path.join(ROOT, 'PAGES', re.sub(r'[^A-Za-z0-9.\-]+', '-', code).strip('-') + '.md')
        if not os.path.exists(md):
            continue
        rto = None
        for p in (os.path.join(rto_dir, code, f'{code}.rto144.json'), os.path.join(io_dir, re.sub(r'[^A-Za-z0-9.-]+', '_', code) + '.io.json')):
            if os.path.exists(p):
                rto = json.load(open(p, encoding='utf-8'))
                if rto.get('audio'):
                    break
        conn = None
        if rto and rto.get('audio'):
            conn = {'from': 'its own documents' if rto.get('derived') else 'RTO-144 sheet',
                    'inputs': [a['signal'] for a in rto['audio'] if a.get('dir') == 'in'],
                    'outputs': [a['signal'] for a in rto['audio'] if a.get('dir') != 'in'],
                    'power': [p.get('rail') for p in rto.get('power', [])], 'control': [l.get('signal') for l in rto.get('logic', [])]}
        seen, docs = set(), []
        for sha in by_code.get(code, []):
            if sha in summary and sha not in seen:
                seen.add(sha)
                docs.append(summary[sha])
        docs.sort(key=lambda d: (d['year'] or 9999, d['file']))
        data = {k: v for k, v in (('device', code), ('name', name), ('category', cat), ('year', year), ('connections', conn),
                                  ('made_of', sorted(set(parts.get(code, [])))), ('part_of', sorted(set(jobs_of.get(code, [])))),
                                  ('documents', docs)) if v not in (None, [], '')}
        if put(md, data):
            nm += 1
    print(f'contents: {n} file notes ({nd} with their line drawing), {nm} device pages')


if __name__ == '__main__':
    main()
