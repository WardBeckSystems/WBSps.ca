#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Write the universal file viewer and its folder lists, so every archive file opens in the browser with its neighbours.

viewer.html is viewer_template.html with the table of file types filled in (what each extension is and which desktop
application opens it). FILE-TYPES.md counts the files of each type in Modules, Products, Consoles, ADVERTISEMENTS,
PARTS and Engineering (following the Modules/<CAT>/<M> links into the clones; .git and build output left out).
For every folder of those sections (and DOCUMENTS, PHOTOS) a small script lists its files, so
the viewer can step first / previous / next / last and show a ribbon of thumbnails (make_catalog.py's
_catalog/thumbs/<sha1 of path>.jpg, used when present). Old folder lists are removed first.

Reads:   tools/pipeline/viewer_template.html; ROOT_2026 (WBSps.ca/2026, the archive working tree; Modules/<CAT>/<M>
         are links to the module clones in WBSps.ca/Github.WardBeckSystems); ROOT_2026/_catalog/thumbs
Writes:  ROOT_2026/viewer.html, ROOT_2026/FILE-TYPES.md, ROOT_2026/_catalog/folders/<fnv1a of folder>.js (all replaced)
Status:  active (run_all.sh, after make_previews.py)
Rerun:   safe; everything it writes is rebuilt from the tree each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_viewer.py --help
    python3 tools/pipeline/make_viewer.py --dry-run       # count file types and folders, nothing written
    python3 tools/pipeline/make_viewer.py [ROOT_2026]     # write the viewer, FILE-TYPES.md and the folder lists

Tutorial:
    1. Change the viewer itself in viewer_template.html (the FNV-1a hash there must match fnv() here), or add a file
       type to APPS below.
    2. Run this; it prints the number of file types and folder lists.
    3. Open ROOT_2026/viewer.html?f=<a 2026 path> and step through a folder; make_html.py renders FILE-TYPES.md.

Related: tools/pipeline/viewer_template.html, tools/pipeline/make_previews.py, tools/pipeline/make_html.py
"""
import argparse, glob, hashlib, json, os, re
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
ROOT = None   # the archive working tree, set by main()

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


SKIP = ('node_modules', '__pycache__', 'target')   # build output, never archive files
SECTIONS = ('Modules', 'Products', 'Consoles', 'ADVERTISEMENTS', 'PARTS', 'Engineering', 'DOCUMENTS', 'PHOTOS')


def fnv(t):   # FNV-1a 32 over UTF-8: the same function is in viewer_template.html
    h = 0x811c9dc5
    for b in t.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return f'{h:08x}'


def natural(n):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', n)]


def folders(dry_run=False):
    out = os.path.join(ROOT, '_catalog', 'folders')
    if not dry_run:
        os.makedirs(out, exist_ok=True)
        for f in glob.glob(os.path.join(out, '*.js')):
            os.remove(f)
    thumbs = os.path.join(ROOT, '_catalog', 'thumbs')
    n = 0
    for sec in SECTIONS:
        for d, dirs, fs in os.walk(os.path.join(ROOT, sec), followlinks=True):   # Modules/<CAT>/<M> are links to the clones
            dirs[:] = [x for x in dirs if not x.startswith(('.', '_')) and x not in SKIP]
            fs = sorted((f for f in fs if not f.startswith('.') and not f.endswith(('.md', '.json', '.html'))), key=natural)
            if not fs:
                continue
            n += 1
            if dry_run:
                continue
            rel = os.path.relpath(d, ROOT).replace(os.sep, '/')
            items = []
            for f in fs:
                t = hashlib.sha1(f'{rel}/{f}'.encode()).hexdigest()[:20]
                items.append([f, t if os.path.exists(os.path.join(thumbs, t + '.jpg')) else ''])
            with open(os.path.join(out, fnv(rel) + '.js'), 'w', encoding='utf-8') as fh:
                fh.write('window.WBS_FOLDER=' + json.dumps({'d': rel, 'f': items}, ensure_ascii=False, separators=(',', ':')) + ';')
    return n


def main():
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count file types and folders, write nothing')
    args = ap.parse_args()
    ROOT = os.path.abspath(args.root)
    counts = Counter()
    for d in ('Modules', 'Products', 'Consoles', 'ADVERTISEMENTS', 'PARTS', 'Engineering'):
        for _, dirs, fs in os.walk(os.path.join(ROOT, d), followlinks=True):
            dirs[:] = [x for x in dirs if not x.startswith('.') and x not in SKIP]   # not a clone's .git or build output
            for f in fs:
                e = os.path.splitext(f)[1].lower().lstrip('.')
                if e and not f.endswith(('.json',)):
                    counts[e] += 1
    if args.dry_run:
        print(f'dry run: {len(counts)} file types, {folders(dry_run=True)} folder lists; nothing written')
        return
    with open(os.path.join(HERE, 'viewer_template.html'), encoding='utf-8') as f:
        page = f.read()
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
