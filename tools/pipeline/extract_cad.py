#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Read the text inside the archive's CAD / EDA files (labels, title blocks, part values) into the timeline database, without OCR.

Each kind is read its own way:
  .dxf          TEXT / MTEXT / ATTRIB / block-attribute values (ezdxf; printable strings if ezdxf fails)
  .dwg          printable strings (AutoCAD R11/R12 keeps text as plain bytes)
  .pcb          Tango-PCB COMP / TEXT / NET records; binary P-CAD: printable strings
  .brd          Eagle XML texts, element names and values, signal names
  .plt / .hpg   HPGL plotter labels (LB...^C); lettering drawn as pen strokes has no text to recover
  .dsn / .sch   OrCAD printable and UTF-16 strings
Backups and files without an extension (.bak .$$$ .dbk .wrk .old .tmp) are recognised by their first bytes. One
`pages` row per file (method 'cad'); identical files are read once.

Reads:   ARCHIVE_DIR (WBSps.ca/WBSps.env, and tools/pipeline/data/unzipped for zip contents; run_all.sh runs both)
Writes:  DB tables documents (category 'cad') and pages (method 'cad'); new files only
Status:  active (run_all.sh, after extract_office.py)
Rerun:   yes, resumable: a file already stored (same SHA-256) is skipped
Needs:   ezdxf (python package) for DXF; otherwise standard library

Usage:
    python3 tools/pipeline/extract_cad.py --help
    python3 tools/pipeline/extract_cad.py ARCHIVE_DIR DB --dry-run   # how many new CAD files, nothing written
    python3 tools/pipeline/extract_cad.py WBSps.env tools/pipeline/wbs_timeline.db
    python3 tools/pipeline/extract_cad.py tools/pipeline/data/unzipped tools/pipeline/wbs_timeline.db

Tutorial:
    1. Lay the archive view out first (archive_store.py view) and unpack the zips (unzip_all.py); run_all.sh does both.
    2. It prints "N CAD / EDA files read"; a page that says "[unreadable: ...]" names the error for that file.
    3. find_dates.py and make_mentions.py then use the text (dates in title blocks, module numbers on drawings).

Related: tools/pipeline/extract_office.py, tools/pipeline/unzip_all.py, tools/pipeline/import_cam.py, tools/pipeline/import_orcad.py
"""
import argparse, collections, hashlib, os, re, sqlite3
import xml.etree.ElementTree as ET

SKIP = re.compile(r'/forum/|/attachments/|/gallery|/compiled/', re.I)
EXT = {'.dxf', '.dwg', '.pcb', '.brd', '.plt', '.hpg', '.dsn', '.sch'}
SNIFF = {'.bak', '.$$$', '.dbk', '', '.wrk', '.old', '.tmp'}   # backups / no extension: decide by the file's first bytes


def sniff(path):
    with open(path, 'rb') as f:
        head = f.read(64)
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
    with open(path, 'rb') as f:
        data = f.read()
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
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('archive', help='the folder to read: WBSps.ca/WBSps.env or tools/pipeline/data/unzipped')
    ap.add_argument('db', help='the timeline database, tools/pipeline/wbs_timeline.db')
    ap.add_argument('--dry-run', action='store_true', help='count the new CAD files by kind, write nothing')
    a = ap.parse_args()
    ARCHIVE, DB = a.archive, a.db
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=60) if a.dry_run else sqlite3.connect(DB, timeout=60)
    would = collections.Counter()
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
            if a.dry_run:
                would[ext] += 1
                continue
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
    if a.dry_run:
        print(f'{sum(would.values())} new CAD / EDA files would be read (nothing written):', dict(would))
        return
    con.commit()
    print(f'{n} CAD / EDA files read')


if __name__ == '__main__':
    main()
