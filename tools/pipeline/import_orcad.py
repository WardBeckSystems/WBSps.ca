"""Ward-Beck's OrCAD (SDT, DOS) schematics, netlists and bills of materials, brought out of the archive (copied:
WBSps.env stays as it is) and drawn live on Engineering/ORCAD/index.html.

What is read from each file:
  .SCH  OrCAD SDT "32bit Schematic" (binary): the title block (title, drawing number, date), every part placed on the
        sheet (record type 3: its position, reference and value), net labels (type 7) and ports (type 9) where they sit,
        and the sheets it calls. The part symbols themselves live in OrCAD's libraries, which the archive does not hold,
        so a part is drawn as a box; what it connects to comes from the netlist.
  .NET  OrCAD PCB II netlist: parts [reference, footprint, value] and nets (name, part,pin …)
  .BOM  the bill of materials: item, quantity, references, part
Found in folders and inside ZIP files; "wbsPS-NOT UPLOADED" is left out; the same file seen twice is kept once.
Out: Engineering/ORCAD/<project>/ (the files, and orcad.json) and Engineering/ORCAD/index.html (orcad_index.json).

usage: python3 -I import_orcad.py ARCHIVE_DIR ROOT_2026
"""
import hashlib, json, os, re, shutil, struct, subprocess, sys, zipfile
from collections import defaultdict

ARCHIVE, ROOT = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, 'Engineering', 'ORCAD')
PRIVATE = re.compile(r'(?i)wbsPS-NOT UPLOADED')
EXT = ('.SCH', '.NET', '.BOM', '.LIB')


def pstr(d, i):
    """A length-prefixed string at d[i], or (None, i)."""
    if i >= len(d):
        return None, i
    n = d[i]
    s = d[i + 1:i + 1 + n]
    if n and len(s) == n and all(32 <= c < 127 for c in s):
        return s.decode('ascii'), i + 1 + n
    return None, i


def read_sch(d):
    """Title block, parts, labels, ports and sub-sheets of an SDT schematic."""
    out = {'title': '', 'number': '', 'date': '', 'company': [], 'parts': [], 'labels': [], 'ports': [], 'sheets': []}
    head = d[:0x400]
    strs = []
    for m in re.finditer(rb'[\x20-\x7e]{3,}', head):   # each string carries its length in the byte before it
        a, t = m.start(), m.group()
        if a and 3 <= d[a - 1] <= len(t):
            t = t[:d[a - 1]]
        elif len(t) > 3 and t[0] - 1 <= len(t) - 1 and not chr(t[0]).isalnum() and t[0] >= 3:   # the length byte was printable
            t = t[1:1 + t[0]]
        strs.append(t.decode('latin-1').strip())
    for s in strs:
        if re.match(r'^[A-Z]?\s?\d{2}-\d{3}-\d{2}-\d{3}', s) or re.match(r'^[A-D] \d', s):
            out['number'] = out['number'] or s
        elif re.search(r'(19|20)\d\d', s) and re.search(r'[A-Za-z]{3}', s) and len(s) < 30:
            out['date'] = out['date'] or s
        elif 'OrCAD' in s or s in ('x100',):
            continue
        elif not out['title'] and len(s) > 4 and not re.search(r'WARD-BECK|PROGRESS|SCARBOROUGH|M1H', s):
            out['title'] = s
        elif re.search(r'WARD-BECK|PROGRESS|SCARBOROUGH|M1H', s):
            out['company'].append(s)
    # parts: 03 00 ?? 00 68 00 00 00, then x, y; the reference and value follow as length-prefixed strings
    for m in re.finditer(rb'\x03\x00[\x00-\xff]\x00\x68\x00\x00\x00', d):
        i = m.end()
        if i + 4 > len(d):
            continue
        x, y = struct.unpack_from('<hh', d, i)
        ref = val = None
        for j in range(i + 4, min(len(d), i + 140)):
            r, k = pstr(d, j)
            if r and re.match(r'^[A-Z]{1,4}\d{1,4}[A-Z]?$|^[A-Z]{1,3}\?$', r):
                v, _ = pstr(d, k)
                ref, val = r, v
                break
        if ref:
            out['parts'].append({'ref': ref, 'value': val or '', 'x': x, 'y': y})
    # labels (07 00 ..) and ports (09 00 ..): x, y, flags, then the text
    for typ, key in ((7, 'labels'), (9, 'ports')):
        for m in re.finditer(bytes([typ]) + rb'\x00[\x00-\xff]\x00[\x08-\x40]\x00\x00\x00', d):
            i = m.end()
            if i + 7 > len(d):
                continue
            x, y = struct.unpack_from('<hh', d, i)
            s, _ = pstr(d, i + 6) if typ == 7 else pstr(d, i + 8)
            if s and 0 <= x < 20000 and 0 <= y < 20000:
                out[key].append({'text': s, 'x': x, 'y': y})
    out['sheets'] = sorted(set(re.findall(r'[A-Z0-9_]{2,8}\.SCH', d.decode('latin-1'))))
    return out


