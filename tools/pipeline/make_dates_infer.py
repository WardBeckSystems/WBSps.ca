#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Give a year to the models, projects and console folders the build left undated, traced through everything linked.

Models with no year, or a year only borrowed from a sibling ("family"), are dated from evidence; the strongest kind
that applies wins, and every trace is kept in modules.all_years and year_detail:
  archivist           console_lives.json "models": overrides everything                       (certain)
  title block date    a drawing filed with the model has a dated title block                 (high)
  price list          the model is on a dated price list: on sale by then                    (medium)
  used in job         a dated console / job lists it or names it in its drawings: in use by  (low (in use by))
  named in document   a dated document (its own year, not borrowed) names it                 (low (named by))
  file dates          a dated folder, an Office file's creation date, a photo's EXIF year     (low (existed by))
  similar models      the boards / sub-assemblies it shares with dated models, its dated neighbours in the numbering
                      (M750 ... M752), the series its manual names, the working years of who drew it   (estimate)
Dated evidence all says "it existed by then", so the earliest of it is taken; an estimate is never later than a
known "existed by" year. Projects without a job number get a year from their name, a job number in it, their models
or their own files. Console folders with no job number (Consoles/_undated/) get a year written to
data/inferred_years.json, which build.py reads on the next run to file them by decade. Years are kept to 1966 ... 2026:
Ward-Beck opened in 1967, and R. Beck's first transformer drawings are dated December 1966.

Reads:   DB tables modules, files, title_blocks, prices, jobs, job_modules, mentions, documents, pages, projects,
         people; tools/pipeline/console_lives.json; ARCHIVE_DIR's Office files and .exif.json sidecars
Writes:  DB tables modules (year, year_source, year_detail, confidence, all_years) and projects (year_from, year_to,
         years_from); tools/pipeline/data/inferred_years.json (console_folders, merged with earlier runs)
Status:  active (run_all.sh, after make_registers.py)
Rerun:   safe: it only fills years that are missing or borrowed; inferred_years.json keeps what earlier runs found
Needs:   standard library only

DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is optional and defaults to WBSps.ca/WBSps.env
(three folders up from this file, then WBSps.env), the drop folder archive_store.py view lays out during run_all.sh;
when it is empty the Office and EXIF dates simply are not found.

Usage:
    python3 tools/pipeline/make_dates_infer.py --help
    python3 tools/pipeline/make_dates_infer.py tools/pipeline/wbs_timeline.db             # ARCHIVE_DIR: WBSps.env
    python3 tools/pipeline/make_dates_infer.py tools/pipeline/wbs_timeline.db WBSps.env

Tutorial:
    1. Run it after the tables it reads are filled (run_all.sh order: after make_bom.py and make_registers.py).
    2. Read its lines: models dated by each kind of evidence and how many are still undated, projects dated, console
       folders dated.
    3. A wrong year: give the archivist's answer in console_lives.json "models" ({code: {year, note}}) and run again.

Related: tools/pipeline/build.py (reads inferred_years.json), tools/pipeline/console_lives.json,
         tools/pipeline/make_consoles.py, tools/pipeline/make_timeline.py, tools/pipeline/run_all.sh
