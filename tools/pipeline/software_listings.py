#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Turn Ward-Beck's engineering software listings into firmware, versions and change notes, device by device.

Sources (WBS - DATA SHUFFLER/): "WBS - #SOFTWARE LISTINGS OFFICIAL - FULL HISTORY - #Engineering_.xlsx", the master
kept up to 2018, and "SOFTWARE LISTINGS - #Engineering.xls", the 2016-06-01 copy (Excel 97), compared row by row.
The workbook has flat lists (Standard Products: the PIC / Atmel microcontroller per product; Altera, Lattice, Sharc:
FPGA / CPLD / DSP boot EEPROM; OpenGear: card release dates), one row per device part with its released version,
date and note; and revision sheets (AMS8-1, AMS8-1B, AMS8-2, AMS16, DEMUX-3, DEMUX-4, RLM SERIES, MLCs, AIP8-2A,
RLM216), one row per product revision ("PFV" = product firmware version) with the version of every chip on every
board. parse() returns {'devices': {code: {parts, tables, related}}, 'sheets', 'compare', 'programming', 'sources'};
sections(), family_pointer(), index_page() and only_page() write the Markdown make_wiki.py puts on the device pages.

Reads:   the two workbooks in WBS - DATA SHUFFLER/ beside the WBSps.ca repo root (or --xlsx / --xls)
Writes:  OUT.json (default tools/pipeline/data/software.json, overwritten); nothing when imported
Status:  library (imported by make_wiki.py, which also writes data/software.json and falls back to it when the
         workbooks or openpyxl / xlrd are missing); also a command-line tool. make_timeline.py reads the JSON.
Rerun:   safe: the JSON is rewritten whole from the workbooks.
Needs:   openpyxl (the .xlsx); xlrd (the .xls copy, optional). Not in `python3 -I`: run with the user's python3.

Usage:
    python3 tools/pipeline/software_listings.py --help
    python3 tools/pipeline/software_listings.py --dry-run          # parse and print the counts, nothing written
    python3 tools/pipeline/software_listings.py                    # write tools/pipeline/data/software.json
    python3 tools/pipeline/software_listings.py OUT.json --xlsx PATH.xlsx --xls PATH.xls

Tutorial:
    1. On 2026-12-06 the "WBS - DATA SHUFFLER" folder was not beside the repo root; until it is back (or you pass
       --xlsx), make_wiki.py uses the last data/software.json. Find the workbooks before rerunning.
    2. Run with --dry-run: it prints devices, version rows and the differences between the .xlsx and the .xls.
    3. A product missing its firmware: its name in the workbook did not map to a code; see NAMES and TABLE_DEVICE.
    4. Run without --dry-run, then make_wiki.py (device pages) and make_timeline.py (firmware on the timeline).

