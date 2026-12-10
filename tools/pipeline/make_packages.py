#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Build one downloadable zip per model, so a visitor can take a device's documents and drawings home in one file.

For every model filed under Modules/, Products/ or Consoles/Models/ in the archive working tree, picks its manuals and
documents, title-block drawings, PCB / CAD files, the RTO-144 connection sheet, the KiCad board (Engineering/PCB) when
one exists, one front photo, every picked file's .md note (module files: <M>/OCR/<name>.md, tools/module_layout.py),
the model's Engineering/<code>/ design folder, and a generated README.md (name, dates, prices, drawings, file index).
Photo sets are left out. JPEG / PDF / zip members are stored, text is deflated. The list of what goes in (names and
SHA-256) is kept in the zip comment; a zip whose list is unchanged is not rebuilt.

Reads:   DB tables files, modules, prices, title_blocks; ROOT_2026 (WBSps.ca/2026: Modules/<CAT>/<M> are links to the
         module clones in WBSps.ca/Github.WardBeckSystems), ROOT_2026/Engineering/PCB/boards.json
Writes:  ROOT_2026/_packages/<code>.zip (written as .zip.part, then moved into place)
Status:  active (run_all.sh, after make_wiki.py; make_wiki.py runs again after it to link the packages)
Rerun:   safe; only zips whose contents changed are rebuilt
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_packages.py --help
    python3 tools/pipeline/make_packages.py --dry-run               # how many zips would be built or kept, nothing written
    python3 tools/pipeline/make_packages.py [DB_PATH] [ROOT_2026]    # build the zips

Tutorial:
    1. Run after build.py / module_extras.py have filed the files and make_wiki.py has stored modules.name.
    2. Check the line "N packages built, K up to date". A model with no documents or drawings gets no zip.
    3. Open one zip and read its README.md; then run make_wiki.py again so the device page links its package.
    4. The zips are not published on GitHub Pages (make_site.py skips _packages/); they stay in the working tree.