def read_net(t):
    parts, nets = [], []
    for m in re.finditer(r'\[\s*\n([^\n]*)\n([^\n]*)\n([^\n]*)', t):
        parts.append({'ref': m.group(1).strip(), 'footprint': m.group(2).strip(), 'value': m.group(3).strip()})
    for m in re.finditer(r'\(\s*\n([^\n]*)\n(.*?)\)', t, re.S):
        nodes = [n.strip() for n in m.group(2).split('\n') if ',' in n]
        nets.append({'name': m.group(1).strip(), 'nodes': nodes})
    title = t.split('\n')[0].strip()
    return {'header': [l.rstrip() for l in t.split('\n')[:3]], 'parts': parts, 'nets': nets, 'title': re.split(r'\s{3,}', title)[0]}


def read_bom(t):
    items, cur = [], None
    for line in t.splitlines():
        m = re.match(r'^\s+(\d+)\s+(\d+)\s+(\S+)\s+(.*\S)?\s*$', line)
        if m:
            cur = {'item': int(m.group(1)), 'qty': int(m.group(2)), 'refs': m.group(3).strip(','), 'part': (m.group(4) or '').strip()}
            items.append(cur)
        elif cur and re.match(r'^\s{10,}([A-Z0-9,]+)\s*$', line):
            cur['refs'] += ',' + line.strip().strip(',')
    return items


def main():
    found = {}   # sha → (archive place, name, bytes)
    for root, dirs, files in os.walk(ARCHIVE):
        if PRIVATE.search(root):
            dirs[:] = []
            continue
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, ARCHIVE)
            if f.upper().endswith(EXT):
                data = open(p, 'rb').read()
                found.setdefault(hashlib.sha256(data).hexdigest(), (os.path.dirname(rel), f, data))
            elif f.upper().endswith('.ZIP'):
                try:
                    z = zipfile.ZipFile(p)
                    names = [zi for zi in z.infolist() if zi.filename.upper().endswith(EXT)]
                except zipfile.BadZipFile:
                    continue
                for zi in names:
                    try:
                        data = z.read(zi)
                    except (NotImplementedError, zipfile.BadZipFile, OSError):
                        data = subprocess.run(['unzip', '-p', p, zi.filename], capture_output=True).stdout
                    if data:
                        found.setdefault(hashlib.sha256(data).hexdigest(), (rel + '!', os.path.basename(zi.filename), data))
    # one project per folder, whichever drive export (or ZIP in it) a file came from
    norm = lambda place: re.sub(r'(^|/)WBSps - ', r'\1', re.sub(r'^.*?H drive/', '', place.rstrip('!').replace('\\', '/')))
    groups, where = defaultdict(dict), {}
    for sha, (place, name, data) in sorted(found.items(), key=lambda kv: kv[1][0]):
        key = norm(place)
        groups[key].setdefault(name, data)
        where.setdefault(key, place.rstrip('!'))
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT)
    projects, used = [], set()
    for place in sorted(groups):
        files = groups[place]
        label = place
        folder = re.sub(r'[^\w .()&+,-]+', '_', label.replace('/', ' - ')).strip()[:120]
        while folder in used:
            folder += ' (2)'
        used.add(folder)
        os.makedirs(os.path.join(OUT, folder))
        sheets, nets, boms = [], [], []
        for name, data in sorted(files.items()):
            open(os.path.join(OUT, folder, name), 'wb').write(data)
            up = name.upper()
            if up.endswith('.SCH') and data[:4] == b'x100':
                s = read_sch(data)
                s['file'] = name
                sheets.append(s)
            elif up.endswith('.NET'):
                n = read_net(data.decode('latin-1').replace('\r', ''))
                n['file'] = name
                nets.append(n)
            elif up.endswith('.BOM'):
                boms.append({'file': name, 'header': data.decode('latin-1').replace('\r', '').split('\n')[:3],
                             'items': read_bom(data.decode('latin-1').replace('\r', ''))})
        if not (sheets or nets or boms):
            shutil.rmtree(os.path.join(OUT, folder))
            continue
        title = next((s['title'] for s in sheets if s['title']), '') or next((n['title'] for n in nets if n['title']), '')
        number = next((s['number'] for s in sheets if s['number']), '')
        meta = {'name': label, 'folder': folder, 'source': where[place], 'title': title, 'number': number,
                'date': next((s['date'] for s in sheets if s['date']), ''), 'sheets': sheets, 'netlists': nets, 'boms': boms,
                'libraries': sorted(n for n in files if n.upper().endswith('.LIB'))}
        json.dump(meta, open(os.path.join(OUT, folder, 'orcad.json'), 'w'), indent=1)
        projects.append({k: meta[k] for k in ('name', 'folder', 'source', 'title', 'number', 'date')} |
                        {'sheets': len(sheets), 'parts': sum(len(s['parts']) for s in sheets), 'nets': sum(len(n['nets']) for n in nets),
                         'bom_items': sum(len(b['items']) for b in boms)})
    json.dump(projects, open(os.path.join(OUT, 'orcad_index.json'), 'w'), indent=1)
    shutil.copy(os.path.join(HERE, 'orcad_template.html'), os.path.join(OUT, 'index.html'))
    print(f'OrCAD: {len(projects)} projects, {sum(p["sheets"] for p in projects)} schematic sheets, '
          f'{sum(p["nets"] for p in projects)} nets, {sum(p["bom_items"] for p in projects)} BOM lines')


if __name__ == '__main__':
    main()