Related: tools/pipeline/make_wiki.py, tools/pipeline/make_timeline.py
"""
import argparse
import datetime
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SHUFFLER = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'WBS - DATA SHUFFLER')
XLSX = os.path.join(SHUFFLER, 'WBS - #SOFTWARE LISTINGS OFFICIAL - FULL HISTORY - #Engineering_.xlsx')
XLS = os.path.join(SHUFFLER, 'SOFTWARE LISTINGS - #Engineering.xls')

ROLE = {'Standard Products': 'Microcontroller', 'Altera': 'Altera FPGA / CPLD', 'Lattice': 'Lattice FPGA',
        'Sharc': 'SHARC DSP boot (E)EPROM'}
TESTERS = {'BOB', 'WKW', 'ALI', 'PL'}   # the "tested by" columns: Bob, Wai-keung (WKW), Ali, PL — each holds a test date
META = TESTERS | {'NOTES', 'DESC', 'ISSUE', 'DEMUX-3 COMPATIBILITY/NOTES', 'DEMUX-3 COMPATIBILITY'}


def _fmt(c):
    if isinstance(c, datetime.datetime):
        return c.strftime('%Y-%m-%d')
    if isinstance(c, float) and c.is_integer():
        return str(int(c))
    return re.sub(r'[ \t]+', ' ', str(c)).strip() if c is not None else ''


def read_xlsx(path):
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    return {ws.title: [[_fmt(c) for c in r] for r in ws.iter_rows(values_only=True)] for ws in wb}


def read_xls(path):
    import xlrd
    wb = xlrd.open_workbook(path)
    out = {}
    for ws in wb.sheets():
        rows = []
        for i in range(ws.nrows):
            rows.append([xlrd.xldate_as_datetime(c.value, wb.datemode).strftime('%Y-%m-%d') if c.ctype == 3 else _fmt(c.value)
                         for c in ws.row(i)])
        out[ws.name] = rows
    return out


def trim(r):
    r = list(r)
    while r and not r[-1]:
        r.pop()
    return r


DATE = re.compile(r'^\d{4}-\d\d-\d\d$')


# ------------------------------------------------------------------ names in the listings -> device codes
# (regex on the listing name, device code, variant note). First match wins; the generic rule below handles the rest.
NAMES = [
    (r'^AMS81-ISSUE 1', 'AMS8-1', 'Issue 1 boards'), (r'^AMS81\b', 'AMS8-1', ''),
    (r'^AMS82-ISSUE 1', 'AMS8-2', 'Issue 1 boards'), (r'^AMS82\b', 'AMS8-2', ''),
    (r'^AMS8-12', 'AMS8-1', ''),
    (r'^AMS16A-1', 'AMS16', 'AMS16A-1'), (r'^AMS16A\b', 'AMS16', 'AMS16A'),
    (r'^AMS4\(demux3\)', 'AMS4', 'with DEMUX-3'), (r'^AMS4\(demux4\)', 'AMS4', 'with DEMUX-4'), (r'^AMS4N', 'AMS4', 'AMS4N'),
    (r'^AIP8-2A', 'AIP8', 'AIP8-2A'),
    (r'^\*?DEMUX-1', 'DEMUX-1', ''), (r'^\*?DEMUX-2', 'DEMUX-2', ''), (r'^\*?DEMUX-3', 'DEMUX-3', ''), (r'^\*?DEMUX-4', 'DEMUX-4', ''),
    (r'^DMS-1', 'DMS1', ''), (r'^XTM41/DMS1', 'XTM4', 'XTM41 board in DMS-1 units'), (r'^XTM4', 'XTM4', ''),
    (r'^MLC8B \(aka MLC8AM\)', 'MLC8B', 'aka MLC8AM'), (r'^MLC8CA', 'MLC8C', 'MLC8CA'),
    (r'^POD2/9', 'POD2', 'POD2/9 communications'), (r'^POD21/R', 'POD21', 'POD21/R in POD2 packaging'),
    (r'^POD3A / SLM1A', 'POD3A', 'hi-res meter, shared with SLM1A'), (r'^SLM1D/POD11A', 'POD11A', 'SLM1D / POD11A'),
    (r'^POD11A', 'POD11A', ''), (r'^SLM', 'SLM', ''),
    (r'^RA24', 'RA24', ''), (r'^RAV24', 'RAV24', ''),
    (r'^VMS44', 'VMS44', ''), (r'^VMS33', 'VMS33', ''), (r'^SMS4', 'SMS4', ''),
    (r'^AVB1', 'AVB1', ''), (r'^AVM4', 'AVM4', ''),
]
FAMILY = re.compile(r'^(DA30\d|SD40\d|R2\d\d|R257|POD\d+|D82\d\d)')


def device_of(name):
    """'ABB1 (CS8412)' -> ('ABB1', 'CS8412'); 'D820x' -> several codes (it is one program for D8205 … D8208)."""
    n = name.strip().lstrip('*').strip()
    var = '; '.join(re.findall(r'\(([^)]*)\)', n))
    if re.match(r'^D820x', n, re.I):
        return ['D8205', 'D8206', 'D8207', 'D8208'], 'shared D820x program' + (f'; {var}' if var else '')
    for pat, code, v in NAMES:
        if re.match(pat, n, re.I):
            return [code], v or var
    m = re.match(r'([A-Z]+\d+[A-Z]*(?:-\d+[A-Z]*)?)', n.replace(' ', '') if re.match(r'^[A-Z]+\d+ ?/', n) else n)
    code = m.group(1) if m else n
    f = FAMILY.match(code)
    if f and f.group(1) != code and not re.match(r'^POD\d+[A-Z]$', code):   # DA305B -> DA305; POD10R -> POD10; POD10A stays
        var = (code + (f'; {var}' if var else ''))
        code = f.group(1)
    if re.match(r'^POD\d+R$', code):
        var, code = code + (f'; {var}' if var else ''), code[:-1]
    return [code], var


# revision-sheet tables: (sheet, title pattern) -> device; and the other devices each table also concerns
TABLE_DEVICE = [
    ('AMS8-1', r'AMS8-1AN', 'AMS8-1AN'), ('AMS8-1', r'.', 'AMS8-1'),
    ('AMS8-1B', r'AMS81-1CAM', 'AMS8-1CAM'), ('AMS8-1B', r'AMS81-C ', 'AMS8-1CA'), ('AMS8-1B', r'.', 'AMS8-1B'),
    ('AMS8-2', r'.', 'AMS8-2'), ('AMS16', r'.', 'AMS16'), ('AIP8-2A', r'.', 'AIP8'), ('RLM216', r'.', 'RLM216'),
    ('DEMUX-3', r'.', 'DEMUX-3'), ('DEMUX-4', r'.', 'DEMUX-4'),
    ('RLM SERIES', r'RLM12', 'RLM12'), ('RLM SERIES', r'RLM24', 'RLM24'),
    ('MLCs', r'MLC8N', 'MLC8-N'), ('MLCs', r'MLC8CA', 'MLC8C'), ('MLCs', r'MLC8B', 'MLC8B'), ('MLCs', r'MLC8C', 'MLC8C'),
    ('MLCs', r'MLC8D', 'MLC8D'), ('MLCs', r'MLC6', 'MLC6A'), ('MLCs', r'MLC8A|MLC8R', 'MLC8A'),
]
ALSO = [  # (sheet, title pattern, devices the table is also shown on)
    ('DEMUX-3', r'^AMS', ['AMS8-1', 'AMS8-2']), ('DEMUX-3', r'POD19', ['POD19']), ('DEMUX-3', r'DMS-1', ['DMS1']),
    ('DEMUX-3', r'XTM4', ['XTM4']),
    ('DEMUX-4', r'AMS-8 AND MLC', ['AMS8-1', 'AMS8-2', 'MLC8A', 'MLC8B']), ('DEMUX-4', r'AMS4', ['AMS4']),
    ('DEMUX-4', r'XTM4', ['XTM4']), ('DEMUX-4', r'DMS1', ['DMS1']), ('DEMUX-4', r'MicroDemux', ['MicroDemux']),
    ('MLCs', r'MLC8B', ['MLC8']), ('MLCs', r'MLC8A REV', ['MLC8']),
]


def table_device(sheet, title):
    for s, pat, dev in TABLE_DEVICE:
        if s == sheet and re.search(pat, title, re.I):
            return dev
    return sheet


def also_on(sheet, title):
    out = []
    for s, pat, devs in ALSO:
        if s == sheet and re.search(pat, title, re.I):
            out += devs
    return out


# ------------------------------------------------------------------ the sheets
def flat(sheet, rows):
    """Standard Products / Altera / Lattice / Sharc."""
    parts, notes, asof = [], [], ''
    hdr = None
    for r in rows:
        r = trim(r)
        if not r:
            continue
        m = next((c for c in r if c.upper().startswith('AS OF')), '')
        if m and not asof:
            asof = m.title().replace('As Of', 'as of')
        if r[0] == 'PRODUCT NAME':
            hdr = [c.upper() for c in r]
            continue
        if hdr is None:
            continue
        if len([c for c in r if c]) == 1 and len(r[0]) > 40 or re.match(r'^[ivx]+\.$', r[0]):   # programming instructions
            notes.append(' '.join(c for c in r if c))
            continue
        get = lambda col, i=None: (r[hdr.index(col)] if col in hdr and hdr.index(col) < len(r) else '') if i is None else (r[i] if i < len(r) else '')
        if sheet == 'Standard Products':
            p = dict(label=r[0], chip=get('MICROCONTROLLER'), osc=get('OSC. TYPE'), version=get('RELEASED SOFTWARE VERSION'),
                     unreleased=get('NON-RELEASED SOFTWARE VERSION'), date=get('DATE'), note=get('COMMENTS'),
                     tested={t: get(t) for t in ('BOB', 'WKW', 'ALI') if get(t)}, folder=get('FOLDER LOCATION'))
            extra = [c for c in r[11:] if c]
        else:
            p = dict(label=r[0], chip=get(None, 1), osc='', version=get(None, 2), unreleased='', date=get(None, 3),
                     note=get(None, 4), tested={}, folder='')
            extra = [c for c in r[5:] if c]
        for k in ('version', 'unreleased'):
            if p[k].upper() in ('N/A', 'NA'):
                p[k] = ''
        p['status'] = ''
        if p['date'] and not DATE.match(p['date']) and p['date'] not in ('**', 'N/A'):   # NOT RELEASED, PROTO
            p['status'], p['date'] = p['date'].lower(), ''
        if p['chip'] == '****':   # the boards' parts are on the product's own revision sheet
            p['chip'] = ''
        if p['date'] in ('**', 'N/A'):
            p['date'] = ''
        if extra:
            p['note'] = (p['note'] + ' — ' if p['note'] else '') + ' — '.join(extra)
        if not p['version'] and not p['chip'] and 'TAB' in r[-1].upper():   # "DEMUX-3 FOR DMS1 | PLEASE USE DEMUX-3 TAB"
            p['note'], p['chip'] = r[-1], ''
        p['role'], p['sheet'] = ROLE[sheet], sheet
        parts.append(p)
    return parts, notes, asof


def opengear(rows):
    out = []
    for r in rows:
        r = trim(r)
        if len(r) >= 3 and (DATE.match(r[0]) or r[0] == 'NOT RELEASED'):
            out.append(dict(label=r[1], role='openGear card release', chip='', osc='', version='initial release' if DATE.match(r[0]) else '', status='',
                            unreleased='not released' if r[0] == 'NOT RELEASED' else '', date=r[0] if DATE.match(r[0]) else '',
                            note=r[2] + (f' — {r[3]}' if len(r) > 3 and r[3] else ''), tested={}, folder='', sheet='OpenGear'))
    return out


def revisions(sheet, rows):
    """A revision sheet -> tables. A row with 'REVISION #' is a header; text-only rows are titles or remarks."""
    tables, cur, title, asof, tmpl = [], None, '', '', None
    pending = []   # remarks seen before the next header

    def new(ri, cols, comp):
        t = dict(title=title or sheet, sheet=sheet, ri=ri, cols=cols, columns=[cols[i] for i in comp], comp=comp, rows=[],
                 remarks=[(0, x) for x in pending])
        pending.clear()
        tables.append(t)
        return t
    for r in rows:
        r = trim(r)
        if not r:
            continue
        texts = [c for c in r if c]
        for c in texts:
            if c.upper().startswith('AS OF') and not asof:
                asof = c.title().replace('As Of', 'as of')
        if 'REVISION #' in r:
            ri = r.index('REVISION #')
            cols = r[ri + 1:]
            comp = [i for i, c in enumerate(cols) if c and c.upper() not in META and c.upper() != 'DEVICE']
            tmpl = (ri, cols, comp)
            cur = new(*tmpl)
            continue
        if cur is None and tmpl and len(r) > tmpl[0] and any(r[tmpl[0] + 1:]):   # a titled table with no header of its own
            ri = tmpl[0]
            if r[ri] and len(r[ri]) <= 22 and re.search(r'\d', r[ri]):
                cur = new(*tmpl)
        if cur is not None and len(r) > cur['ri']:
            rev = r[cur['ri']]
            date = r[cur['ri'] - 1] if cur['ri'] >= 1 else ''
            rest = r[cur['ri'] + 1:]
            comps = {cur['cols'][i]: (rest[i] if i < len(rest) else '') for i in cur['comp']}
            if rev and len(rev) <= 22 and re.search(r'\d|B\.E\.T\.A', rev) and any(comps.values()):
                notes, tested, extra = [], {}, {}
                for i, c in enumerate(rest):
                    if not c or i in cur['comp']:
                        continue
                    h = cur['cols'][i].upper() if i < len(cur['cols']) else ''
                    if h in TESTERS:
                        tested[cur['cols'][i]] = c
                    elif h == 'ISSUE':
                        extra['PCB issue'] = c
                    elif h == 'DEVICE':
                        extra['Flash'] = c
                    elif re.fullmatch(r'(ATMEL|ALTERA|DEMUX\d?)\s*-.*', c, re.I) and len(c) < 40:
                        extra['DEMUX compatibility'] = c
                    else:
                        notes.append(c)
                status = 'not released' if date.upper() == 'NOT RELEASED' else ('released' if date.upper() == 'RELEASED' else '')
                # a lone "PL" / "PFV" marker in the first column is a tester initial, not data
                cur['rows'].append(dict(date=date if DATE.match(date) else '', status=status, rev=rev, comps=comps,
                                        notes=notes, tested=tested, extra=extra))
                continue
        # text only: a section title or a remark
        t = ' '.join(texts)
        if t in ('PFV', 'PFV | MAIN BOARD REVISIONS') or t.upper().startswith('AS OF'):
            continue
        t = re.sub(r'\s*AS OF [A-Z]+ \d+, \d{4}\s*', ' ', t).strip()
        if t.upper().startswith('PFV '):
            t = t[4:].strip()
        if t in ('Released', 'AMS Released', 'POD19 Released') or re.fullmatch(r'(AMS|POD19) Released( Tested By)?', t):
            title = t.replace(' Released', '').replace(' Tested By', '')
            title = {'AMS': 'DEMUX-3 FOR AMS8 UNITS', 'POD19': 'DEMUX-3 FOR POD19'}.get(title, title)
            cur = None
            continue
        is_title = (re.search(r'REVISIONS|UNITS|^Custom Projects$', t, re.I) or re.fullmatch(r'[A-Z0-9-]{4,12}', t)) and len(t) < 70
        if is_title:
            t = re.sub(r'\s*Tested By$', '', t)
            if re.fullmatch(r'(MAIN BOARD|FRONT PANEL|MLC\dR FRONT PANEL) REVISIONS', t, re.I) and title:
                base = re.sub(r' —.*', '', title)
                title = f'{base} — {t.title().replace("Mlc", "MLC")}'
            elif t == 'Custom Projects':
                title = f'{re.sub(r" —.*", "", title)} — custom projects'
            else:
                title = t
            cur = None
            continue
        if cur is not None and cur['rows']:
            cur['remarks'].append((len(cur['rows']), t))
        else:
            pending.append(t)
    for t in tables:
        for k in ('ri', 'cols', 'comp'):
            t.pop(k)
    return [t for t in tables if t['rows']], asof


PROGRAMMING = {
    'Altera': 'Products with the EPC1S configuration device are programmed with Quartus on the lab computer '
              '(Tools → Programmer, "Active Serial Programming" instead of JTAG, a .POF file).',
    'Lattice': 'Lattice LFXP3C parts are programmed with LSC ispVM (Scan, pick the device, open the .JED file, GO).',
    'Sharc': 'Boot EEPROMs are programmed with ChipWin (.LDR files from the debug folder); AT25F512 parts with the '
             'VisualDSP++ Flash Programmer (session ADSP-21262, AT25F512 driver).',
}


def parse(xlsx=XLSX, xls=XLS):
    book = read_xlsx(xlsx)
    old = read_xls(xls) if xls and os.path.exists(xls) else {}
    devices, sheets = {}, []

    def dev(code):
        return devices.setdefault(code, dict(code=code, parts=[], tables=[], related=[]))

    for sheet, rows in book.items():
        if sheet in ROLE:
            parts, notes, asof = flat(sheet, rows)
            for p in parts:
                codes, var = device_of(p['label'])
                for c in codes:
                    dev(c)['parts'].append(dict(p, variant=var))
            sheets.append(dict(sheet=sheet, kind='flat', asof=asof, rows=len(parts), notes=notes))
        elif sheet == 'OpenGear':
            ps = opengear(rows)
            for p in ps:
                c = re.match(r'([A-Z]+\d+[A-Z]*)', p['label']).group(1)
                dev(c)['parts'].append(dict(p, variant=p['label'] if p['label'] != c else ''))
            sheets.append(dict(sheet=sheet, kind='opengear', asof='as of June 8, 2009', rows=len(ps),
                               notes=['The software history of each openGear card is kept in its own software folder.']))
        else:
            tabs, asof = revisions(sheet, rows)
            for t in tabs:
                d = table_device(sheet, t['title'])
                t['device'] = d
                dev(d)['tables'].append(t)
                for o in also_on(sheet, t['title']):
                    if o != d:
                        dev(o)['related'].append(dict(title=t['title'], sheet=sheet, device=d))
            sheets.append(dict(sheet=sheet, kind='revisions', asof=asof, rows=sum(len(t['rows']) for t in tabs),
                               tables=[t['title'] for t in tabs], notes=[]))
    compare = []
    for sheet, rows in book.items():
        a = [' | '.join(trim(r)) for r in rows if trim(r)]
        b = [' | '.join(trim(r)) for r in old.get(sheet, []) if trim(r)]
        if not old:
            break
        if sheet not in old:
            compare.append(dict(sheet=sheet, what='only in the FULL HISTORY workbook'))
            continue
        for i, (x, y) in enumerate(zip(a, b)):
            if x != y:
                added = x[len(y):].strip(' |') if x.startswith(y) else ''
                compare.append(dict(sheet=sheet, row=y.split(' | ')[:3], added=added, old=y, new=x))
        if len(a) != len(b):
            compare.append(dict(sheet=sheet, what=f'{len(a)} rows in the FULL HISTORY workbook, {len(b)} in the .xls'))
    return dict(devices=devices, sheets=sheets, compare=compare, programming=PROGRAMMING,
                sources=dict(master=os.path.basename(xlsx), copy=os.path.basename(xls) if old else ''))



# ------------------------------------------------------------------ Markdown for the wiki (make_wiki.py)
def _md(s):
    return str(s or '').replace('|', '\\|').replace('\n', ' ').strip()


def _tbl(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    return '\n'.join(out + ['| ' + ' | '.join(_md(c) for c in r) + ' |' for r in rows]) + '\n'


def _wy(d):
    return f'{d[:4]}|{int(d[:4]) - 1967}' if d and d[:4].isdigit() else ''


def _when(r):
    return r['date'] or (r.get('status') or r.get('unreleased') or 'undated')


def _key(d):
    return d or '9999'


def _page(code):
    return re.sub(r'[^A-Za-z0-9]+', '-', code).strip('-') + '.md'


def _tested(t):
    return ', '.join(f'{k.title() if k.upper() == "BOB" else k} {v}' for k, v in t.items())


def latest(t):
    """The newest released row of a revision table (dated rows by date; else the last one listed)."""
    rs = [r for r in t['rows'] if r['status'] != 'not released']
    dated = [r for r in rs if r['date']]
    return max(dated, key=lambda r: r['date']) if dated else (rs or t['rows'])[-1]


def _change_lines(notes):
    out = []
    for n in notes:
        for ln in [x.strip() for x in re.split(r'\n|(?<=\.)\s+(?=\*)', n) if x.strip()]:
            out.append(ln.lstrip('*').strip())
    return out


def _version_table(t, label_device=None):
    out = []
    head = ['Year', 'Date', 'Revision'] + t['columns'] + ['Status', 'Tested / PCB']
    rem = {}
    for i, txt in t['remarks']:
        rem.setdefault(i, []).append(txt)
    chunk = []

    def flush():
        if chunk:
            out.append(_tbl(head, chunk))
            chunk.clear()
    for i, r in enumerate(t['rows'] + [None]):
        if i in rem:
            flush()
            out += [f'> {x.lstrip("*").strip()}' for x in rem[i]] + ['']
        if r is None:
            break
        ex = '; '.join(f'{k} {v}' for k, v in r['extra'].items())
        chunk.append([_wy(r['date']), r['date'] or '—', f"**{r['rev']}**"] + [r['comps'].get(c, '') for c in t['columns']] +
                     [r['status'] or ('released' if r['date'] else ''), '; '.join(x for x in (_tested(r['tested']), ex) if x)])
    flush()
    return out


def sections(code, data, has_page=lambda c: True):
    """## Software, ## Versions, ## Changes in each version for one device (lines of Markdown); [] if it has none."""
    d = data['devices'].get(code)
    if not d:
        return []
    devs = data['devices']
    rel = [(r, next(t for t in devs[r['device']]['tables'] if t['title'] == r['title'])) for r in d['related']]
    src = f"[engineering software listings](Software.md)"
    out = ['<a id="software"></a>', '', '## Software', '',
           f'_What runs on the {code}: every programmable part and the version Ward-Beck released for it, from the {src} '
           '(the FULL HISTORY workbook, kept to 2018|51)._', '']
    rows = []
    for p in sorted(d['parts'], key=lambda p: (p['sheet'] != 'Standard Products', p['label'], _key(p['date']))):
        rows.append([p['label'] + (f" ({p['variant']})" if p['variant'] and p['variant'] not in p['label'] else ''),
                     p['role'], p['chip'], p['osc'], f"**{p['version']}**" if p['version'] else
                     (f"{p['unreleased']} (not released)" if p['unreleased'] else '—'),
                     p['date'] or p.get('status') or '—', p['sheet']])
    for t in d['tables'] + [t for _, t in rel]:
        lr = latest(t)
        for c in t['columns']:
            v = lr['comps'].get(c, '')
            if v:
                rows.append([t['title'] + (f" ({t['device']})" if t['device'] != code else ''), f'{c} firmware',
                             '', '', f'**{v}** (in {lr["rev"]})', lr['date'] or lr['status'] or '—', t['sheet']])
    out.append(_tbl(['Part / board', 'What', 'Chip', 'Clock', 'Current version', 'Date', 'Sheet'], rows))
    if d['tables']:
        out += ['**Product firmware versions (PFV)**: ' + ' · '.join(
            f"{t['title']}: {len(t['rows'])} revisions, latest released **{latest(t)['rev']}**"
            + (f" ({latest(t)['date']})" if latest(t)['date'] else '') for t in d['tables']), '']
    roles = {p['sheet'] for p in d['parts'] if p['sheet'] != 'Altera'} | {c.upper() for t in d['tables'] for c in t['columns']}
    if any(p['chip'] == 'EPC1S' for p in d['parts']):   # the Quartus note is for the EPC1S configuration device
        roles.add('Altera')
    prog = [v for k, v in data['programming'].items() if k in roles or k.upper() in roles]
    if prog:
        out += ['**Programming:** ' + ' '.join(prog), '']
    if rel:
        out += ['**Also:** ' + ' · '.join(f"[{r['title']}]({_page(r['device'])}#software)" for r, _ in rel), '']
    folders = sorted({p['folder'] for p in d['parts'] if p['folder']})
    if folders:
        out += ['**Production files:** ' + ' · '.join(f'`{f}`' for f in folders), '']

    # ---- versions
    out += ['## Versions', '']
    if d['parts']:
        prow = [[_wy(p['date']), p['date'] or p.get('status') or '—', p['label'], p['chip'], p['version'] or '—', p['unreleased'] or '',
                 _tested(p['tested'])]
                for p in sorted(d['parts'], key=lambda p: (_key(p['date']), p['label']))]
        out += ['### Listed versions', '', _tbl(['Year', 'Date', 'Listed as', 'Chip', 'Released', 'Not released / work copy',
                                              'Tested'], prow)]
    for t in d['tables']:
        out += [f"### {t['title']}", '', f"_Sheet **{t['sheet']}**: one row per product firmware version, with the "
                'firmware of each board in it._', ''] + _version_table(t)
    for r, t in rel:
        out += [f"### {t['title']}", '', f"_From the [{r['device']}]({_page(r['device'])}#software) sheet: the build "
                f'used in the {code}._', ''] + _version_table(t)

    # ---- changes
    ch, quiet = [], []
    in_tables = {(r['rev'], r['date']) for t in d['tables'] for r in t['rows']}
    for p in d['parts']:
        lines = _change_lines([p['note']] if p['note'] else [])
        v = p['version'] or p['unreleased'] or p['label']
        if (v, p['date']) in in_tables:   # the same release, already listed from its revision sheet
            continue
        if lines:
            ch.append((_key(p['date']), p['date'] or p.get('status'), v, f"{p['label']} · {p['chip']}" if p['chip'] else p['label'], lines))
        else:
            quiet.append(v)
    for t in d['tables'] + [t for _, t in rel]:
        for r in t['rows']:
            lines = _change_lines(r['notes'])
            if r['extra'].get('DEMUX compatibility'):
                lines.append(f"DEMUX compatibility: {r['extra']['DEMUX compatibility']}")
            if lines:
                ch.append((_key(r['date']), r['date'] or r['status'], r['rev'], t['title'], lines))
            else:
                quiet.append(r['rev'])
    out += ['## Changes in each version', '']
    if ch:
        out += ['_What changed, in the words of the listing, oldest first._', '']
        for _, when, v, where, lines in sorted(ch, key=lambda x: (x[0], x[3])):
            w = f"{_wy(when)} · {when}" if when and when[:4].isdigit() else (when or 'undated')
            out.append(f'- **{v}** — {w} — _{where}_' + (f': {lines[0]}' if len(lines) == 1 else ''))
            if len(lines) > 1:
                out += [f'    - {x}' for x in lines]
        out.append('')
    if quiet:
        out += [f'_No change note in the listing for: {", ".join(dict.fromkeys(quiet))}._', '']
    return out


