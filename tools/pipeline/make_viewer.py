"""Write 2026/viewer.html (universal file viewer), 2026/FILE-TYPES.md (which application opens what) and
2026/_catalog/folders/<fnv1a of folder>.js (the files in each folder, for the viewer's first / previous / next / last and its
ribbon of thumbnails; the thumbnails are make_catalog.py's _catalog/thumbs/<sha1 of path>.jpg).

usage: python3 make_viewer.py ROOT_2026
"""
import glob, hashlib, json, os, re, sys
from collections import Counter

ROOT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))

# ext: (what it is, desktop application(s) on this machine, browser preview)
APPS = {
    'pdf':  ('PDF document', 'any browser; Document Viewer', 'native'),
    'jpg':  ('photo / scan', 'any browser; Image Viewer; GIMP', 'native'),
    'jpeg': ('photo / scan', 'any browser; Image Viewer; GIMP', 'native'),
    'png':  ('image', 'any browser; Image Viewer; GIMP', 'native'),
    'gif':  ('image', 'any browser; Image Viewer', 'native'),
    'txt':  ('text', 'any browser; Text Editor', 'native'),
    'docx': ('Word document (modern manuals)', 'LibreOffice Writer', 'PDF via LibreOffice'),
    'doc':  ('Word 97 document', 'LibreOffice Writer', 'PDF via LibreOffice'),
    'wpd':  ('WordPerfect document (original manuals)', 'LibreOffice Writer', 'PDF via LibreOffice'),
    'wp':   ('WordPerfect 5 document (original manuals)', 'LibreOffice Writer (rename to .wpd if it refuses)', 'PDF via LibreOffice'),
    'xlsx': ('Excel spreadsheet', 'LibreOffice Calc', 'PDF via LibreOffice'),
    'xls':  ('Excel 97 spreadsheet', 'LibreOffice Calc', 'PDF via LibreOffice'),
    'cdr':  ('CorelDRAW artwork (labels, front panels)', 'LibreOffice Draw; Inkscape', 'PDF via LibreOffice'),
    'psd':  ('Photoshop image', 'GIMP', 'PNG via ImageMagick'),
    'tif':  ('TIFF scan', 'GIMP; Image Viewer', 'PNG via ImageMagick'),
    'tiff': ('TIFF scan', 'GIMP; Image Viewer', 'PNG via ImageMagick'),
    'eps':  ('EPS artwork / logo', 'Inkscape; GIMP', 'PNG via ImageMagick'),
    'ai':   ('Illustrator artwork', 'Inkscape', 'none yet'),
    'dxf':  ('AutoCAD DXF drawing (footprints, panels)', 'LibreOffice Draw; Inkscape; KiCad (import)', 'SVG via ezdxf'),
    'dwg':  ('AutoCAD DWG drawing (R11/R12 mechanical)', 'needs a DWG viewer — ODA File Converter or DraftSight (not installed)', 'none yet'),
    'pcb':  ('Tango-PCB PLUS board layout (1980s DOS)', 'browser viewer here; KiCad after conversion (Engineering/PCB/)', 'interactive PCB viewer'),
    'brd':  ('Eagle board layout', 'KiCad (File → Import → Eagle); browser viewer here', 'interactive PCB viewer'),
    'dsn':  ('OrCAD Capture schematic (binary)', 'OrCAD Capture (not installed)', 'recovered text'),
    'sch':  ('OrCAD SDT schematic (DOS)', 'OrCAD SDT (not installed)', 'none yet'),
    'kicad_pcb': ('KiCad board', 'KiCad', 'SVG renders in Engineering/PCB/'),
    'kicad_sch': ('KiCad schematic', 'KiCad', 'none'),
    'svg':  ('vector drawing (renders, previews)', 'any browser; Inkscape', 'native'),
    'md':   ('Markdown note / wiki page', 'Obsidian; VS Code; any text editor', 'shown as text'),
}


SECTIONS = ('Modules', 'Products', 'Consoles', 'ADVERTISEMENTS', 'PARTS', 'Engineering', 'DOCUMENTS', 'PHOTOS')


def fnv(t):   # FNV-1a 32 over UTF-8: the same function is in viewer_template.html
    h = 0x811c9dc5
    for b in t.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return f'{h:08x}'


def natural(n):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', n)]


def folders():
    out = os.path.join(ROOT, '_catalog', 'folders')
    os.makedirs(out, exist_ok=True)
    for f in glob.glob(os.path.join(out, '*.js')):
        os.remove(f)
    thumbs = os.path.join(ROOT, '_catalog', 'thumbs')
    n = 0
    for sec in SECTIONS:
        for d, dirs, fs in os.walk(os.path.join(ROOT, sec)):
            dirs[:] = [x for x in dirs if not x.startswith(('.', '_')) and x not in ('node_modules', '__pycache__')]
            fs = sorted((f for f in fs if not f.startswith('.') and not f.endswith(('.md', '.json', '.html'))), key=natural)
            if not fs:
                continue
            rel = os.path.relpath(d, ROOT).replace(os.sep, '/')
            items = []
            for f in fs:
                t = hashlib.sha1(f'{rel}/{f}'.encode()).hexdigest()[:20]
                items.append([f, t if os.path.exists(os.path.join(thumbs, t + '.jpg')) else ''])
            with open(os.path.join(out, fnv(rel) + '.js'), 'w', encoding='utf-8') as fh:
                fh.write('window.WBS_FOLDER=' + json.dumps({'d': rel, 'f': items}, ensure_ascii=False, separators=(',', ':')) + ';')
            n += 1
    return n


def main():
    counts = Counter()
    for d in ('Modules', 'Products', 'Consoles', 'ADVERTISEMENTS', 'PARTS', 'Engineering'):
        for _, _, fs in os.walk(os.path.join(ROOT, d)):
            for f in fs:
                e = os.path.splitext(f)[1].lower().lstrip('.')
                if e and not f.endswith(('.json',)):
                    counts[e] += 1
    page = open(os.path.join(HERE, 'viewer_template.html'), encoding='utf-8').read()
    page = page.replace('/*APPS*/null', json.dumps({k: {'what': v[0], 'apps': v[1]} for k, v in APPS.items()}))
    with open(os.path.join(ROOT, 'viewer.html'), 'w', encoding='utf-8') as f:
        f.write(page)
    lines = ['# File types and how to open them', '',
             'Every file can be opened in the browser with `viewer.html?f=<path>` (links in the wiki, index and search do this). '
             'Formats a browser cannot show get a converted copy in `_previews/` (built by `tools/pipeline/make_previews.py`). '
             'The originals are never changed.', '',
             '| Type | Files | What it is | Desktop application | Browser preview |', '|---|---|---|---|---|']
    for e, n in counts.most_common():
        what, apps, prev = APPS.get(e, ('—', '—', 'none'))
        lines.append(f'| `.{e}` | {n:,} | {what} | {apps} | {prev} |')
    lines += ['', '## Not viewable yet', '',
              '- **DWG** (AutoCAD R11/R12, 108 files): needs the ODA File Converter or LibreDWG to turn them into DXF, '
              'after which the DXF path above applies.',
              '- **OrCAD .DSN / .SCH**: only text is recovered; drawings need OrCAD.', '']
    with open(os.path.join(ROOT, 'FILE-TYPES.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    print(f'viewer.html + FILE-TYPES.md ({len(counts)} file types), {folders()} folder lists')


if __name__ == '__main__':
    main()