Related: tools/pipeline/make_wiki.py, tools/pipeline/make_site.py, tools/module_layout.py
"""
import argparse, datetime, hashlib, json, os, re, sqlite3, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
sys.path.insert(0, os.path.join(TOP, 'tools'))
from module_layout import note_for   # noqa: E402  module files: note in <M>/OCR/; everywhere else beside the file

DB = ROOT = OUT = None   # set by main() from the command line
DOC = {'.pdf', '.docx', '.doc', '.wpd', '.wp', '.xlsx', '.xls', '.txt', '.rtf'}
CAD = {'.pcb', '.brd', '.dsn', '.sch', '.dwg', '.dxf', '.plt', '.net', '.cdr', '.eps', '.lib'}
STORED = {'.jpg', '.jpeg', '.png', '.gif', '.pdf', '.zip', '.docx', '.xlsx', '.tif', '.tiff', '.psd'}
DRAW = re.compile(r'\d{3,6}[-_ .]0[1-9][-_ .]\d{3}')


def main():
    global DB, ROOT, OUT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count the zips that would be built, write nothing')
    args = ap.parse_args()
    DB, ROOT = args.db, os.path.abspath(args.root)
    OUT = os.path.join(ROOT, '_packages')
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    if not args.dry_run:
        os.makedirs(OUT, exist_ok=True)
    mods = {r[0]: r for r in con.execute('SELECT code, category, year, year_source, year_detail, confidence, '
                                          'COALESCE(name, "") FROM modules')} if 'name' in [
        c[1] for c in con.execute('PRAGMA table_info(modules)')] else {}
    prices, drawings = {}, {}
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    if 'prices' in have:
        for code, desc, price, cur, kind, year in con.execute('SELECT code, description, price, currency, kind, year FROM prices ORDER BY year'):
            prices.setdefault(code, []).append((year, kind, price, cur, desc))
    if 'title_blocks' in have:
        for src, number, title, year, drawn in con.execute('SELECT source, number, title, year, drawn FROM title_blocks'):
            drawings.setdefault(src, (number, title, year, drawn))
    boards = {}
    bj = os.path.join(ROOT, 'Engineering', 'PCB', 'boards.json')
    if os.path.exists(bj):
        with open(bj, encoding='utf-8') as f:
            boards = {b['sha256']: b for b in json.load(f) if b.get('sha256')}

    by_code = {}
    for dest, sha in con.execute('SELECT dest, sha256 FROM files'):
        parts = dest.split('/')
        if len(parts) < 4 or not (parts[0] in ('Modules', 'Products') or parts[:2] == ['Consoles', 'Models']):
            continue
        by_code.setdefault(parts[2], []).append((dest, sha))
    made = kept = 0
    for code, files in sorted(by_code.items()):
        pick, photo = [], None
        for dest, sha in files:
            p = os.path.join(ROOT, dest)
            if not os.path.exists(p):
                continue
            ext = os.path.splitext(dest)[1].lower()
            base = os.path.basename(dest)
            if ext in DOC or ext in CAD or DRAW.search(base) or 'RTO-144' in base or dest in drawings:
                pick.append((dest, sha))
            elif photo is None and ext in ('.jpg', '.jpeg', '.png') and re.search(r'front|panel', base, re.I):
                photo = (dest, sha)
        if photo:
            pick.append(photo)
        if not pick:
            continue
        out = os.path.join(OUT, re.sub(r'[^A-Za-z0-9.-]+', '-', code) + '.zip')
        # fingerprint of what goes in (names + content hashes), kept in the zip comment: rebuild only when it changes
        sig = hashlib.sha256('\n'.join(sorted(f'{d}|{h}' for d, h in pick)).encode()).hexdigest()
        if os.path.exists(out):
            try:
                with zipfile.ZipFile(out) as old:
                    same = old.comment.decode() == sig
            except (zipfile.BadZipFile, UnicodeDecodeError):
                same = False
            if same:
                kept += 1
                continue
        if args.dry_run:
            made += 1
            continue
        m = mods.get(code)
        lines = [f'# {code}' + (f' — {m[6]}' if m and m[6] else ''), '',
                 f'Ward-Beck Systems archive package, built {datetime.date.today().isoformat()} from WBSps.ca 2026.', '']
        if m:
            lines += [f'- **Category:** {m[1]}', f'- **Earliest dated evidence:** {m[2] or "not dated"} ({m[3] or "—"}) {m[4] or ""}',
                      f'- **Confidence:** {m[5] or "—"}', '']
        if prices.get(code):
            lines += ['## Prices', '', '| Year | Kind | Price | Listed as |', '|---|---|---|---|']
            lines += [f'| {y} | {k} | {f"{v:,.2f} {c}".strip() if v is not None else "on request"} | {d} |' for y, k, v, c, d in prices[code]]
            lines.append('')
        lines += ['## Files', '', '| File | Drawing | Title | Year | Drawn |', '|---|---|---|---|---|']
        with zipfile.ZipFile(out + '.part', 'w') as z:
            for dest, sha in pick:
                p = os.path.join(ROOT, dest)
                arc = 'files/' + os.path.basename(dest)
                ext = os.path.splitext(dest)[1].lower()
                z.write(p, arc, compress_type=zipfile.ZIP_STORED if ext in STORED else zipfile.ZIP_DEFLATED)
                if os.path.exists(note_for(p)):
                    z.write(note_for(p), arc + '.md', compress_type=zipfile.ZIP_DEFLATED)
                b = boards.get(sha)
                if b and b.get('kicad_pcb'):
                    kp = os.path.join(ROOT, 'Engineering', 'PCB', b['kicad_pcb'])
                    if os.path.exists(kp):
                        z.write(kp, 'kicad/' + os.path.basename(kp), compress_type=zipfile.ZIP_DEFLATED)
                dw = drawings.get(dest, ('', '', '', ''))
                lines.append(f'| {os.path.basename(dest)} | {dw[0] or ""} | {dw[1] or ""} | {dw[2] or ""} | {dw[3] or ""} |')
            eng = os.path.join(ROOT, 'Engineering', code)
            if os.path.isdir(eng):   # KiCad / SPICE design work for this model
                for r, _, fs in os.walk(eng):
                    for f in fs:
                        z.write(os.path.join(r, f), 'design/' + os.path.relpath(os.path.join(r, f), eng), compress_type=zipfile.ZIP_DEFLATED)
            z.writestr('README.md', '\n'.join(lines) + '\n', compress_type=zipfile.ZIP_DEFLATED)
            z.comment = sig.encode()
        os.replace(out + '.part', out)
        made += 1
    print(f'{"dry run: " if args.dry_run else ""}{made} packages {"to build" if args.dry_run else "built"}, '
          f'{kept} up to date, in {OUT}')


if __name__ == '__main__':
    main()
