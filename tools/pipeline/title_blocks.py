"""Read Ward-Beck drawing title blocks: drawing number, title, date, drawn / checked / approved by, issue.

Drawing numbers are  [size] <job or model>-<type>-<sheet>,  e.g. B 72032-02-001 (job 72032, schematic, sheet 1)
or B463-04-024 (M463, layout). Types: 01 functional/block, 02 schematic, 04 layout/outline, 06 component layout.

  ocr    OCR the bottom-right corner (where the title block is) of every drawing image in 2026/ -> table tb_ocr
  parse  parse tb_ocr + all page text into table title_blocks, and initials into table people

usage: <ocr venv python> title_blocks.py ocr DB ROOT_2026 [workers]
       python3 title_blocks.py parse DB ROOT_2026
"""
import json, os, re, sqlite3, sys, tempfile
from multiprocessing import Pool

MODE, DB, ROOT = sys.argv[1:4]
WORKERS = int(sys.argv[4]) if len(sys.argv) > 4 else 2
HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
DRAWING_NAME = re.compile(r'\d{3,6}[-_ .]0[1-9][-_ .]\d{3}')
IMAGES = ('.jpg', '.jpeg', '.png', '.tif', '.tiff')
MONTHS = {m: i for i, m in enumerate(['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'], 1)}
TYPES = {'01': 'functional / block diagram', '02': 'schematic', '03': 'wiring', '04': 'layout / outline',
         '05': 'assembly', '06': 'component layout', '07': 'parts list', '08': 'test'}
NUMBER = re.compile(r'(?<![\dA-Z])([A-D])?\s?((?:\d{1,2}\s?[-_]\s?)?\d{2,6})\s?[-_.]\s?(0[1-9])\s?[-_.]\s?(\d{3})(?!\d)')
INITIALS = r'([A-Z]\.?\s?[A-Z]\.?(?:\s?[A-Z]\.?)?|[A-Z]{1,2}\.?\s?[A-Z][A-Za-z]{2,12})'
ROLE = {'drawn': r'(?:DRN|DRAWN|DWN|DR)', 'checked': r'(?:CKD|CHKD|CHK|CHECKED)', 'approved': r'(?:APP\'?D|APPD|APP|APPROVED)',
        'engineer': r'(?:ENG|ENGR)'}
NOISE = {'WBS', 'WARD', 'BECK', 'WARD-BECK', 'SYSTEMS', 'LTD', 'LTD.', 'LIMITED', 'SCALE', 'TOLS', 'ANG', 'FINISH', 'MATL',
         'MATERIAL', 'DATE', 'DRN', 'CKD', 'APP', 'ISS', 'ISSUE', 'REV', 'NONE', 'PRELIMINARY', 'TITLE', 'DWG', 'NO', 'SIZE'}


# ------------------------------------------------------------------ OCR of title-block corners
_reader = None


