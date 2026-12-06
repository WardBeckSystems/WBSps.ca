"""Ward-Beck's board manufacturing files (Gerber photoplots, NC drill tapes, aperture lists) and HPGL pen plots, brought
out of the archive (copied: WBSps.env stays as it is) and drawn live in the browser (cam.js, from extractors/src/camDraw.ts).

Found by what they hold, not by name: a Gerber layer (%FS…, G54D…, X…Y…D0n*), an Excellon tape (M48, or T1 and
X…Y… lines), an aperture list (Tango "Aperture Information", CADSTAR "PHOTOPLOTTER DEFINITION"), in folders and inside
ZIP files. Files in "wbsPS-NOT UPLOADED" are left out. A set is the files of one board, side by side.
Out: Engineering/CAM/<board>/  (the files, and cam.json: layers with their role, the aperture list, the unit)
     Engineering/Plots/<folder>/ (the .PLT files)  and  Engineering/CAM/index.html  (every board and plot, live)

usage: python3 -I import_cam.py ARCHIVE_DIR ROOT_2026
"""
import hashlib, json, os, re, shutil, sys, zipfile
from collections import defaultdict

ARCHIVE, ROOT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
HERE = os.path.dirname(os.path.abspath(__file__))
CAM, PLOTS = os.path.join(ROOT, 'Engineering', 'CAM'), os.path.join(ROOT, 'Engineering', 'Plots')
PRIVATE = re.compile(r'(?i)wbsPS-NOT UPLOADED')
ROLE = {'TOP': 'copper top', 'CMP': 'copper top', 'GTL': 'copper top', 'BOT': 'copper bottom', 'SLD': 'copper bottom', 'GBL': 'copper bottom',
        'SLK': 'silkscreen', 'SCR': 'silkscreen', 'GTO': 'silkscreen', 'SMK': 'solder mask', 'GTS': 'solder mask', 'CMK': 'component mask',
        'NCD': 'drill', 'EXL': 'drill', 'TAP': 'drill', 'XLN': 'drill'}
DRAW_ORDER = ['copper bottom', 'copper top', 'component mask', 'solder mask', 'silkscreen', 'drill drawing', 'drill']


def kind(name, data):
    head = data[:4000].decode('latin-1', 'replace')
    ext = os.path.splitext(name)[1][1:].upper()
    if 'Aperture Information' in head or 'PHOTOPLOTTER DEFINITION' in head:
        return 'apertures'
    if re.search(r'^M48|^T\d+\s*$', head, re.M) and re.search(r'^X[+-]?\d+Y?', head, re.M) and not re.search(r'D0[123]\*', head):
        return 'drill'
    if re.search(r'%FS[LT][AI]X\d\dY\d\d|G54D\d+\*|X-?\d+Y-?\d+D0[123]\*', head):
        return 'gerber'
    if ext in ('ME', 'TXT') and 'PHOTOPLOT' in head.upper():
        return 'readme'
    if ext == 'REP' or ext == 'STA':
        return 'report'
    if ext == 'GAP':
        return 'aperture map'
    return None


