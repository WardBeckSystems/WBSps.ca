"""Read the text inside CAD / EDA files into the timeline database (labels, title blocks, part values; no OCR).

  .dxf          TEXT / MTEXT / ATTRIB / block-attribute values (ezdxf)
  .dwg          printable strings (AutoCAD R11/R12 stores text in plain bytes)
  .pcb          Tango-PCB TEXT records, component references and types;  binary P-CAD: printable strings
  .brd          Eagle XML texts, element names and values
  .plt / .hpg   HPGL plotter labels (LB…^C)
  .dsn / .sch   OrCAD printable / UTF-16 strings
One `pages` row per file (method 'cad'); identical files are read once. Resumable.

usage: python3 extract_cad.py ARCHIVE_DIR DB_PATH
"""
import hashlib, os, re, sqlite3, sys
import xml.etree.ElementTree as ET

ARCHIVE, DB = sys.argv[1], sys.argv[2]
SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)
EXT = {'.dxf', '.dwg', '.pcb', '.brd', '.plt', '.hpg', '.dsn', '.sch'}
SNIFF = {'.bak', '.$$$', '.dbk', '', '.wrk', '.old', '.tmp'}   # backups / no extension: decide by the file's first bytes


def sniff(path):
    head = open(path, 'rb').read(64)
    if head.startswith(b'AC10'):
        return '.dwg'
    if head.lstrip().startswith(b';Tango'):
        return '.pcb'
    if b'OrCAD' in head or head[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        return '.dsn'
    if head.startswith(b'0\r\nSECTION') or head.startswith(b'  0\r\nSECTION') or b'SECTION' in head[:20]:
        return '.dxf'
    if b'<eagle' in head or b'eagle.dtd' in head:
        return '.brd'
    return None


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def strings(data, minlen=3):
    seen, out = set(), []
    found = [m.decode('ascii', 'ignore') for m in re.findall(rb'[\x20-\x7e]{%d,}' % minlen, data)]
    found += [m.decode('utf-16le', 'ignore') for m in re.findall(rb'(?:[\x20-\x7e]\x00){%d,}' % minlen, data)]
    for s in found:
        s = s.strip()
        if s and s not in seen and re.search(r'[A-Za-z]{2}|\d{2}', s) and not re.fullmatch(r'[\W_]+', s):
            seen.add(s)
            out.append(s)
    return out


def dxf_text(path):
    import ezdxf
    doc = ezdxf.readfile(path)
    out = []
    for layout in [doc.modelspace()] + [doc.blocks[b.name] for b in doc.blocks if not b.name.startswith('*')]:
        for e in layout:
            t = e.dxftype()
            if t == 'TEXT' or t == 'ATTRIB' or t == 'ATTDEF':
                out.append(e.dxf.text)
            elif t == 'MTEXT':
                out.append(e.plain_text())
            elif t == 'INSERT':
                out += [a.dxf.text for a in e.attribs]
    return '\n'.join(s for s in out if s and s.strip())


def tango_text(data):
    text = data.decode('latin-1', 'ignore')
    if not text.lstrip().startswith(';Tango'):
        return '\n'.join(strings(data, 4))   # binary P-CAD etc.
    out = []
    for m in re.finditer(r'^COMP\s+"([^"]*)"\s+"[^"]*"\s+"[^"]*"\s+"([^"]*)"', text, re.M):
        out.append(f'{m.group(1)} {m.group(2)}')
    out += [m.group(1) for m in re.finditer(r'^TEXT\s+"([^"]*)"', text, re.M) if not m.group(1).startswith('.')]
    out += [f'net {m.group(1)}' for m in re.finditer(r'^NET\s+"([^"]*)"', text, re.M)]
    return '\n'.join(out)


def eagle_text(path):
    root = ET.parse(path).getroot()
    out = [t.text for t in root.iter('text') if t.text]
    out += [f'{e.get("name")} {e.get("value", "")} {e.get("package", "")}'.strip() for e in root.iter('element')]
    out += [f'net {s.get("name")}' for s in root.iter('signal')]
    return '\n'.join(out)


def hpgl_text(data):
    return '\n'.join(m.decode('latin-1', 'ignore') for m in re.findall(rb'LB([^\x03]{1,200})\x03', data))


def read(path, ext):
    data = open(path, 'rb').read()
    if ext == '.dxf':
        try:
            return dxf_text(path)
        except Exception:
            return '\n'.join(strings(data, 3))
    if ext == '.pcb':
        return tango_text(data)
    if ext == '.brd':
        try:
            return eagle_text(path)
        except ET.ParseError:
            return '\n'.join(strings(data, 4))
    if ext in ('.plt', '.hpg'):
        return hpgl_text(data)   # lettering drawn as pen strokes has no text to recover
    return '\n'.join(strings(data, 3 if ext == '.dwg' else 4))


def main():
    con = sqlite3.connect(DB, timeout=60)
    n = 0
    seen = set()
    for root, _, files in os.walk(ARCHIVE):
        if SKIP.search('/' + os.path.relpath(root, ARCHIVE) + '/'):
            continue
        for fn in files:
            ext = os.path.splitext(fn)[1].lower()
            p = os.path.join(root, fn)
            if ext in SNIFF and not fn.endswith('.json'):
                try:
                    ext = sniff(p) or ext
                except OSError:
                    continue
            if ext not in EXT:
                continue
            h = sha(p)
            if h in seen or con.execute('SELECT 1 FROM documents WHERE sha256=?', (h,)).fetchone():
                continue
            seen.add(h)
            try:
                text = read(p, ext)
            except Exception as e:
                text = f'[unreadable: {e}]'
            con.execute('INSERT OR IGNORE INTO documents (sha256, path, code, category, pages, has_text_layer, pdf_creation_date) '
                        'VALUES (?,?,?,?,?,?,?)', (h, os.path.relpath(p, ARCHIVE), '', 'cad', 1, 1, ''))
            doc_id = con.execute('SELECT id FROM documents WHERE sha256=?', (h,)).fetchone()[0]
            con.execute('INSERT OR REPLACE INTO pages VALUES (?,?,?,?)', (doc_id, 1, 'cad', text))
            n += 1
            if n % 200 == 0:
                con.commit()
    con.commit()
    print(f'{n} CAD / EDA files read')


if __name__ == '__main__':
    main()
