#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""File every archive copy under its module, product, console or job, named YEAR - CODE - title, and record it all.

Stage 3 of the pipeline. It walks the archive view (WBSps.env, laid out by archive_store.py) and classifies each kept
file by its folder and name: a job number (73065, 790236: the first two digits are the year), a module code (M460,
RM405), a product (AMS2-N, POD16, microCOM ...), an advertisement, a console folder, a placed WBS Photos-1-001 drawing,
or an OCR'd scan whose text names a known device. Years come from the dates found in each file (find_dates.py), the
original file dates (file_dates.py), job numbers, the title blocks and make_dates_infer.py; undated variants borrow
their family's year. With --apply each file is hard-linked into OUT_ROOT with a .md note beside it (module notes in
OCR/), and the database tables are rebuilt. OUT_ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the
site root):
  2026/Modules/<CATEGORY>/<Mxxx>/<KIND>/<YEAR - Mxxx - title.ext> + OCR/<same name>.md   (KIND: tools/module_layout.py)
  2026/Products/<SERIES>/<model>/...,  2026/Consoles/Models/<model>/...
  2026/Consoles/<decade>/<job# - name>/<YEAR - job# - title.ext> + <same name>.md
  2026/Consoles/<decade or _undated>/<console name>/...,  2026/ADVERTISEMENTS/...,  2026/DOCUMENTS/...
2026/Modules/<CAT>/<M> are links to the module repos in Github.WardBeckSystems/MODULES/..., so module files land in
their repo; a code with no repo gets a plain folder there.