"""
import argparse
import json
import os
import re
import sqlite3
import statistics
import zipfile
from collections import defaultdict

# the archive drop folder: WBSps.ca/WBSps.env, three folders up from this file (main() may set another)
ARCHIVE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'WBSps.env')
OK = lambda y: y is not None and 1966 <= int(y) <= 2026
# a file's year counts only when it was read from the file itself, not borrowed from the module it is filed under
OWN_YEAR = ("(f.year_source LIKE 'title block%' OR f.year_source LIKE 'found in this%' OR f.year_source LIKE 'job number%' "
            "OR f.year_source LIKE 'original file date%' OR f.year_source = 'year in file name')")
FOLDER_YEAR = re.compile(r'(?<![\d])(19[6-9]\d|20[0-2]\d)(?![\d])')   # a year standing on its own: not 20170522_122029


def office_created(path):
    """dcterms:created from a .docx / .xlsx / .pptx (docProps/core.xml); the zip is only read, nothing in it runs."""
    try:
        with zipfile.ZipFile(path) as z:
            m = re.search(r'<dcterms:created[^>]*>(\d{4})', z.read('docProps/core.xml').decode('utf-8', 'ignore'))
            return int(m.group(1)) if m else None
    except (OSError, KeyError, zipfile.BadZipFile):
        return None


def exif_year(path):
    """The year a photo was taken, from its .exif.json sidecar in the archive."""
    try:
        m = re.search(r'"(?:DateTimeOriginal|CreateDate)"\s*:\s*"(\d{4})', open(path + '.exif.json', encoding='utf-8').read())
        return int(m.group(1)) if m else None
    except OSError:
        return None


def folder_year(src):
    """The year a file's own folder (or its parent) is named for: "2021 Information sheets", "WBS.NAB - 2017 - …".
    Decade buckets (1970-1979) and the website archive's snapshot folders (WBSPS 2008) say nothing about the item."""
    for part in reversed((os.path.dirname(src or '').split('/'))[-2:]):
        if re.search(r'\d{4}\s*-\s*\d{4}', part) or re.match(r'(?i)wbsps\W', part) or 'website' in part.lower():
            continue
        m = FOLDER_YEAR.search(part)
        if m and OK(m.group(1)):
            return int(m.group(1)), part
    return None


FACTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'console_lives.json')   # what the archivist knows


def num_key(code):
    """M751 -> ('M', 7, 751): the prefix, the hundreds series and the number, for numbering neighbours."""
    m = re.fullmatch(r'(R?M|L|ST|T|R|POD|AMS|MLC)(\d{2,5})([A-Z]*)', code)
    if not m:
        return None
    n = int(m.group(2))
    return m.group(1), n // 100 if n < 1000 else n // 1000 * 10, n


def pick(evs):
    """Dated evidence (title block, price list, job, document) all say "it existed by then": take the earliest of them,
    the stronger kind on a tie; similarity estimates count only when there is nothing else."""
    told = [e for e in evs if e[0] == 0]
    if told:
        return told[0]
    firm = [e for e in evs if e[0] <= 4]
    return min(firm or evs, key=lambda e: (e[1], e[0]) if firm else (e[0], e[1]))