def main():
    sets = defaultdict(dict)   # (where) → {name: (bytes, kind, date)}
    plots = {}
    for root, dirs, files in os.walk(ARCHIVE):
        if PRIVATE.search(root):
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, ARCHIVE)
            up = f.upper()
            if up.endswith('.PLT'):
                data = open(p, 'rb').read()
                plots.setdefault(hashlib.sha256(data).hexdigest(), rel)
                continue
            if up.endswith('.ZIP'):
                try:
                    z = zipfile.ZipFile(p)
                except zipfile.BadZipFile:
                    continue
                for zi in z.infolist():
                    if zi.file_size > 20_000_000 or zi.is_dir():
                        continue
                    try:
                        data = z.read(zi)
                    except (NotImplementedError, zipfile.BadZipFile, OSError):   # 1990s DOS "implode": unzip still reads it
                        import subprocess
                        data = subprocess.run(['unzip', '-p', p, zi.filename], capture_output=True).stdout
                        if not data:
                            continue
                    k = kind(zi.filename, data)
                    if k:
                        sets[rel + '!'][os.path.basename(zi.filename)] = (data, k, f'{zi.date_time[0]}-{zi.date_time[1]:02d}-{zi.date_time[2]:02d}')
                continue
            if os.path.getsize(p) > 20_000_000 or f.endswith('.json'):
                continue
            ext = os.path.splitext(f)[1][1:].upper()
            if ext in ROLE or ext in ('DRL', 'APT', 'REP', 'STA', 'GAP', 'USR', 'ME', 'GBR', 'PHO', 'ART'):
                data = open(p, 'rb').read()
                k = kind(f, data)
                if k:
                    sets[os.path.dirname(rel)][f] = (data, k, '')
    # one copy of each board: the same layer files seen again (a ZIP of the folder, a second drive copy) are one set
    boards, seen = [], {}
    for where, members in sorted(sets.items(), key=lambda kv: (kv[0].endswith('!'), kv[0])):
        if not any(k == 'gerber' for _, k, _ in members.values()):
            continue
        sig = frozenset(hashlib.sha256(d).hexdigest() for d, k, _ in members.values() if k == 'gerber')
        stem0 = re.sub(r'\.[^.]+$', '', next(n for n, (d, k, _) in members.items() if k == 'gerber')).upper()
        agree = lambda b0: all(b0['members'][n][0] == members[n][0] for n in set(b0['members']) & set(members))
        same = next((s0 for s0, b0 in seen.items() if sig <= s0 or s0 <= sig or (b0['stem'].upper() == stem0 and agree(b0))), None)
        # a part copy of a set (another drive export holding some of its layers) is still that set
        if same is not None:
            b0 = seen[same]
            b0['copies'].append(where.rstrip('!'))
            for n, v in members.items():
                b0['members'].setdefault(n, v)   # a layer only that copy kept
            if not b0['date']:
                b0['date'] = max((dt for _, _, dt in members.values() if dt), default='')
            continue
        stem = re.sub(r'\.[^.]+$', '', next(n for n, (d, k, _) in members.items() if k == 'gerber'))
        place = where.rstrip('!').replace('\\', '/')
        label = re.sub(r'.*/(WBSps - )?', '', os.path.dirname(place) if where.endswith('!') else place)
        b = {'name': f'{stem} - {label}' if stem.upper() not in label.upper() else label, 'stem': stem, 'source': place, 'copies': [],
             'date': max((dt for _, _, dt in members.values() if dt), default=''), 'members': members}
        seen[sig] = b
        boards.append(b)
    if os.path.isdir(CAM):
        for d in os.listdir(CAM):
            if os.path.isdir(os.path.join(CAM, d)):
                shutil.rmtree(os.path.join(CAM, d))
    os.makedirs(CAM, exist_ok=True)
    out = []
    for b in boards:
        folder = re.sub(r'[^\w .()&+,-]+', '_', b['name']).strip()
        os.makedirs(os.path.join(CAM, folder), exist_ok=True)
        layers, aper, docs, unit = [], None, [], None
        for name, (data, k, _) in sorted(b['members'].items()):
            open(os.path.join(CAM, folder, name), 'wb').write(data)
            ext = os.path.splitext(name)[1][1:].upper()
            head = data[:6000].decode('latin-1', 'replace')
            if k == 'gerber':
                role = ROLE.get(ext, 'drill drawing' if ext == 'DRL' else 'layer')
                layers.append({'file': name, 'role': role, 'format': 'gerber'})
                if not re.search(r'%FS', head):
                    unit = unit or 1e-3   # CADSTAR "5.3", thousandths of an inch
            elif k == 'drill':
                layers.append({'file': name, 'role': 'drill', 'format': 'excellon'})
            elif k == 'apertures':   # the photoplotter's own table first (CADSTAR FILM.USR), then Tango's .APT, then a report's
                rank = 0 if 'PHOTOPLOTTER' in head else 1 if ext == 'APT' else 2
                if aper is None or rank < aper[0]:
                    aper = (rank, name)
                docs.append(name)
            else:
                docs.append(name)
        layers.sort(key=lambda l: DRAW_ORDER.index(l['role']) if l['role'] in DRAW_ORDER else 9)
        meta = {'name': b['name'], 'folder': folder, 'source': b['source'], 'copies': b['copies'], 'date': b['date'],
                'layers': layers, 'apertures': aper[1] if aper else None, 'unit': unit or 1e-4, 'documents': docs}
        json.dump(meta, open(os.path.join(CAM, folder, 'cam.json'), 'w'), indent=1)
        out.append(meta)
    if os.path.isdir(PLOTS):
        shutil.rmtree(PLOTS)
    plist = []
    for sha, rel in sorted(plots.items(), key=lambda kv: kv[1]):
        sub = re.sub(r'^.*?H drive/', '', rel.replace('\\', '/'))
        sub = re.sub(r'(^|/)WBSps - ', r'\1', sub)
        dst = os.path.join(PLOTS, sub)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(os.path.join(ARCHIVE, rel), dst)
        plist.append({'file': sub, 'source': rel, 'sha256': sha, 'bytes': os.path.getsize(dst)})
    json.dump({'boards': out, 'plots': plist}, open(os.path.join(CAM, 'cam_index.json'), 'w'), indent=1)
    page = open(os.path.join(HERE, 'cam_template.html'), encoding='utf-8').read()
    open(os.path.join(CAM, 'index.html'), 'w', encoding='utf-8').write(page)
    shutil.copy(os.path.join(HERE, 'cam.js'), os.path.join(ROOT, '_catalog', 'cam.js'))
    print(f'CAM: {len(out)} boards ({", ".join(b["name"] for b in out)}), {len(plist)} pen plots')


if __name__ == '__main__':
    main()
