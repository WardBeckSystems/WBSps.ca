"""Build a downloadable package per model: 2026/_packages/<code>.zip

Each zip holds the model's manuals and documents, title-block drawings, PCB / CAD files, the RTO-144 connection sheet,
the KiCad board (Engineering/PCB) when one exists, one front photo, every included file's .md note, and a generated
README.md (name, dates, prices, drawings, file index). Photo sets are left out; they stay browsable in the folder.
JPEG / PDF / zip members are stored (already compressed), text is deflated. A zip whose file list is unchanged is kept.

usage: python3 make_packages.py DB_PATH ROOT_2026
"""
import datetime, hashlib, json, os, re, sqlite3, sys, zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import note_for   # module files: note in <M>/OCR/; everywhere else beside the file

DB, ROOT = sys.argv[1], os.path.abspath(sys.argv[2])
OUT = os.path.join(ROOT, '_packages')
DOC = {'.pdf', '.docx', '.doc', '.wpd', '.wp', '.xlsx', '.xls', '.txt', '.rtf'}
CAD = {'.pcb', '.brd', '.dsn', '.sch', '.dwg', '.dxf', '.plt', '.net', '.cdr', '.eps', '.lib'}
STORED = {'.jpg', '.jpeg', '.png', '.gif', '.pdf', '.zip', '.docx', '.xlsx', '.tif', '.tiff', '.psd'}
DRAW = re.compile(r'\d{3,6}[-_ .]0[1-9][-_ .]\d{3}')


def main():
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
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
        boards = {b['sha256']: b for b in json.load(open(bj, encoding='utf-8')) if b.get('sha256')}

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
                if zipfile.ZipFile(out).comment.decode() == sig:
                    kept += 1
                    continue
            except (zipfile.BadZipFile, UnicodeDecodeError):
                pass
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
    print(f'{made} packages built, {kept} up to date, in _packages/')


if __name__ == '__main__':
    main()