Reads:   ARCHIVE_DIR (WBSps.ca/WBSps.env), DB tables documents, pages, dates, file_mtimes, prices, title_blocks,
         2026/Engineering/Scans/*/scans.db, data/inferred_years.json, data/wbs_photos_1_001_titleblocks.json,
         projects.json (here), tools/pipeline/manual_inventory.json
Writes:  with --apply: files + .md notes under OUT_ROOT; DB tables modules, jobs, job_modules, files, projects (dropped
         and rebuilt), documents.path for PDFs. --db-only: the tables, no files. Neither: a plan printed, nothing written
Status:  active (run_all.sh; scan_one.py imports products_in, codes_in, device_folder, category, safe)
Rerun:   yes, run_all.sh moves the old Products/Consoles/ADVERTISEMENTS/DOCUMENTS/PHOTOS trees aside first; existing
         names get " (2)"; notes are overwritten
Needs:   standard library; tools/module_layout.py

Usage:
    python3 tools/pipeline/build.py --help
    python3 tools/pipeline/build.py WBSps.env 2026 tools/pipeline/wbs_timeline.db --dry-run   # the plan only (hashes the whole view)
    python3 tools/pipeline/build.py WBSps.env 2026 tools/pipeline/wbs_timeline.db --apply     # file everything, rebuild tables

Tutorial:
    1. Do not run --apply by hand on a live tree: run_all.sh lays out the view, sets the old trees aside, runs this,
       then carries module repos and RTO-144 sheets over and settles every original (archive_store.py).
    2. Run without --apply first: read "files to copy", "modules dated" and "by top folder" against the last run_all.log.
    3. A file in the wrong place: fix the rule here (CATEGORIES, PRODUCT_SERIES, PLACED data, projects.json), not the tree.

Related: tools/pipeline/run_all.sh, tools/pipeline/archive_store.py, tools/pipeline/find_dates.py, tools/module_layout.py
"""
import argparse, glob, hashlib, json, os, re, shutil, sqlite3, sys
from collections import defaultdict, Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ARCHIVE = ROOT = DB = ''   # set by main() from the command line
APPLY = DB_ONLY = False    # DB_ONLY: fill the database tables without copying files

KEEP_EXT = {'.pdf', '.jpg', '.jpeg', '.png', '.gif', '.tif', '.tiff', '.bmp', '.doc', '.docx', '.wpd', '.wp',
            '.xls', '.xlsx', '.dwg', '.dxf', '.cdr', '.psd', '.pcb', '.brd', '.dsn', '.txt', '.rtf', '.ai', '.eps'}
SKIP_PATH = re.compile(r'/forum/|/attachments/|/gallery|/compiled/|Datasheets for Small Parts|WBS-INVENTORY', re.I)
CONSOLE_NAME = re.compile(r'\b([LTR]\d{3,4}[A-Z]?|ST\s?\d{0,4}|R2K|RM\d{3})\b', re.I)
YEAR_IN_NAME = re.compile(r'(?<!\d)(19[6-9]\d)(?!\d)')
HEXISH = re.compile(r'[0-9a-f]{12,}', re.I)

CODE = re.compile(r'(?<![A-Z0-9])(R?M)\s?(\d{3,4})([A-Z]{0,3})(?![A-Z0-9])', re.I)
RANGE = re.compile(r'(?<![A-Z0-9])(R?M)(\d{3,4})([A-Z]{0,3})\s?[-/]\s?M?(\d{3,4})([A-Z]{0,3})(?![A-Z0-9])', re.I)
BARE = re.compile(r'WBS\s+(\d{3})([A-Z]?)(?![A-Z0-9])', re.I)
JOB = re.compile(r'(?<![A-Za-z\d.])((?:6[89]|[789]\d))-?(\d{3,4})(?!\d)')
# module drawing numbers: B463-04-024, 463-02-007, 4-127-06-001 is a sub-assembly (ignored)
DRAWING = re.compile(r'(?<![\d-])[A-Z]?\s?([4-6]\d\d)[-_ ]0[1-9][-_ ]\d{3}', re.I)

# fallback rules; the categories themselves follow the folder names in PUBLIC/RAW Photos
CATEGORIES = {
    'INPUT-PRE-AMPS': r'M441\w*|M460\w*|M461\w*|M470\w*|M471\w*|M480\w*|M490\w*|M520\w*|M521\w*',
    'FILTERS': r'M402\w*|M404\w*|M462\w*|M464|M472\w*|M522\w*|M562\w*|M564|M922',
    'DYNAMICS': r'M406\w*|M415|M465\w*|M466\w*|M467|M567|M8207',
    'METER': r'R?M40[15]\w*|M433|M434|M435|M436\w*|M445',
    'MONITORING': r'M412|M413|M451|M452|M475\w*|M482\w*|M495|M525',
    'POWER': r'M128|M207|M485\w*|M611\w*|M624|M625\w*|M628|M632|M648',
    'LOGIC': r'M201|M202',
    'COMPUTERS': r'M524\w*|M526|M5200\w*|M5201',
    'ROUTING': r'M126|M454|M455|M456\w*|M457\w*|M459|M468\w*|M498\w*|M538\w*|M557|M559\w*|M568\w*',
    'COMMUNICATION': r'M494|M529|M7\d\d\w*|M7\d\d\d\w*|M751\w*|M812\w*',
    'SUMMING': r'M166\w*|M450\w*|M463\w*|M473\w*|M477|M479|M484|M487|M497\w*|M523|M527|M528',
    'AMPLIFIERS': r'M124|M411|M453\w*|M481\w*|M6\d\d\w*|M8\d\d\w*|M8\d\d\d\w*',
}
# M-numbered console models (not plug-in modules)
CONSOLE_MODEL = re.compile(r'R?M1[0-1]\d\d\w*|M1204\w*|M2\d\d\d\w*|RM450|L\d{4}[A-Z]?|ST\d{3,4}[A-Z]?|T1202[A-Z]?|R2K|R[12]\d00')
# later product lines (1990s-2026), filed under 2026/Products/<SERIES>/<model>/
# console folders with no job number, dated by make_dates_infer.py (data/inferred_years.json) on the previous run
INFERRED = {}   # filled by load_data()

PRODUCT_SERIES = [
    ('OPENGEAR', r'(?:D|M|AV|AA)62\d\d[A-Z]{0,2}(?:-3G)?'),
    ('8200 SERIES', r'(?:D|M|MF)82\d\d[A-Z]?'),
    ('MICRO SERIES', r'micro(?:AMP|Driver|MATCH|COM(?: II)?)'),
    ('PODS', r'POD\d{1,2}[A-Z]?'),
    # networked audio (2016-2021): before METERING so AMS2-N, 32ME-N and MLC8-N are not folded into AMS2, 32ME, MLC8
    ('RAVENNA AES67', r'AMS2-N|AMS8-1AN|AMS222|32ME-N|MLC8-N|pre\s?MO[- ]?(?:A1|22[12])'),
    ('METERING', r'AMS\d{1,2}(?:-\d{1,2})?(?:[A-Z]{1,4})?|MLC\d[A-Z]?|VMS\d\d|XTM\d|DMS\d|AMX\d[A-Z]?|AIP\d|SLM|32ME(?:-AES)?|MP[1-4]'),
    ('BUDDIES', r'AB[BS]\d'),
    ('RTO', r'RTO-?144'),
    ('OTHER SOLUTIONS', r'RA24|J8248Q|QTP'),
]
PRODUCT_RX = re.compile(r'(?<![A-Za-z0-9])(' + '|'.join(rx for _, rx in PRODUCT_SERIES) + r')(?![A-Za-z0-9])', re.I)


def products_in(text):
    out = []
    for m in PRODUCT_RX.finditer(text):
        c = m.group(1)
        if c.lower().startswith('micro'):   # one spelling per micro-series product (microcom / MICROCOM -> microCOM)
            base = re.sub(r'\s+', ' ', c.lower())
            c = {'microamp': 'microAMP', 'microdriver': 'microDriver', 'micromatch': 'microMATCH',
                 'microcom': 'microCOM', 'microcom ii': 'microCOM II'}.get(base, c)
        elif c.lower().startswith('pre'):   # preMO A1, PreMo-222 -> preMO-A1, preMO-222; a bare "PREmo" names nothing
            c = 'preMO-' + re.search(r'(A1|22[12])$', c.upper()).group(1)   # (the NAB "Merchandise 1 - PREmo" shelf is one of everything)
        else:
            c = c.upper()
        c = 'RTO-144' if c.startswith('RTO') else c
        if c not in out:
            out.append(c)
    return out


def product_series(code):
    return next((name for name, rx in PRODUCT_SERIES if re.fullmatch(rx, code, re.I)), None)


def fam_key(code):
    m = re.match(r'[A-Za-z]*\d+', code)
    return m.group() if m else code


def device_folder(code, cat):
    if cat == 'CONSOLE':
        return os.path.join('Consoles', 'Models', code)
    if cat in dict(PRODUCT_SERIES):
        return os.path.join('Products', cat, code)
    return os.path.join('Modules', cat, code)
HINT_FOLDERS = {'INPUT-PRE-AMPS': 'INPUT-PRE-AMPS', 'FILTERS': 'FILTERS', 'DYNAMICS': 'DYNAMICS', 'METER': 'METER',
                'MONITORING': 'MONITORING', 'POWER': 'POWER', 'LOGIC': 'LOGIC', 'COMPUTERS': 'COMPUTERS',
                'ROUTING': 'ROUTING', 'SUMMING': 'SUMMING', 'COMMUNICATION': 'COMMUNICATION',
                'COMMUNICATION-SOLUTIONS': 'COMMUNICATION', 'AMPLIFIERS': 'AMPLIFIERS'}
HINTS = {}   # code -> category, filled from PUBLIC/RAW Photos by load_hints()


def load_data():
    """The console folders make_dates_infer.py dated, and the WBS Photos-1-001 drawings placed by their title blocks."""
    inf = os.path.join(HERE, 'data', 'inferred_years.json')
    if os.path.exists(inf):
        with open(inf, encoding='utf-8') as f:
            INFERRED.update(json.load(f).get('console_folders', {}))
    pj = os.path.join(HERE, 'data', 'wbs_photos_1_001_titleblocks.json')
    if os.path.exists(pj):
        with open(pj, encoding='utf-8') as f:
            for r in json.load(f):
                if r.get('sha') and r.get('folder') and r.get('name') and not r.get('in2026'):
                    PLACED[r['sha']] = r


def load_hints():
    raw = os.path.join(ARCHIVE, 'PUBLIC', 'RAW Photos')
    for d in sorted(os.listdir(raw)) if os.path.isdir(raw) else []:
        cat = HINT_FOLDERS.get(d.upper())
        if d.upper() == 'CONSOLES':
            cat = 'CONSOLE'
        if not cat:
            continue
        for sub in os.listdir(os.path.join(raw, d)):
            for code in codes_in(sub):
                # a specific category beats AMPLIFIERS, which your folders use as a catch-all
                if code not in HINTS or HINTS[code] == 'AMPLIFIERS':
                    HINTS[code] = cat


def category(code):
    if code in HINTS:
        return HINTS[code]
    if CONSOLE_MODEL.fullmatch(code):
        return 'CONSOLE'
    if product_series(code):
        return product_series(code)
    return next((c for c, rx in CATEGORIES.items() if re.fullmatch(rx, code)), 'UNSORTED')


def codes_in(text):
    found = []
    for m in RANGE.finditer(text):
        p, a, sa, b, sb = m.groups()
        found += [f'{p}{a}{sa}'.upper(), f'{p}{b}{sb}'.upper()]
    for m in CODE.finditer(text):
        found.append(''.join(m.groups()).upper().replace(' ', ''))
    for m in BARE.finditer(text):
        found.append(f'M{m.group(1)}{m.group(2)}'.upper())
    out = []
    for c in found:
        c = re.sub(r'(?<=\d)(?:TMP|WRK|BAK|OLD)$', '', c)   # M920TMP / M920WRK are working copies of M920
        if int(re.search(r'\d+', c).group()) >= 100 and c not in out:
            out.append(c)
    return out


def jobs_in(name):
    if HEXISH.search(name):
        return []
    return [m.group(1) + m.group(2) for m in JOB.finditer(name)]


def job_year(job):
    return 1900 + int(job[:2])


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def safe(s):
    s = re.sub(r'[\\/:*?"<>|]+', '-', s)
    return re.sub(r'\s+', ' ', s).strip(' .-')


def title_of(stem, code):
    t = re.sub(r'^Ward-Beck Systems - ', '', stem)
    t = t.replace(' - www.WBSps.ca', '')
    t = re.sub(r'\(\d+\)$', '', t).strip()
    t = re.sub(r'^(?:WBS\s*-?\s*)?' + re.escape(code) + r'\b\s*[-–_ ]*\s*', '', t, flags=re.I)
    return safe(t) or 'file'


def job_name(folder, job):
    n = re.sub(r'\b' + job[:2] + r'-?' + job[2:] + r'\b', '', folder)
    n = re.sub(r'^(?:BIG|WBS)\b|\b(?:BIG|WBS)$', '', n.strip(' -'), flags=re.I)
    return safe(n)


# ---------------------------------------------------------------- classify every archive file
OCR_PATHS, PEER_SCANS, PEER_TITLES = set(), {}, {}
# WBS Photos-1-001: title blocks found by software and read by eye (another session); placements keyed by sha256
PLACED = {}   # filled by load_data()
DRAWING_JOB = re.compile(r'(?<![\d])((?:6[89]|[789]\d)\d{3,4})\s?[-_.]\s?0[1-9]\s?[-_.]\s?\d{3}(?!\d)')


ENGINEERING_EXT = {'.pcb', '.brd', '.dsn', '.sch', '.dwg', '.dxf', '.plt', '.eps', '.cdr', '.wp', '.wpd', '.net', '.lib',
                   '.txt', '.doc', '.psd', '.ai'}


def project_of(parts):
    """Name of the console / project folder a file sits in ('REN TV Console'), or ''. Job-numbered folders are jobs."""
    for i, p in enumerate(parts):
        if re.fullmatch(r'(?:WBSps - )?CONSOLES?', p, re.I) and i + 1 < len(parts):
            cand = parts[i + 1]
        elif re.search(r'\bconsole\b', p, re.I) and not re.fullmatch(r'(?:WBSps - )?CONSOLES?', p, re.I):
            cand = p
        else:
            continue
        if jobs_in(cand) or re.fullmatch(r'\d{4}-\d{4}', cand) or re.match(r'\d{3,5}[-_ ]\d\d[-_ ]\d{3}', cand):
            return ''   # job folders are jobs; decade folders and drawing-number folders are not projects
        name = re.sub(r'-\d{8}T\d{6}Z(?:-\d+)+$', '', cand)   # Google Drive download suffix
        name = re.sub(r'^(?:(?:XXX|BIG|WBS|Archived|Done)\s*-?\s*)+', '', name, flags=re.I).strip(' -')
        return safe(name)
    return ''


def project_key(name):
    """'Renaisance', 'Renaisance Console' and 'WBS renaisance console' are one project."""
    return re.sub(r'\b(?:wbs|console|consoles|done|archived)\b|[^a-z0-9]', '', name.lower())


def classify():
    files = []
    for root, dirs, names in os.walk(ARCHIVE):
        rel_root = os.path.relpath(root, ARCHIVE)
        if SKIP_PATH.search('/' + rel_root + '/'):
            dirs[:] = []
            continue
        parts = [] if rel_root == '.' else rel_root.split(os.sep)
        for fn in names:
            stem, ext = os.path.splitext(fn)
            if ext.lower() not in KEEP_EXT or fn.lower().endswith(('.meta.json', '.exif.json', '.ocr.json')):
                continue
            rec = {'src': os.path.join(rel_root, fn) if parts else fn, 'stem': stem, 'ext': ext.lower(),
                   'project': project_of(parts)}
            folder_job = next(((j, parts[i]) for i in range(len(parts) - 1, -1, -1) for j in jobs_in(parts[i])), None)
            file_codes = products_in(stem) or codes_in(stem)
            folder_codes = next((products_in(p) or codes_in(p) for p in reversed(parts) if products_in(p) or codes_in(p)), [])
            file_jobs = jobs_in(stem)
            console_idx = next((i for i, p in enumerate(parts) if p.lower() == 'consoles'), None)
            ad_idx = next((i for i, p in enumerate(parts) if p.upper() == 'ADVERTISEMENTS'), None)
            if ad_idx is not None:
                sub = os.sep.join(parts[ad_idx + 1:])
                rec.update(kind='ad', key=sub, refs=file_codes + folder_codes,
                           ad_jobs=file_jobs + [j for p in parts[ad_idx + 1:] for j in jobs_in(p)])
                files.append(rec)
                continue
            if folder_job:
                rec.update(kind='job', key=folder_job[0], job_folder=folder_job[1])
            elif file_codes:
                rec.update(kind='module', key=file_codes[0], also=file_codes[1:])
            elif folder_codes:
                rec.update(kind='module', key=folder_codes[0], also=folder_codes[1:])
            elif file_jobs:
                rec.update(kind='job', key=file_jobs[0], job_folder='')
            elif console_idx is not None and console_idx + 1 < len(parts):
                rec.update(kind='console', key=safe(parts[console_idx + 1]))
            elif parts and parts[0] == 'WBS Photos-1-001':
                rec.update(kind='photo', key='')   # placed from the title-block mapping in main(), else dropped
                files.append(rec)
                continue
            elif os.path.join(ARCHIVE, rec['src']) in OCR_PATHS or rec['src'] in PEER_SCANS:
                # an OCR'd scan; it is kept only if its text names a known device or project (decided in main)
                rec.update(kind='doc', key=os.sep.join(parts[-2:]) if len(parts) >= 2 else (parts[0] if parts else 'scans'),
                           refs=file_codes + folder_codes, ad_jobs=file_jobs)
                files.append(rec)
                continue
            else:
                continue
            if rec['kind'] == 'module':
                rec['job_hint'] = file_jobs[0] if file_jobs else None
            if rec['kind'] == 'job':   # modules referenced by drawing number or code inside a job
                rec['refs'] = sorted({f'M{d}' for d in DRAWING.findall(stem)} | set(file_codes))
            files.append(rec)
    return files


# ---------------------------------------------------------------- years
def doc_years(con):
    """sha256 -> (year, kind, raw) of the earliest strong date in that document."""
    out = {}
    q = '''SELECT d.sha256, t.year, t.kind, t.raw, t.score FROM dates t JOIN documents d ON d.id = t.doc_id
           WHERE t.score >= 2 ORDER BY t.score DESC, t.year'''
    best = {}
    for h, y, k, raw, s in con.execute(q):
        cur = best.get(h)
        if cur is None or (s, -y) > (cur[3], -cur[0]):
            best[h] = (y, k, raw, s)
    for h, (y, k, raw, s) in best.items():
        out[h] = (y, k, raw)
    return out


def main():
    global ARCHIVE, ROOT, DB, APPLY, DB_ONLY
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('archive', help='the archive view, WBSps.ca/WBSps.env')
    ap.add_argument('root', help='the pipeline working tree to file into, WBSps.ca/2026')
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('--apply', action='store_true', help='link the files, write the notes, rebuild the tables')
    ap.add_argument('--db-only', action='store_true', help='rebuild the tables only, no files')
    ap.add_argument('--dry-run', action='store_true', help='print the plan only (the default without --apply)')
    a = ap.parse_args()
    ARCHIVE, ROOT, DB = a.archive, a.root, a.db
    APPLY, DB_ONLY = a.apply and not a.dry_run, a.db_only and not a.dry_run
    con = sqlite3.connect(DB)
    load_data()
    load_hints()
    OCR_PATHS.update(p for (p,) in con.execute("SELECT path FROM documents WHERE category = 'media'"))
    for peer in glob.glob(os.path.join(ROOT, 'Engineering', 'Scans', '*', 'scans.db')):
        # wbsPS-NOT UPLOADED etc., OCR'd by the Engineering/Scans tools; meta.source = folder relative to WBSps.env
        try:
            pc = sqlite3.connect(f'file:{peer}?mode=ro', uri=True)
            src = pc.execute("SELECT value FROM meta WHERE key = 'source'").fetchone()
            if not src:
                print('  skip', peer, '(no meta.source yet)')
                continue
            cols = [c[1] for c in pc.execute('PRAGMA table_info(scans)')]
            fn_col = 'filename' if 'filename' in cols else "''"
            for r, h, t, conf, homes, home, fname in pc.execute(
                    f'SELECT rel, sha256, text, confidence, homes, home, {fn_col} FROM scans'):
                if conf in ('manual', 'high', 'medium'):
                    hs = [x for x in (json.loads(homes) if homes else []) if x] or ([home] if home else [])
                    PEER_SCANS[os.path.join(src[0], r)] = (h, t or '', hs)
                    if fname:   # their title-block based name: keep the title part, our YEAR - CODE prefix
                        stem = os.path.splitext(fname)[0]
                        PEER_TITLES[h] = re.sub(r'^(?:\d{4}|19xx)\s-\s[^-]+?\s-\s', '', stem)
        except sqlite3.Error as e:
            print('  Engineering/Scans not readable yet:', e)
    files = classify()
    print(f'{len(files)} archive files matched: ' + ', '.join(f'{k}={v}' for k, v in Counter(f["kind"] for f in files).items()))

    for f in files:
        f['sha'] = sha(os.path.join(ARCHIVE, f['src']))
    files = [f for f in files if f['kind'] != 'photo' or f['sha'] in PLACED]
    for f in files:   # a placed drawing belongs to the model / job whose folder it was placed in
        pl = PLACED.get(f['sha'])
        if not pl:
            continue
        parts = pl['folder'].split('/')
        if len(parts) >= 3 and (parts[0] in ('Modules', 'Products') or parts[:2] == ['Consoles', 'Models']):
            f.update(kind='module', key=parts[2], job_hint=None)
        elif len(parts) >= 3 and parts[0] == 'Consoles' and re.match(r'\d{5,6}\b', parts[2]):
            f.update(kind='job', key=re.match(r'(\d{5,6})', parts[2]).group(1), job_folder=parts[2],
                     refs=sorted(set(codes_in(f['stem']))))
    dyear = doc_years(con)
    mtime = {}   # sha -> earliest original modification year from the Downloads copies (file_dates.py)
    if con.execute("SELECT name FROM sqlite_master WHERE name='file_mtimes'").fetchone():
        for h, y, mt in con.execute('SELECT sha256, MIN(year), MIN(mtime) FROM file_mtimes GROUP BY sha256'):
            if y and y < 2010:
                mtime[h] = (y, mt[:10])

    # job metadata
    jobs = {}
    for f in files:
        if f['kind'] != 'job':
            continue
        j = jobs.setdefault(f['key'], {'job': f['key'], 'year': job_year(f['key']), 'names': Counter(), 'refs': Counter(), 'files': 0})
        if f['job_folder']:
            j['names'][job_name(f['job_folder'], f['key'])] += 1
        j['refs'].update(f['refs'])
        j['files'] += 1
    for j in jobs.values():
        names = [n for n, _ in j['names'].most_common() if n]
        j['name'] = names[0] if names else ''

    # job numbers listed in the physical manual inventory (tools/pipeline/manual_inventory.json)
    inv_path = os.path.join(HERE, 'manual_inventory.json')
    if os.path.exists(inv_path):
        with open(inv_path, encoding='utf-8') as fh:
            inventory = json.load(fh)
        for r in inventory:
            item = r.get('item', '')
            for m in re.finditer(r'(?<!\d)((?:6[89]|[789]\d)\d{3,4})(?!\d)', item):
                j = m.group(1)
                jj = jobs.setdefault(j, {'job': j, 'year': job_year(j), 'names': Counter(), 'refs': Counter(), 'files': 0, 'name': ''})
                if not jj['name']:
                    jj['name'] = safe(re.sub(r'(?:PROJECT|PRO\.?\s*NO\.?|#)?\s*' + j, '', item, flags=re.I))[:70]
                jj['refs'].update(c for c in codes_in(item))

    # curated project register (projects.json): client names, plus which files document which jobs
    register = {}
    reg_path = os.path.join(HERE, 'projects.json')
    if os.path.exists(reg_path):
        with open(reg_path, encoding='utf-8') as fh:
            register = json.load(fh).get('projects', {})
    reg_sources = defaultdict(set)
    for j, r in register.items():
        jj = jobs.setdefault(j, {'job': j, 'year': job_year(j), 'names': Counter(), 'refs': Counter(), 'files': 0, 'name': ''})
        jj['name'] = r.get('client') or jj['name']
        jj['register'] = r
        if r.get('source'):
            reg_sources[r['source']].add(j)

    # ads: devices named in the file name, folder or OCR text
    ocr_text = defaultdict(str)
    for h, t in con.execute('SELECT d.sha256, p.text FROM pages p JOIN documents d ON d.id = p.doc_id'):
        ocr_text[h] += ' ' + (t or '')
    for rel, (h, t, _) in PEER_SCANS.items():
        ocr_text[h] += ' ' + t
    price_codes = defaultdict(set)
    if con.execute("SELECT name FROM sqlite_master WHERE name='prices'").fetchone():
        for h, code in con.execute("SELECT sha256, code FROM prices WHERE kind = 'list price'"):
            price_codes[h].add(code)
    for f in files:
        if f['kind'] not in ('ad', 'doc'):
            continue
        text = ocr_text.get(f['sha'], '')
        # job numbers only from names or drawing numbers: phone numbers in ad text look like job numbers
        f['ad_jobs'] = sorted(set(f['ad_jobs']) | (set(DRAWING_JOB.findall(text)) if f['kind'] == 'doc' else set()))
        f['text_codes'] = codes_in(text) + products_in(text) + sorted(price_codes.get(f['sha'], ()))
        f['price_list'] = f['sha'] in price_codes
        reg_jobs = reg_sources.get(os.path.basename(f['src']), set())
        if reg_jobs:   # a curated source (e.g. the client title-block ad): it is about these projects, not a module
            f['ad_jobs'] = sorted(set(f['ad_jobs']) | reg_jobs)
            f['text_codes'] = []
            f['refs'] = []
        peer_homes = PEER_SCANS.get(f['src'], (None, None, []))[2]
        f['refs'] = list(f['refs']) + [x for x in peer_homes if not re.fullmatch(r'\d{5,6}', x)]
        f['ad_jobs'] = sorted(set(f['ad_jobs']) | {x for x in peer_homes if re.fullmatch(r'\d{5,6}', x)})
        for j in f['ad_jobs']:   # serial numbers that only appear on ads still go on the timeline
            jobs.setdefault(j, {'job': j, 'year': job_year(j), 'names': Counter(), 'refs': Counter(), 'files': 0, 'name': ''})

    # module years: earliest strong date in own docs, else earliest job using it
    mod_evidence = defaultdict(list)    # code -> [(year, source, detail)]
    for f in files:
        if f['kind'] == 'module' and f['sha'] in dyear:
            y, k, raw = dyear[f['sha']]
            mod_evidence[f['key']].append((y, k, f'"{raw}" in {f["src"]}'))
        if f['kind'] == 'module' and f.get('job_hint'):
            mod_evidence[f['key']].append((job_year(f['job_hint']), 'drawing job number', f'{f["job_hint"]} in {f["src"]}'))
        if f['kind'] == 'module' and f['sha'] in mtime and f['ext'] in ENGINEERING_EXT:
            y, d = mtime[f['sha']]
            mod_evidence[f['key']].append((y, 'original file date', f'saved {d}: {f["src"]}'))
    used_in = defaultdict(set)
    for j in jobs.values():
        for code in j['refs']:
            used_in[code].add(j['job'])
    modules = {}
    known = {f['key'] for f in files if f['kind'] == 'module'}
    for f in files:
        if f['kind'] in ('ad', 'doc'):   # OCR noise can look like a code, so only keep codes that exist elsewhere
            f['refs'] = sorted((set(f['refs']) | set(f['text_codes'])) & known if f['kind'] == 'doc'
                               else set(f['refs']) | (set(f['text_codes']) & known))
    files = [f for f in files if f['kind'] != 'doc' or f['refs'] or f['ad_jobs']]   # unrelated scans stay in the archive
    for f in files:
        if f['kind'] == 'doc':
            for j in f['ad_jobs']:
                jobs.setdefault(j, {'job': j, 'year': job_year(j), 'names': Counter(), 'refs': Counter(), 'files': 0, 'name': ''})
    for code in known | set(used_in) | {c for f in files if f['kind'] == 'ad' for c in f['refs']}:
        ev = sorted(mod_evidence.get(code, []))
        jobs_using = sorted(used_in.get(code, []), key=job_year)
        if ev:
            year, source, detail = ev[0]
            conf = 'high' if source in ('labelled', 'copyright', 'manual_issue', 'drawing job number') else 'medium'
        elif jobs_using:
            year, source, detail, conf = job_year(jobs_using[0]), 'used in job', f'job {jobs_using[0]}', 'low (in use by)'
        else:
            year, source, detail, conf = None, '', '', ''
        modules[code] = {'code': code, 'category': category(code), 'year': year, 'year_source': source,
                         'year_detail': detail, 'confidence': conf, 'used_in_jobs': jobs_using,
                         'all_years': sorted({e[0] for e in ev})}

    # undated variants borrow the earliest year of their number family (M402 <- M402B), marked as such
    family = defaultdict(list)
    for m in modules.values():
        if m['year'] and m['confidence'] != 'family':
            family[fam_key(m['code'])].append((m['year'], m['code']))
    for m in modules.values():
        fam = sorted(family.get(fam_key(m['code']), []))
        if not m['year'] and fam:
            m.update(year=fam[0][0], year_source='family', year_detail=f'from {fam[0][1]}', confidence='family')

    # destinations
    plan, seen, extra = [], defaultdict(set), []

    # title blocks read from drawings (title_blocks.py): files are named after them, as the drawing itself is
    tb_name = {}
    if con.execute("SELECT name FROM sqlite_master WHERE name='title_blocks'").fetchone() and \
            'sha256' in [r[1] for r in con.execute('PRAGMA table_info(title_blocks)')]:
        for h, number, title in con.execute('SELECT sha256, number, title FROM title_blocks WHERE page = 1 AND sha256 IS NOT NULL'):
            good_title = title if title and len(re.findall(r'[A-Za-z]{3,}', title)) >= 2 else ''
            if number or good_title:
                tb_name.setdefault(h, safe(' - '.join(x for x in (number, good_title.upper() if good_title else '') if x)))

    def add(f, folder, label, year, ysrc):
        if f['sha'] in seen[folder]:
            return   # identical file already going to this folder
        seen[folder].add(f['sha'])
        title = safe(PEER_TITLES.get(f['sha'], '')) or (tb_name.get(f['sha']) if f['ext'] not in ('.pdf', '.docx', '.doc') else None)
        name = f'{year or "19xx"} - {label} - {title or title_of(f["stem"], label.split(" ")[0])}'
        plan.append({**f, 'folder': folder, 'year': year, 'year_source': ysrc, 'name': name})
    for f in files:
        pl = PLACED.get(f['sha'])
        if pl:
            folder = pl['folder']
            if f['sha'] not in seen[folder]:
                seen[folder].add(f['sha'])
                plan.append({**f, 'folder': folder, 'year': pl.get('year'),
                             'year_source': pl.get('year_source') or 'title block (read by eye)',
                             'name': os.path.splitext(pl['name'])[0], 'placed': pl})
            continue
        if f['kind'] == 'module':
            m = modules[f['key']]
            is_console = m['category'] == 'CONSOLE'
            own = dyear.get(f['sha'])
            mt = mtime.get(f['sha'])
            year = own[0] if own else mt[0] if mt else (job_year(f['job_hint']) if f.get('job_hint') else m['year'])
            ysrc = (f'found in this file: "{own[2]}"' if own else
                    f'original file date {mt[1]}' if mt else
                    f'job number {f["job_hint"]} in file name' if f.get('job_hint') else
                    f'module estimate ({m["year_source"]})' if m['year'] else 'unknown')
            folder = device_folder(f['key'], m['category'])
            label = f['key']
        elif f['kind'] == 'job':
            j = jobs[f['key']]
            year, ysrc = j['year'], f'job number {f["key"]} (first two digits = year)'
            decade = f'{year // 10 * 10}-{year // 10 * 10 + 9}'
            folder = os.path.join('Consoles', decade, safe(f'{f["key"]} - {j["name"]}' if j['name'] else f['key']))
            label = f['key']
        elif f['kind'] in ('ad', 'doc'):
            own = dyear.get(f['sha'])
            ny = YEAR_IN_NAME.search(f['stem'] + ' ' + f['key'])
            if own:
                year, ysrc = own[0], f'found in this ad: "{own[2]}"'
            elif f['ad_jobs']:
                year, ysrc = job_year(f['ad_jobs'][0]), f'job number {f["ad_jobs"][0]}'
            elif ny:
                year, ysrc = int(ny.group(1)), 'year in file name'
            else:
                year, ysrc = None, 'unknown'
            folder = os.path.join('ADVERTISEMENTS' if f['kind'] == 'ad' else 'DOCUMENTS', f['key'])
            label = 'PRICE LIST' if f.get('price_list') else 'AD' if f['kind'] == 'ad' else 'DOC'
            # a copy goes to every device the ad is about
            for code in f['refs']:
                m = modules[code]
                dev = device_folder(code, m['category'])
                extra.append((f, dev, f'{code} - {label}', year, ysrc))
            for j in f['ad_jobs']:
                jj = jobs[j]
                decade = f'{jj["year"] // 10 * 10}-{jj["year"] // 10 * 10 + 9}'
                extra.append((f, os.path.join('Consoles', decade, safe(f'{j} - {jj["name"]}' if jj['name'] else j)),
                              f'{j} - {label}', year, ysrc))
        else:
            mt = mtime.get(f['sha'])
            year, ysrc = (mt[0], f'original file date {mt[1]}') if mt else (None, 'unknown')
            iy = INFERRED.get(f['key'])   # dated by make_dates_infer.py on an earlier run: filed by decade, not _undated
            folder = os.path.join('Consoles', f'{iy["year"] // 10 * 10}-{iy["year"] // 10 * 10 + 9}', f['key']) if iy \
                else os.path.join('Consoles', '_undated', f['key'])
            if iy and not year:
                year, ysrc = iy['year'], f'inferred: {iy["how"]}'
            cm = CONSOLE_NAME.search(f['key'])
            label = cm.group(1).upper().replace(' ', '') if cm else f['key'][:24]
        add(f, folder, label, year, ysrc)
    for f, folder, label, year, ysrc in extra:
        add(f, folder, label, year, ysrc)

    # unique file names per folder
    used = defaultdict(set)
    for p in plan:
        base, n = p['name'], 2
        while (p['name'] + p['ext']).lower() in used[p['folder']]:
            p['name'] = f'{base} ({n})'
            n += 1
        used[p['folder']].add((p['name'] + p['ext']).lower())

    print(f'{len(plan)} files to copy after removing duplicates; '
          f'{sum(1 for m in modules.values() if m["year"])}/{len(modules)} modules dated; {len(jobs)} jobs')
    print('by top folder:', Counter('/'.join(p['folder'].replace(os.sep, '/').split('/')[:2]) for p in plan).most_common())
    size = sum(os.path.getsize(os.path.join(ARCHIVE, p['src'])) for p in plan)
    print(f'total size {size / 2**30:.2f} GiB')
    if not (APPLY or DB_ONLY):
        return

    # ------------------------------------------------------------ write files + sidecars
    pages = {h: n for h, n in con.execute('SELECT sha256, pages FROM documents')}
    created = {h: c for h, c in con.execute('SELECT sha256, pdf_creation_date FROM documents')}
    mentions = defaultdict(list)
    for h, y, k, raw, ctx in con.execute('SELECT d.sha256, t.year, t.kind, t.raw, t.context FROM dates t '
                                         'JOIN documents d ON d.id = t.doc_id WHERE t.score >= 2 ORDER BY t.year'):
        mentions[h].append((y, k, raw, ctx))
    sys.path.insert(0, os.path.dirname(HERE))   # tools/
    from module_layout import kind_of, note_for   # module folders: SCHEMATICS/ MECHANICAL/ … and every note in OCR/
    for p in plan:
        d = os.path.join(ROOT, p['folder'])
        if p['folder'].replace(os.sep, '/').startswith('Modules/'):
            d = os.path.join(d, kind_of(p['name'] + p['ext'], 'WBSps.env/' + p['src'], (), os.path.join(ARCHIVE, p['src'])))
        if not DB_ONLY:
            os.makedirs(d, exist_ok=True)
        dst = os.path.join(d, p['name'] + p['ext'])
        note = note_for(dst)
        nd = os.path.dirname(note)
        p['dest'] = os.path.relpath(dst, ROOT)
        if DB_ONLY:
            continue
        try:   # a hard link: 2026 is the archive's master copy, and the view in WBSps.env links to the same bytes
            os.link(os.path.join(ARCHIVE, p['src']), dst)
        except OSError:
            shutil.copy2(os.path.join(ARCHIVE, p['src']), dst)
        lines = [f'# {p["name"]}{p["ext"]}', '',
                 f'- **Year:** {p["year"] or "unknown"} ({p["year_source"]})']
        if p['kind'] == 'module':
            m = modules[p['key']]
            lines += [f'- **Module:** {p["key"]}', f'- **Category:** {m["category"]}',
                      f'- **Module year estimate:** {m["year"] or "unknown"} — {m["year_source"]} {m["year_detail"]}'.rstrip()]
            if m['used_in_jobs']:
                lines.append(f'- **Used in jobs:** {", ".join(f"{j} ({job_year(j)})" for j in m["used_in_jobs"])}')
        elif p['kind'] == 'job':
            j = jobs[p['key']]
            lines += [f'- **Job / serial number:** {p["key"]}', f'- **Project:** {j["name"] or "—"}']
            if p['refs']:
                lines.append(f'- **Modules referenced:** {", ".join(p["refs"])}')
        elif p['kind'] == 'photo':
            lines.append('- **Type:** drawing / photo from WBS Photos-1-001')
        elif p['kind'] in ('ad', 'doc'):
            lines.append('- **Type:** ' + ('advertisement / brochure / press' if p['kind'] == 'ad' else
                                           'price list' if p.get('price_list') else 'document scan'))
            if p.get('price_list'):
                rows = con.execute('SELECT code, description, price, currency, effective, raw FROM prices '
                                   'WHERE sha256 = ? ORDER BY rowid', (p['sha'],)).fetchall()
                lines += ['', '## Prices on this list', '', '| Model | Description | Price | Effective | As read |', '|---|---|---|---|---|']
                lines += [f'| {c} | {d} | {f"{v:,.2f} {cur}".strip() if v is not None else "on request"} | {e} | `{r}` |'
                          for c, d, v, cur, e, r in rows]
                lines.append('')
            if p['refs'] or p['ad_jobs']:
                lines.append(f'- **About:** {", ".join(p["refs"] + p["ad_jobs"])}')
            txt = re.sub(r'\s+', ' ', ocr_text.get(p['sha'], '')).strip()
            if txt:
                lines += ['', '## Text recovered by OCR', '', '> ' + txt[:3000]]
        else:
            lines.append(f'- **Console:** {p["key"]}')
        page = (f'Job-{p["key"]}' if p['kind'] == 'job' else
                re.sub(r'[^A-Za-z0-9]+', '-', p['key']).strip('-') if p['kind'] == 'module' else
                'Advertisements' if p['kind'] == 'ad' else
                ('Prices' if p.get('price_list') else 'Documents') if p['kind'] == 'doc' else 'Consoles')
        wiki = os.path.relpath(os.path.join(ROOT, 'PAGES', page + '.md'), nd).replace(os.sep, '/')
        lines.insert(1, f'Wiki page: [{page}]({wiki.replace(" ", "%20")})')
        lines.insert(2, '')
        if p.get('project'):
            lines.append(f'- **Project:** {p["project"]}')
        rd = (p.get('placed') or {}).get('read') or {}
        if rd:
            lines += ['', '## Title block (found by software, read by eye)', '']
            for k, lab in (('drawing_number', 'Drawing'), ('size', 'Size'), ('title', 'Title'), ('date', 'Date'),
                           ('drawn', 'Drawn'), ('checked', 'Checked'), ('engineer', 'Engineer'), ('approved', 'Approved'),
                           ('issue', 'Issue'), ('customer', 'Customer'), ('job', 'Job'), ('confidence', 'Confidence')):
                if rd.get(k):
                    lines.append(f'- **{lab}:** {rd[k]}')
            if rd.get('description'):
                lines += ['', rd['description']]
            lines.append('')
        lines += [f'- **Original file:** `WBSps.env/{p["src"]}`', f'- **SHA-256:** `{p["sha"]}`',
                  f'- **Size:** {os.path.getsize(dst):,} bytes']
        if p['sha'] in pages:
            lines.append(f'- **Pages:** {pages[p["sha"]]}')
        if created.get(p['sha']):
            lines.append(f'- **PDF created (scan date, not design date):** {created[p["sha"]]}')
        if mentions.get(p['sha']):
            lines += ['', '## Dates found in this file', '']
            for y, k, raw, ctx in mentions[p['sha']][:12]:
                lines.append(f'- **{y}** ({k}): `{raw}` — …{ctx.strip()}…')
        os.makedirs(nd, exist_ok=True)
        with open(note, 'w', encoding='utf-8') as fh:
            fh.write('\n'.join(lines) + '\n')
        p['dest'] = os.path.relpath(dst, ROOT)

    # ------------------------------------------------------------ database tables
    con.executescript('''
    DROP TABLE IF EXISTS modules; DROP TABLE IF EXISTS jobs; DROP TABLE IF EXISTS job_modules; DROP TABLE IF EXISTS files;
    CREATE TABLE modules (code TEXT PRIMARY KEY, category TEXT, year INTEGER, year_source TEXT, year_detail TEXT,
                          confidence TEXT, all_years TEXT);
    CREATE TABLE jobs (job TEXT PRIMARY KEY, year INTEGER, name TEXT, files INTEGER);
    CREATE TABLE job_modules (job TEXT, code TEXT, PRIMARY KEY (job, code));
    CREATE TABLE files (dest TEXT PRIMARY KEY, source TEXT, sha256 TEXT, kind TEXT, item TEXT, year INTEGER, year_source TEXT,
                        project TEXT);
    DROP TABLE IF EXISTS projects;
    CREATE TABLE projects (name TEXT PRIMARY KEY, year_from INTEGER, year_to INTEGER, files INTEGER, modules TEXT, years_from TEXT);
    ''')
    for m in modules.values():
        con.execute('INSERT INTO modules VALUES (?,?,?,?,?,?,?)', (m['code'], m['category'], m['year'], m['year_source'],
                    m['year_detail'], m['confidence'], ','.join(map(str, m['all_years']))))
    for j in jobs.values():
        con.execute('INSERT INTO jobs VALUES (?,?,?,?)', (j['job'], j['year'], j['name'], j['files']))
        for code in j['refs']:
            con.execute('INSERT OR IGNORE INTO job_modules VALUES (?,?)', (j['job'], code))
    for p in plan:
        con.execute('INSERT OR IGNORE INTO files VALUES (?,?,?,?,?,?,?,?)', (p['dest'], p['src'], p['sha'], p['kind'],
                    ', '.join(p['refs'] + p['ad_jobs']) if p['kind'] in ('ad', 'doc') else p['key'], p['year'], p['year_source'],
                    p.get('project', '')))
    proj = defaultdict(lambda: {'files': 0, 'codes': set(), 'years': [], 'names': Counter()})
    for p in plan:
        if p.get('project') and p['kind'] != 'ad' and project_key(p['project']):
            q = proj[project_key(p['project'])]
            q['names'][p['project']] += 1
            q['files'] += 1
            if p['kind'] == 'module':
                q['codes'].add(p['key'])
            if p['year'] and not str(p['year_source']).startswith('module estimate'):
                q['years'].append(p['year'])
    for key, q in proj.items():
        name = max(q['names'], key=lambda n: (q['names'][n], len(n)))
        ys = sorted(q['years'])
        # the middle 90% of dated files, so a single stray date doesn't stretch the project
        lo, hi = (ys[len(ys) // 20], ys[-1 - len(ys) // 20]) if ys else (None, None)
        con.execute('INSERT INTO projects VALUES (?,?,?,?,?,?)', (name, lo, hi, q['files'], ', '.join(sorted(q['codes'])),
                    f'{len(ys)} dated files'))
    for h, dest in con.execute('SELECT sha256, dest FROM files WHERE dest LIKE "%.pdf"').fetchall():
        con.execute('UPDATE documents SET path=? WHERE sha256=?', (dest, h))
    con.commit()
    print('copied', len(plan), 'files with .md notes into', ROOT)


if __name__ == '__main__':
    main()