def ocr_corner(job):
    global _reader
    rel, whole = job
    if _reader is None:
        import torch, easyocr
        torch.set_num_threads(max(1, os.cpu_count() // WORKERS))
        _reader = easyocr.Reader(['en'], gpu=os.environ.get('OCR_GPU') == '1', verbose=False)
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None   # large-format drawing scans are legitimately huge
    try:
        im = Image.open(os.path.join(ROOT, rel))
        im.draft('L', (4000, 4000))   # JPEG: decode at reduced size, much less memory
        im = im.convert('L')
        w, h = im.size
        if whole:   # photo of (part of) a drawing: read the whole picture
            boxes = [im]
        elif h > w:   # portrait scan of a landscape drawing: title block is then bottom-left or top-right; read both ends
            boxes = [im.crop((0, int(h * 0.62), w, h)), im.crop((int(w * 0.45), 0, w, int(h * 0.38)))]
        else:
            boxes = [im.crop((int(w * 0.48), int(h * 0.66), w, h))]
        lines = []
        with tempfile.TemporaryDirectory() as tmp:
            for n, c in enumerate(boxes):
                c.thumbnail((1800, 1800))
                if c.width < 900:
                    c = c.resize((c.width * 2, c.height * 2))
                p = os.path.join(tmp, f'{n}.png')
                c.save(p)
                lines += [t for t in _reader.readtext(p, detail=0, paragraph=False)]
        return rel, '\n'.join(lines)
    except Exception as e:
        return rel, f'[failed: {e}]'


def do_ocr():
    con = sqlite3.connect(DB)
    # keyed by SHA-256 so renamed copies (a refined year in the file name) are not read twice
    con.execute('CREATE TABLE IF NOT EXISTS tb_ocr (sha256 TEXT PRIMARY KEY, path TEXT, text TEXT)')
    done = {h for (h,) in con.execute('SELECT sha256 FROM tb_ocr')}
    jobs, sha_of, queued = [], {}, set()
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        if not d.lower().endswith(IMAGES) or h in done or h in queued:
            continue
        sha_of[d] = h
        queued.add(h)
        if DRAWING_NAME.search(os.path.basename(d)):
            jobs.append((d, False))          # scanned drawing: title block corner
        elif d.startswith('Consoles/'):
            jobs.append((d, True))           # project photos: whole image (drawings photographed on the bench)
    log = open(os.path.join(HERE, 'logs', 'title_blocks_progress.log'), 'a', buffering=1)
    log.write(f'{len(jobs)} drawing images queued\n')
    print(f'{len(jobs)} drawing images queued', flush=True)
    with Pool(WORKERS, maxtasksperchild=40) as pool:
        for i, (rel, text) in enumerate(pool.imap_unordered(ocr_corner, jobs), 1):
            con.execute('INSERT OR REPLACE INTO tb_ocr VALUES (?,?,?)', (sha_of[rel], rel, text))
            con.commit()
            if i % 50 == 0 or i == len(jobs):
                print(f'title blocks {i}/{len(jobs)}', flush=True)
                log.write(f'title blocks {i}/{len(jobs)}\n')


# ------------------------------------------------------------------ parsing
def norm_initials(s):
    """'P.C.' -> 'PC', 'G E B' -> 'GEB', 'P MAHONEY' kept; anything else (words like USED) -> None."""
    s = re.sub(r'[^A-Za-z ]', '', s).strip().upper()
    if re.fullmatch(r'[A-Z] ?[A-Z]{3,12}', s) and ' ' in s:   # "P MAHONEY": initial + surname
        return s
    s = s.replace(' ', '')
    return s if 2 <= len(s) <= 3 else None


def parse(text, fallback_number=None):
    t = text.replace('\n', ' ')
    T = re.sub(r'\s+', ' ', t.upper())
    out = {}
    m = NUMBER.search(T) or (NUMBER.search(fallback_number.upper()) if fallback_number else None)
    if m:
        size, first, dtype, sheet = m.groups()
        first = re.sub(r'\s', '', first)
        out.update(size=size or '', number=f'{first}-{dtype}-{sheet}', dtype=dtype, dtype_name=TYPES.get(dtype, ''), sheet=sheet)
        digits = first.replace('-', '')
        if re.fullmatch(r'(?:6[89]|[789]\d)\d{3,4}', digits) and '-' not in first:
            out['job'] = digits
        elif re.fullmatch(r'[4-9]\d\d', digits):
            out['model'] = 'M' + digits
    for role, rx in ROLE.items():
        r = re.search(r'\b' + rx + r'[\s.:;,]{1,3}' + INITIALS + r'\b', T)
        ini = norm_initials(r.group(1)) if r else None
        if ini and ini not in NOISE and ini not in {'ENG', 'APP', 'CKD', 'DRN', 'RAPP', 'ISS', 'REV', 'NO', 'BY'} \
                and not re.fullmatch(r'[A-Z] ?(?:APP|ENG|CKD|DRN)', ini):
            out[role] = norm_initials(r.group(1))
    d = re.search(r'\bDATE[\s.:;]{0,3}(?:(\d{1,2})\s?)?([A-Z]{3,9})\.?\s?\'?(\d{2}|19\d\d)\b', T)
    if d and d.group(2)[:3] in MONTHS:
        y = int(d.group(3)) % 100
        out.update(year=1900 + y if y >= 60 else 2000 + y, month=MONTHS[d.group(2)[:3]], date=' '.join(filter(None, d.groups())))
    else:
        d = re.search(r'\bDATE[\s.:;]{0,3}(\d{1,2})[-/.](\d{1,2})[-/.](\d{2}|19\d\d)\b', T)
        if d:
            y = int(d.group(3)) % 100
            out.update(year=1900 + y if y >= 60 else 2000 + y, date='/'.join(d.groups()))
    i = re.search(r'\bISS(?:UE)?[\s.:;#]{0,3}(\d{1,2}|[A-Z])\b', T)
    if i:
        out['issue'] = i.group(1)
    if 'PRELIMINARY' in T:
        out['preliminary'] = 1
    # title: the longest run of plain words near the title-block labels (not the schematic's own labels)
    lab = re.search(r'\b(?:DRN|DRAWN|CKD|CHKD|WARD.?BECK|SCALE|TOLS)\b', T)
    if lab and len(T) > 400:
        T = T[max(0, lab.start() - 120): lab.end() + 200]
    words = [w for w in re.findall(r"[A-Z][A-Z&/'-]{2,}", T) if w not in NOISE and w not in out.values()
             and re.search(r'[AEIOUY]', w) and not re.search(r'(.)\1\1', w)]
    if words:
        runs, cur = [], []
        for w in re.findall(r"[A-Z0-9&/'.-]+", T):
            if w in words:
                cur.append(w)
            else:
                if cur:
                    runs.append(cur)
                cur = []
        if cur:
            runs.append(cur)
        best = max(runs, key=len)[:8] if runs else []
        if len(best) >= 2:
            out['title'] = ' '.join(best).title()
    return out


def do_parse():
    con = sqlite3.connect(DB)
    con.executescript('''
    DROP TABLE IF EXISTS title_blocks;
    CREATE TABLE title_blocks (source TEXT, sha256 TEXT, page INTEGER, number TEXT, job TEXT, model TEXT, dtype TEXT, dtype_name TEXT,
        sheet TEXT, size TEXT, title TEXT, date TEXT, year INTEGER, month INTEGER, drawn TEXT, checked TEXT, approved TEXT,
        engineer TEXT, issue TEXT, preliminary INTEGER, raw TEXT);
    DROP TABLE IF EXISTS people;
    CREATE TABLE people (initials TEXT PRIMARY KEY, name TEXT, note TEXT, drawings INTEGER, roles TEXT,
                         first_year INTEGER, last_year INTEGER);
    ''')
    cols = ['number', 'job', 'model', 'dtype', 'dtype_name', 'sheet', 'size', 'title', 'date', 'year', 'month', 'drawn',
            'checked', 'approved', 'engineer', 'issue', 'preliminary']
    n = 0
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    sources = []
    dest_of = {h: d for d, h in con.execute('SELECT dest, sha256 FROM files')}
    sha_of_dest = {d: h for h, d in dest_of.items()}
    if 'tb_ocr' in have:   # report each drawing under its current file name
        sources += [(dest_of.get(h, p), 1, t, os.path.basename(dest_of.get(h, p))) for h, p, t in
                    con.execute('SELECT sha256, path, text FROM tb_ocr')]
    for h, page, text in con.execute('SELECT d.sha256, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id'):
        if text and re.search(r'\b(DRN|DRAWN|CKD|CHKD)\b', text.upper()) and h in dest_of:
            sources.append((dest_of[h], page, text, None))
    for src, page, text, name in sources:
        tb = parse(text, name)
        if not (tb.get('number') or tb.get('drawn') or tb.get('year')):
            continue
        con.execute(f'INSERT INTO title_blocks VALUES (?,?,?,{",".join("?" * len(cols))},?)',
                    [src, sha_of_dest.get(src), page] + [tb.get(c) for c in cols] + [re.sub(r'\s+', ' ', text)[:600]])
        n += 1
    # readings by eye (WBS Photos-1-001 mapping) replace OCR rows for the same file
    pj = os.path.join(HERE, 'data', 'wbs_photos_1_001_titleblocks.json')
    if os.path.exists(pj):
        rows = [r for r in json.load(open(pj, encoding='utf-8')) if r.get('read') and r.get('folder') and r.get('name')]
        con.executemany('DELETE FROM title_blocks WHERE sha256 = ?', [(r['sha'],) for r in rows])
        for r in rows:
            rd = r['read']
            num = rd.get('drawing_number') or r.get('number')
            m = NUMBER.search((num or '').upper())
            dtype = m.group(3) if m else None
            model = r.get('code') if (r.get('code') or '').startswith('M') else None
            con.execute(f'INSERT INTO title_blocks VALUES (?,?,?,{",".join("?" * len(cols))},?)',
                        [r['folder'] + '/' + r['name'], r['sha'], 1, num, r.get('job') or rd.get('job'), model, dtype,
                         TYPES.get(dtype, '') if dtype else '', m.group(4) if m else None, rd.get('size'), rd.get('title'),
                         rd.get('date'), rd.get('year') or r.get('year'), rd.get('month'),
                         norm_initials(rd['drawn']) if rd.get('drawn') else None,
                         norm_initials(rd['checked']) if rd.get('checked') else None,
                         norm_initials(rd['approved']) if rd.get('approved') else None,
                         norm_initials(rd['engineer']) if rd.get('engineer') else None,
                         rd.get('issue'), None, 'read by eye: ' + (rd.get('description') or '')[:500]])
            n += 1
    known = json.load(open(os.path.join(HERE, 'people.json'), encoding='utf-8')).get('people', {})
    agg = {}
    for role in ('drawn', 'checked', 'approved', 'engineer'):
        for ini, y in con.execute(f'SELECT {role}, year FROM title_blocks WHERE {role} IS NOT NULL'):
            a = agg.setdefault(ini, {'n': 0, 'roles': set(), 'years': []})
            a['n'] += 1
            a['roles'].add(role)
            if y:
                a['years'].append(y)
    for ini in {i for i, a in agg.items() if a['n'] >= 2} | set(known):   # one-off readings are usually OCR noise
        a = agg.get(ini, {'n': 0, 'roles': set(), 'years': []})
        k = known.get(ini, {})
        con.execute('INSERT INTO people VALUES (?,?,?,?,?,?,?)',
                    (ini, k.get('name', ''), '; '.join(filter(None, [k.get('role', ''), k.get('source', '')])), a['n'],
                     ', '.join(sorted(a['roles'])), min(a['years']) if a['years'] else None, max(a['years']) if a['years'] else None))
    con.commit()
    print(f'{n} title blocks parsed; {len(agg)} sets of initials')
    for r in con.execute('SELECT initials, name, drawings, roles, first_year, last_year FROM people ORDER BY drawings DESC LIMIT 15'):
        print('  ', r)


if __name__ == '__main__':
    do_ocr() if MODE == 'ocr' else do_parse()