def family_pointer(code, data, pages):
    """A page with no listing of its own (AMS8-1AE …) points at its family's (AMS8-1)."""
    fam = sorted((c for c in data['devices'] if code.startswith(c) and code != c and re.match(r'[-A-Z]', code[len(c):])),
                 key=len)
    if not fam:
        return []
    c = fam[-1]
    d = data['devices'][c]
    bits = [f"{t['title']} {latest(t)['rev']}" for t in d['tables']] or \
           [f"{p['label']} {p['version']}" for p in d['parts'] if p['version']][:3]
    return ['<a id="software"></a>', '', '## Software', '',
            f'The software listings name the {code} only as part of the [{c}]({_page(c)}#software) family: its firmware, '
            f'versions and change notes are on that page' + (f' (latest: {"; ".join(bits)}).' if bits else '.'), '']


def index_page(data, pages, front):
    """PAGES/Software.md: every device in the listings, the sheets, programming notes, the two workbooks compared."""
    devs = data['devices']
    n_rows = sum(len(v['parts']) + sum(len(t['rows']) for t in v['tables']) for v in devs.values())
    out = [front(type='index', title='Software'), '# Software', '',
           'Firmware for every Ward-Beck device in the engineering **software listings**: the microcontroller, FPGA and DSP '
           f'parts in each one, every released version and what changed in it. **{len(devs)}** devices, **{n_rows}** '
           'version rows.', '',
           f"Master copy: `WBS - DATA SHUFFLER/{data['sources']['master']}` (the FULL HISTORY workbook, last notes 2018|51). "
           f"Checked row by row against `WBS - DATA SHUFFLER/{data['sources']['copy']}`, the 2016-06-01 copy: "
           'see [the two workbooks compared](#compared).', '',
           'Every device page has a **Software** section (each part and its current version), a **Versions** section '
           '(every revision) and **Changes in each version**. Devices with no other files in the archive have a page '
           'made from the listing alone.', '']
    rows = []
    for c in sorted(devs, key=lambda x: [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', x)]):
        v = devs[c]
        chips = sorted({p['chip'] for p in v['parts'] if p['chip']} |
                       {col for t in v['tables'] for col in t['columns']})
        n = len(v['parts']) + sum(len(t['rows']) for t in v['tables'])
        dates = sorted([p['date'] for p in v['parts'] if p['date']] + [r['date'] for t in v['tables'] for r in t['rows'] if r['date']])
        last = ' · '.join(latest(t)['rev'] for t in v['tables']) or ', '.join(dict.fromkeys(
            p['version'] for p in sorted(v['parts'], key=lambda p: _key(p['date']))[-2:] if p['version']))
        rows.append([f'[{c}]({_page(c)}#software)', 'archive page' if c in pages else 'listing only', ', '.join(chips),
                     str(n) + (f" + {len(v['related'])} shared" if v['related'] else ''),
                     f'{_wy(dates[0])} – {_wy(dates[-1])}' if dates else '—', last])
    out += [f'## Devices ({len(devs)})', '', _tbl(['Device', 'Page', 'Chips / boards', 'Versions', 'Dated', 'Latest'], rows)]
    out += ['## The sheets', '', _tbl(['Sheet', 'Kind', 'As of', 'Rows', 'Tables'],
            [[s['sheet'], {'flat': 'one row per device part', 'opengear': 'card release dates', 'revisions': 'product revisions'}[s['kind']],
              s['asof'] or '—', str(s['rows']), '; '.join(s.get('tables') or [])] for s in data['sheets']])]
    out += ['## Programming the parts', ''] + [f'- **{k}:** {v}' for k, v in data['programming'].items()] + [
        '- **PIC:** MPLAB IDE (8.36 / 8.43) with the ICD3 programmer; POD10 / POD10A / POD10R need MPLAB X.',
        '- Production programming files live under `H:\\Production\\PFiles\\…`; the listing warns, again and again: '
        '*do not use the working files — use the file in the specific folder.*', '']
    out += ['## How versions are numbered', '',
            '- `ABB1V103`, `V103`: the early form, product code + V + three digits (1.0.3).',
            '- `1.0.7.7`, `2.1.1.9`: product firmware version (PFV) on the revision sheets; 1.x for issue 1 boards, '
            '2.x for issue 2, 3.0.0.0 the assigned-input switcher; `C.1.0.x` custom builds (CBC mode 6, Dome mode 5).',
            '- `06VA0000`, `05AV0100`, `02AV0000`: the 2012|45 on form, two digits for the product (06 AMS8-1 / AMS16, 05 MLC8, '
            '03 AMS8-2, 02 DEMUX-4) then AV + build. The sheet notes that 06VA… should have been written 06AV…', '']
    out += ['<a id="compared"></a>', '', f"## The two workbooks compared ({len(data['compare'])} differences)", '',
            'The two files hold the same 15 sheets and the same rows. The FULL HISTORY workbook adds these notes, '
            'all from 2018|51, about the AMS8E-6 front panel board and the AUX connector:', '']
    out += [_tbl(['Sheet', 'Row (date · revision)', 'Added in FULL HISTORY'],
                 [[c['sheet'], ' · '.join(x for x in c.get('row', []) if x), c.get('added') or c.get('what', '')] for c in data['compare']])]
    names = sorted({(p['label'], c) for c, v in devs.items() for p in v['parts']})
    out += ['## Listing names and the devices they are filed under', '',
            '_How each row of the flat sheets was matched to a device page._', '',
            _tbl(['Name in the listing', 'Device'], [[n, f'[{c}]({_page(c)}#software)'] for n, c in names])]
    return '\n'.join(out)


def only_page(code, data, front):
    """A device known only from the listings."""
    d = data['devices'][code]
    labels = sorted({p['label'] for p in d['parts']} | {t['title'] for t in d['tables']})
    return '\n'.join([front(type='software', code=code, title=f'{code} software', tags=['software']),
                      f'# {code}', '', _tbl(['', ''], [['Type', 'device known from the software listings'],
                                                       ['Listed as', '; '.join(labels)],
                                                       ['Find', '[Everything finder](../everything.html) — no other files are filed under this code yet'],
                                                       ['All software', '[Software](Software.md)']])]
                     + sections(code, data))

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('out', nargs='?', default=os.path.join(HERE, 'data', 'software.json'),
                    help='the JSON to write (default tools/pipeline/data/software.json)')
    ap.add_argument('--xlsx', default=XLSX, help='the FULL HISTORY workbook (.xlsx)')
    ap.add_argument('--xls', default=XLS, help='the 2016 copy (.xls) to compare against; optional')
    ap.add_argument('--dry-run', action='store_true', help='parse and print the counts; write nothing')
    a = ap.parse_args()
    d = parse(a.xlsx, a.xls)
    n = sum(len(v['parts']) + sum(len(t['rows']) for t in v['tables']) for v in d['devices'].values())
    if not a.dry_run:
        with open(a.out, 'w', encoding='utf-8') as f:
            json.dump(d, f, indent=1, ensure_ascii=False)
    print(f'software: {len(d["devices"])} devices, {n} version rows, {len(d["compare"])} differences .xlsx vs .xls -> '
          + ('(dry run, not written)' if a.dry_run else a.out))


if __name__ == '__main__':
    main()