def main():
    global ARCHIVE
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('archive', nargs='?', default=ARCHIVE, help=f'the archive drop folder (default {ARCHIVE})')
    a = ap.parse_args()
    ARCHIVE = a.archive
    con = sqlite3.connect(a.db, timeout=120)
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    mods = {c: dict(year=y, src=s or '', conf=cf or '', cat=cat) for c, y, s, cf, cat in
            con.execute('SELECT code, year, year_source, confidence, category FROM modules')}
    todo = [c for c, m in mods.items() if not m['year'] or m['conf'] == 'family']
    files_of = defaultdict(list)
    for dest, h, item, year, ysrc in con.execute('SELECT dest, sha256, item, year, year_source FROM files'):
        for k in (item or '').replace(' ', '').split(','):
            if k:
                files_of[k].append((dest, h, year, ysrc))
    ev = defaultdict(list)   # code -> [(rank, year, source, detail)]
    # 0 what the archivist knows (console_lives.json "models"): overrides everything, even a dated model
    facts = {}
    if os.path.exists(FACTS):
        with open(FACTS, encoding='utf-8') as f:
            facts = json.load(f).get('models', {})
    for c, f in facts.items():
        if c in mods and f.get('year'):
            if c not in todo:
                todo.append(c)
            ev[c].append((0, f['year'], 'archivist', f.get('note', '')))
    # 1 title blocks of its own drawings
    if 'title_blocks' in have:
        tb = defaultdict(list)
        for src, y, date, raw in con.execute('SELECT source, year, date, raw FROM title_blocks WHERE year IS NOT NULL'):
            tb[src].append((y, date))
        for c in todo:
            for dest, *_ in files_of.get(c, []):
                for y, date in tb.get(dest, []):
                    if OK(y):
                        ev[c].append((1, y, 'title block date', f'"{date}" on {dest.split("/")[-1]}'))
    # 2 price lists
    if 'prices' in have:
        for c, y, src in con.execute('SELECT code, MIN(year), source FROM prices WHERE year IS NOT NULL GROUP BY code'):
            if c in todo and OK(y):
                ev[c].append((2, y, 'price list', f'listed in {src.split("/")[-1]}'))
    # 3 jobs that use it (listed, or named in the job's own drawings: make_mentions.py)
    jy = dict(con.execute('SELECT job, year FROM jobs'))
    for j, c in con.execute('SELECT job, code FROM job_modules'):
        if c in todo and OK(jy.get(j)):
            ev[c].append((3, jy[j], 'used in job', f'job {j}'))
    # 4 dated documents that name it
    if 'mentions' in have:
        for c, y, dest in con.execute('''SELECT m.code, f.year, f.dest FROM mentions m JOIN files f ON f.sha256 = m.sha256
                                         WHERE f.year IS NOT NULL AND ''' + OWN_YEAR):
            if c in todo and OK(y):
                ev[c].append((4, y, 'named in document', f'named in {dest.split("/")[-1]}'))
    # 4b the rest: the code itself in the name or text of a dated file (L2042 in "78050 - 04-002 L2042A layout")
    rest = [c for c in todo if not ev[c]]
    if rest:
        pats = {c: re.compile(r'(?<![A-Za-z0-9])' + r'\s?'.join(map(re.escape, re.findall(r'[A-Za-z]+|\d+|\W', c))) + r'(?![0-9])', re.I)
                for c in rest}
        text = dict(con.execute('SELECT d.sha256, group_concat(p.text, " ") FROM documents d JOIN pages p ON p.doc_id = d.id GROUP BY d.sha256'))
        for dest, h, item, y, ysrc in con.execute('SELECT f.dest, f.sha256, f.item, f.year, f.year_source FROM files f WHERE f.year IS NOT NULL AND ' + OWN_YEAR):
            if not OK(y):
                continue
            hay = dest + ' ' + (text.get(h) or '')[:20000]
            for c, rx in pats.items():
                if rx.search(hay):
                    ev[c].append((4, y, 'named in document', f'named in {dest.split("/")[-1]}'))
    # 4c a dated archive folder holds its files ("2021 Information sheets", "WBS.NAB - 2017 - Rack layout images")
    for src, item in con.execute('SELECT source, item FROM files'):
        fy = folder_year(src)
        if fy:
            for c in (item or '').replace(' ', '').split(','):
                if c in todo:
                    ev[c].append((4, fy[0], 'dated folder', f'in "{fy[1]}"'))
    dated = {c: m['year'] for c, m in mods.items() if m['year'] and m['conf'] not in ('family', 'estimate')}
    for c in todo:
        if ev[c]:
            dated[c] = pick(ev[c])[1]
    # 5a its drawings belong to another model: 490-02-020 is an M490 sheet, RM401's 131-06-001 is its M131 board
    for c in todo:
        if ev[c]:
            continue
        owners = set()
        for dest, *_ in files_of.get(c, []):
            src = (con.execute('SELECT source FROM files WHERE dest = ?', (dest,)).fetchone() or [''])[0] or ''
            for n in re.findall(r'(?<![\d-])B?(\d{3,4})-0\d-\d{3}', dest.split('/')[-1] + ' ' + src.split('/')[-1]):
                o = 'M' + n
                if o != c and o in dated and not c.endswith(n):
                    owners.add((dated[o], o))
        if owners:
            y, o = min(owners)
            ev[c].append((5, y, 'similar models', f'its drawings are {", ".join(sorted(x for _, x in owners)[:4])} sheets'))
    # 5b a dated sibling of the same number: M568W <- M568; a rack-mount RM401 <- M401
    for c in todo:
        if not ev[c]:
            base = re.sub(r'[A-Z]+$', '', c)
            sib = sorted((y, o) for o, y in dated.items() if o != c and re.sub(r'[A-Z]+$', '', o) == base)
            rack = sorted((y, o) for o, y in dated.items() if c.startswith('RM') and re.sub(r'[A-Z]+$', '', o) == 'M' + base[2:])
            if sib:
                ev[c].append((5, sib[0][0], 'similar models', f'sibling {sib[0][1]}'))
            elif rack:
                ev[c].append((5, rack[0][0], 'similar models', f'rack-mount version of {rack[0][1]}'))
    # 5 similarities: shared boards / sub-assemblies, then numbering neighbours
    if 'reg_used' in have:
        users = defaultdict(set)
        for item, c, w in con.execute('SELECT item, code, MAX(weight) FROM reg_used GROUP BY item, code'):
            if w >= 2:   # its board, or a drawing filed with it, not a passing mention
                users[item].add(c)
        shares = defaultdict(set)
        for item, cs in users.items():
            if len(cs) <= 12:   # a part in everything (a 10-015 knob) says nothing about when
                for c in cs:
                    shares[c] |= {(o, item) for o in cs if o != c}
        for c in todo:
            if not ev[c]:
                ys = [(dated[o], o, it) for o, it in shares.get(c, ()) if o in dated]
                if ys and max(ys)[0] - min(ys)[0] <= 8:
                    y = int(statistics.median(sorted(y for y, _, _ in ys)))
                    ex = ', '.join(sorted({f'{o} ({it})' for _, o, it in ys})[:4])
                    ev[c].append((5, y, 'similar models', f'shares parts with {ex}'))
    keyed = defaultdict(list)
    for c, y in dated.items():
        k = num_key(c)
        if k:
            keyed[k[:2]].append((k[2], y, c))
    for c in todo:
        k = num_key(c)
        if ev[c] or not k:
            continue
        near = sorted(keyed.get(k[:2], []), key=lambda t: abs(t[0] - k[2]))
        near = [t for t in near if abs(t[0] - k[2]) <= 6 and t[2] != c][:4]
        if len(near) >= 2 and max(t[1] for t in near) - min(t[1] for t in near) <= 8:   # neighbours that agree
            y = int(statistics.median(sorted(t[1] for t in near)))
            ev[c].append((6, y, 'similar models', 'numbering neighbours ' + ', '.join(f'{t[2]} {t[1]}' for t in sorted(near))))
    # 6b wider numbering neighbours, when they still agree: M815, M816 among the dated M8xx
    for c in todo:
        k = num_key(c)
        if ev[c] or not k:
            continue
        near = sorted((t for t in keyed.get(k[:2], []) if t[2] != c and abs(t[0] - k[2]) <= 30), key=lambda t: abs(t[0] - k[2]))[:3]
        if len(near) >= 2 and max(t[1] for t in near) - min(t[1] for t in near) <= 10:
            y = int(statistics.median(sorted(t[1] for t in near)))
            ev[c].append((6, y, 'similar models', 'numbering neighbours ' + ', '.join(f'{t[2]} {t[1]}' for t in sorted(near))))
    # 6c filed together: the dated models in the same archive folder, when the middle half of them agree within 10 years
    by_folder = defaultdict(set)
    src_of = defaultdict(set)
    for src, item in con.execute('SELECT source, item FROM files'):
        folder = os.path.dirname(src or '')
        for c in (item or '').replace(' ', '').split(','):
            if c:
                by_folder[folder].add(c)
                src_of[c].add(folder)
    for c in todo:
        if ev[c]:
            continue
        for folder in sorted(src_of.get(c, ())):
            if re.search(r'(?i)website archive|wbsps 20\d\d', folder):
                continue   # the old website's Thumb / Consoles / Modules folders hold every era together
            ys = sorted(dated[o] for o in by_folder[folder] if o != c and o in dated)
            if len(ys) >= 3:
                mid = ys[len(ys) // 4: len(ys) - len(ys) // 4] or ys
                if mid[-1] - mid[0] <= 10:
                    ev[c].append((6, int(statistics.median(mid)), 'similar models',
                                  f'filed with {len(ys)} dated models in "{folder.split("/")[-1]}"'))
    # 7 last resorts, "it existed by then": a manual's own creation date, a photo's EXIF date, the 2008 website
    left = [c for c in todo if not ev[c]]
    if left:
        created = dict(con.execute('SELECT sha256, pdf_creation_date FROM documents WHERE pdf_creation_date IS NOT NULL'))
        for c in left:
            for dest, h, *_ in files_of.get(c, []):
                src = con.execute('SELECT source FROM files WHERE dest = ?', (dest,)).fetchone()[0] or ''
                y = None
                m = re.search(r'(19[6-9]\d|20[0-2]\d)', str(created.get(h) or ''))
                if m:
                    y, how = int(m.group(1)), f'{os.path.basename(src)} was made'
                elif src.lower().endswith(('.docx', '.xlsx', '.pptx')):
                    y, how = office_created(os.path.join(ARCHIVE, src)), f'{os.path.basename(src)} was written'
                if not y:
                    y, how = exif_year(os.path.join(ARCHIVE, src)), f'{os.path.basename(src)} was photographed'
                if not y and re.search(r'(?i)wbsps 2008/', src):
                    y, how = 2008, 'on the 2008 WBSps website'
                if OK(y):
                    ev[c].append((7, y, 'file dates', f'existed by then: {how}'))
    # 8 once more with everything dated so far: numbering neighbours (M1026 beside M1022, M1025) and product-series mates
    now = dict(dated)
    for c in todo:
        if ev[c] and c not in now:
            now[c] = pick(ev[c])[1]
    series = defaultdict(list)
    for dest, item in con.execute("SELECT dest, item FROM files WHERE dest LIKE 'Products/%'"):
        for c in (item or '').replace(' ', '').split(','):
            if c:
                series[dest.split('/')[1]].append(c)
    for c in todo:
        if ev[c]:
            continue
        k = num_key(c)
        near = sorted(((n, now[o], o) for o in now if o != c and num_key(o) and k and num_key(o)[:2] == k[:2]
                       for n in [num_key(o)[2]] if abs(n - k[2]) <= 6), key=lambda t: abs(t[0] - k[2]))[:3] if k else []
        if len(near) >= 2 and max(t[1] for t in near) - min(t[1] for t in near) <= 10:
            ev[c].append((8, int(statistics.median(sorted(t[1] for t in near))), 'similar models',
                          'numbering neighbours ' + ', '.join(f'{t[2]} {t[1]}' for t in sorted(near))))
            continue
        for ser, cs in series.items():
            if c in cs:
                ys = sorted({(now[o], o) for o in cs if o != c and o in now})
                if len(ys) >= 2:
                    ev[c].append((8, int(statistics.median([y for y, _ in ys])), 'similar models',
                                  f'the other {ser.replace("-", " ").title()} products ({", ".join(o for _, o in ys[:4])})'))
                    break
    # 9 the people and the product line: who drew its drawings (DRG drew 1988-1998), or the series its manual says it
    # belongs to ("SELECT SERIES by WARD-BECK SYSTEMS"), dated by the other documents of that series
    span = {i: (a, b) for i, a, b in con.execute('SELECT initials, first_year, last_year FROM people WHERE first_year IS NOT NULL')} \
        if 'people' in have else {}
    tb_drawn = defaultdict(set)
    if 'title_blocks' in have:
        for src, d in con.execute("SELECT source, drawn FROM title_blocks WHERE drawn != ''"):
            tb_drawn[src].add(d)
    doc_text = None
    for c in todo:
        if ev[c]:
            continue
        who = {d for dest, *_ in files_of.get(c, []) for d in tb_drawn.get(dest, ()) if d in span}
        if who:
            d = sorted(who)[0]
            a, b = span[d]
            ev[c].append((9, (a + b) // 2, 'similar models', f'drawn by {d}, who drew Ward-Beck drawings {a}–{b}'))
            continue
        if doc_text is None:
            doc_text = dict(con.execute('SELECT d.sha256, group_concat(p.text, " ") FROM documents d JOIN pages p ON p.doc_id = d.id GROUP BY d.sha256'))
        lines = {m.upper() for _, h, *_ in files_of.get(c, []) for m in re.findall(r'\b([A-Z]{4,}\s+SERIES)\b', doc_text.get(h) or '')}
        for line in sorted(lines):
            ys = sorted(y for dest, h, item, y, ysrc in con.execute('SELECT f.dest, f.sha256, f.item, f.year, f.year_source FROM files f WHERE f.year IS NOT NULL AND ' + OWN_YEAR)
                        if line in (doc_text.get(h) or '').upper())
            if ys:
                ev[c].append((9, int(statistics.median(ys)), 'similar models', f'its manual says {line.title()}; {len(ys)} dated documents of that series'))
                break
    conf = {0: 'certain', 1: 'high', 2: 'medium', 3: 'low (in use by)', 4: 'low (named by)', 5: 'estimate', 6: 'estimate',
            7: 'low (existed by)', 8: 'estimate', 9: 'estimate'}
    n = defaultdict(int)
    for c in todo:
        if not ev[c]:
            continue
        rank, y, src, detail = pick(ev[c])
        bound = min((e[1] for e in ev[c] if e[0] == 7), default=None)
        if rank in (5, 6, 8, 9) and bound and y > bound:   # an estimate cannot be later than the year it is known to exist
            y, detail = bound, detail + f'; capped at {bound}, when it is known to exist'
        if mods[c]['conf'] == 'family' and (rank >= 5 or (rank >= 2 and mods[c]['year'] and y > mods[c]['year'])):
            continue   # a sibling's year is as good as an estimate, and an earlier one beats a later "existed by"
        years = ','.join(str(v) for v in sorted({e[1] for e in ev[c]}))
        con.execute('UPDATE modules SET year=?, year_source=?, year_detail=?, confidence=?, all_years=? WHERE code=?',
                    (y, src, detail, conf[rank], years, c))
        n[src] += 1
    con.commit()
    left = con.execute('SELECT COUNT(*) FROM modules WHERE year IS NULL').fetchone()[0]
    print(f'dated {sum(n.values())} of {len(todo)} undated / sibling-dated models: ' +
          ', '.join(f'{v} by {k}' for k, v in sorted(n.items(), key=lambda kv: -kv[1])) + f'; {left} still undated')
    if 'projects' in have:
        date_projects(con, {c: y for c, y in con.execute('SELECT code, year FROM modules WHERE year IS NOT NULL')}, jy)
    date_console_folders(con, {c: y for c, y in con.execute('SELECT code, year FROM modules WHERE year IS NOT NULL')}, jy)


def date_console_folders(con, myear, jy):
    """Console folders with no job number (Consoles/_undated/<name>): a year for each, so build.py can file it by decade.
    Written to data/inferred_years.json, which the next build reads."""
    pyear = {n: (a, b, d) for n, a, b, d in con.execute('SELECT name, year_from, year_to, years_from FROM projects WHERE year_from IS NOT NULL')}
    folders = defaultdict(list)
    for dest, src, y, ysrc, project, item in con.execute("SELECT dest, source, year, year_source, project, item FROM files WHERE dest LIKE 'Consoles/_undated/%'"):
        folders[dest.split('/')[2]].append((dest, src or '', y, ysrc or '', project or '', item or ''))
    code_rx = re.compile(r'(?<![A-Za-z0-9])((?:ST|L|T|R|M)\s?\d{3,5}[A-Z]?)(?![0-9])')
    out = {}
    for key, fs in folders.items():
        ev = []
        for p in sorted({f[4] for f in fs if f[4] in pyear}):
            ev.append((1, pyear[p][0], f'project {p}: {pyear[p][2]}'))
        rng = re.match(r'(19[6-9]\d|20[0-2]\d)\s*-\s*(19[6-9]\d|20[0-2]\d)$', key)
        if rng:   # a folder named for its years: "1967-1969"
            ev.append((1, int(rng.group(1)), f'named for {key}'))
        m = FOLDER_YEAR.search(key)
        if m and not rng:
            ev.append((1, int(m.group(1)), f'"{m.group(1)}" in its name'))
        for c in {re.sub(r'\s', '', x).upper() for x in code_rx.findall(key)}:
            base = c if c in myear else re.sub(r'[A-Z]$', '', c)
            if base in myear:
                ev.append((2, myear[base], f'{base}, which it shows'))
        for j in re.findall(r'(?<!\d)(\d{5,6})(?=-0\d-\d{3}|\b)', key):   # 31106-04-003: drawings of job 31106
            if OK(jy.get(j)):
                ev.append((2, jy[j], f'job {j}'))
        for dest, src, y, ysrc, project, item in fs:
            if OK(y) and re.match(r"(?i)title block|found in this|job number|original file date|year in file name", ysrc):
                ev.append((3, y, f'{dest.split("/")[-1]}'))
        if not ev:   # what its files name: projects by name (WSVN …), then the dated modules
            for n, (a, b, d) in pyear.items():
                if len(n) >= 4 and re.search(r'(?i)(?<![A-Za-z0-9])' + re.escape(n) + r'(?![A-Za-z0-9])', key + ' ' + ' '.join(f[1] for f in fs)):
                    ev.append((4, a, f'about project {n}'))
            ys = sorted(myear[c] for f in fs for c in f[5].replace(' ', '').split(',') if c in myear)
            if ys:
                mid = ys[len(ys) // 4: len(ys) - len(ys) // 4] or ys
                ev.append((5, int(statistics.median(mid)), f'the {len(ys)} dated modules filed with it'))
        if ev:
            best = min(ev, key=lambda e: (e[0], e[1]))
            out[key] = {'year': best[1], 'how': best[2]}
    # sheets of one drawing set share its year: 3642-04-001 with 3642-04-002 ST3642, 31106-04-003_1 iss 1 with … WSVN iss 2
    prefix = lambda k: (re.match(r'(\d{4,5})-0\d', k) or [None, None])[1]
    for key in folders:
        p = prefix(key)
        if key not in out and p:
            sets = sorted((v['year'], k) for k, v in out.items() if prefix(k) == p)
            if sets:
                out[key] = {'year': sets[0][0], 'how': f'same drawing set {p} as "{sets[0][1]}"'}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'inferred_years.json')
    old = {}
    if os.path.exists(path):
        with open(path) as f:
            old = json.load(f)
    old.setdefault('console_folders', {}).update(out)   # keep what earlier runs found for folders already moved
    with open(path, 'w') as f:
        json.dump(old, f, indent=1, sort_keys=True)
    print(f'console folders dated: {len(out)} of {len(folders)} still in Consoles/_undated '
          f'({len(folders) - len(out)} left); build.py files them by decade on the next run')


def date_projects(con, myear, jy):
    """Projects without a job number: a year in the name, a job number in it, the models it is about, its own files."""
    out = defaultdict(int)
    files = defaultdict(list)
    for src, y, ysrc, item, project in con.execute('SELECT f.source, f.year, f.year_source, f.item, f.project FROM files f WHERE f.project != ""'
                                                   ' AND (f.year IS NULL OR ' + OWN_YEAR + ')'):
        files[project].append((src or '', y, item or ''))
    code_rx = re.compile(r'(?<![A-Za-z0-9])((?:R?M|L|T|ST|R)\s?\d{3,5}[A-Z]{0,2})(?![0-9])')
    for name, mods_s in con.execute('SELECT name, modules FROM projects WHERE year_from IS NULL').fetchall():
        ev = []
        m = FOLDER_YEAR.search(name)
        if m:
            ev.append((1, int(m.group(1)), f'"{m.group(1)}" in its name'))
        for j in re.findall(r'(?<!\d)(\d{5,6})(?!\d)', name):
            if OK(jy.get(j)) or (1967 <= 1900 + int(j[:2]) <= 1999):
                ev.append((1, jy.get(j) or 1900 + int(j[:2]), f'job {j} in its name'))
        codes = {re.sub(r'\s', '', c).upper() for c in code_rx.findall(name)} | {c for c in (mods_s or '').split(', ') if c}
        for c in codes:
            base = c if c in myear else re.sub(r'[A-Z]+$', '', c)
            if base in myear:
                ev.append((2, myear[base], f'{base}, which it is about'))
        for src, y, item in files.get(name, []):
            if OK(y):
                ev.append((3, y, f'{src.split("/")[-1]}'))
            fy = folder_year(src)
            if fy:
                ev.append((3, fy[0], f'folder "{fy[1]}"'))
        if not ev:   # a series it names: "L 26 X 4", "L2642", "R series installation manual", "ST console …", "T1202"
            for rx, pre in ((r'\bL\s?\d|\bL\s+series', 'L'), (r'\bR\s+series|\bR\d{4}', 'R'), (r'\bST\b|\bST\s?\d', 'ST'), (r'\bT\d{4}', 'T')):
                if re.search(rx, name, re.I if pre != 'ST' else 0):
                    ys = sorted((y, c) for c, y in myear.items() if re.fullmatch(pre + r'\d{3,5}[A-Z]?', c))
                    if ys:
                        ev.append((4, ys[0][0], f'the {pre} series ({ys[0][1]}, its earliest dated model)'))
                        break
        if not ev:   # the modules its own files name
            ys = sorted(myear[c] for (c,) in con.execute(
                'SELECT DISTINCT m.code FROM mentions m JOIN files f ON f.sha256 = m.sha256 WHERE f.project = ?', (name,)) if c in myear)
            if len(ys) >= 3:
                mid = ys[len(ys) // 4: len(ys) - len(ys) // 4] or ys
                ev.append((4, int(statistics.median(mid)), f'the {len(ys)} dated modules its files name'))
        if not ev:
            for src, y, item in files.get(name, []):   # the models its files are filed under, as a last resort
                ys = [myear[c] for c in item.replace(' ', '').split(',') if c in myear]
                if ys:
                    ev.append((4, min(ys), f'models filed with it ({item[:40]})'))
        if not ev:
            continue
        best = min(ev, key=lambda e: (e[0], e[1]))
        top = [e[1] for e in ev if e[0] == best[0]]
        con.execute('UPDATE projects SET year_from=?, year_to=?, years_from=? WHERE name=?',
                    (best[1], max(top), f'{best[2]} (traced)', name))
        out[best[0]] += 1
    con.commit()
    left = con.execute('SELECT COUNT(*) FROM projects WHERE year_from IS NULL').fetchone()[0]
    print(f'projects dated: {sum(out.values())} ({out[1]} by name, {out[2]} by their models, {out[3]} by their files, '
          f'{out[4]} by models filed with them); {left} still undated')


if __name__ == '__main__':
    main()
