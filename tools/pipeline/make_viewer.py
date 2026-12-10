#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Write the universal file viewer and its folder lists, so every archive file opens in the browser with its neighbours.

viewer.html is viewer_template.html with the table of file types filled in (what each extension is and which desktop
application opens it). FILE-TYPES.md counts the files of each type in Modules, Products, Consoles, ADVERTISEMENTS,
PARTS and Engineering of the archive tree (following the Modules/<CAT>/<M> links into the clones; .git, build output
and git-hook samples left out); FILE-TYPES.html is that sheet rendered by make_html.render. For every folder of those
sections (and DOCUMENTS, PHOTOS) a small script lists its files, so the viewer can step first / previous / next / last
and show a ribbon of thumbnails (_catalog/thumbs/<sha1 of path>.jpg, named only when the site has it).

Root mode (2026-12-06): it reads the archive tree (2026/) and writes in place at the site root, the WBSps.ca repo,
through the publishing gate (make_site.publish: no private or banned file in a list, texts scrubbed) and with the
chrome page_chrome.py gives a page (page_chrome.stamp). The hand edits made to the live viewer.html (KiCanvas and its
checks, files looked up where they live now) were carried into viewer_template.html. Folder lists of folders the
archive tree no longer has are kept, since older pages still link those paths.

Reads:   tools/pipeline/viewer_template.html; ROOT_2026 (WBSps.ca/2026, the archive working tree; Modules/<CAT>/<M>
         are links to the module clones in WBSps.ca/Github.WardBeckSystems); SITE/_catalog/thumbs; the gate's ban list
Writes:  SITE/viewer.html, SITE/FILE-TYPES.md, SITE/FILE-TYPES.html, SITE/_catalog/folders/<fnv1a of folder>.js, each
         only when it changed (SITE: the WBSps.ca repo root); nothing with --dry-run or --check
Status:  active (run_all.sh, after make_previews.py); root mode since 2026-12-06
Rerun:   safe; everything it writes is rebuilt from the tree each time
Needs:   python3 with the markdown package (make_html.render; run it with python3, not python3 -I)

Usage:
    python3 tools/pipeline/make_viewer.py --help
    python3 tools/pipeline/make_viewer.py --dry-run       # what would change at the site root, nothing written
    python3 tools/pipeline/make_viewer.py --check         # exit 1 when a page or list differs from what it would write
    python3 tools/pipeline/make_viewer.py [ROOT_2026] [--site DIR]   # write the viewer, FILE-TYPES and the folder lists

Tutorial:
    1. Change the viewer itself in viewer_template.html (the FNV-1a hash there must match fnv() here), or add a file
       type to APPS below. Never edit viewer.html at the root: --check finds such an edit (exit 1); carry it into the
       template.
    2. Run --dry-run: it prints the pages that would change and how many folder lists are new, changed or the same.
    3. Run it; open viewer.html?f=<an archive path> and step through a folder.
    4. Commit viewer.html, FILE-TYPES.md, FILE-TYPES.html and _catalog/folders/ with explicit paths.

Related: tools/pipeline/viewer_template.html, tools/pipeline/make_previews.py, tools/pipeline/make_html.py,
         tools/pipeline/make_site.py, tools/pipeline/page_chrome.py
"""
import argparse, hashlib, json, os, re, sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
ROOT = SITE = None   # the archive working tree (read) and the site root (written), set by main()
make_site = page_chrome = None   # tools/pipeline/make_site.py (the publishing gate), page_chrome.py: imported by main()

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
    'pcb':  ('Tango-PCB PLUS board layout (1980s DOS)', 'browser viewer here; KiCad after conversion (each board in its sub-assembly repo, KICAD/)', 'interactive PCB viewer'),
    'brd':  ('Eagle board layout', 'KiCad (File → Import → Eagle); browser viewer here', 'interactive PCB viewer'),
    'dsn':  ('OrCAD Capture schematic (binary)', 'OrCAD Capture (not installed)', 'recovered text'),
    'sch':  ('OrCAD SDT schematic (DOS)', 'OrCAD SDT (not installed)', 'none yet'),
    'kicad_pcb': ('KiCad board', 'KiCad', 'SVG renders in Engineering/PCB/'),
    'kicad_sch': ('KiCad schematic', 'KiCad', 'none'),
    'kicad_sym': ('KiCad symbol library', 'KiCad; KiCad Library Generator here', 'browser preview & generator (`kicad.html`), master & category export'),
    'svg':  ('vector drawing (renders, previews)', 'any browser; Inkscape', 'native'),
    'md':   ('Markdown note / wiki page', 'Obsidian; VS Code; any text editor', 'shown as text'),
}


SKIP = ('node_modules', '__pycache__', 'target')   # build output, never archive files
JUNK = {'sample', 'timestamp', 'd', 'rlib', 'rmeta', 'so', 'o', 'pyc'}   # git hook samples and compiler output: not archive files
SECTIONS = ('Modules', 'Products', 'Consoles', 'ADVERTISEMENTS', 'PARTS', 'Engineering', 'DOCUMENTS', 'PHOTOS')


def fnv(t):   # FNV-1a 32 over UTF-8: the same function is in viewer_template.html
    h = 0x811c9dc5
    for b in t.encode('utf-8'):
        h = ((h ^ b) * 0x01000193) & 0xffffffff
    return f'{h:08x}'


def natural(n):
    return [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', n)]


def folders():
    """Every folder list: {site path of the list: its text}. Keyed by the folder's archive path (the viewer's f= paths
    are archive paths; _catalog/moved/ and the Drive find files that have since moved)."""
    thumbs = os.path.join(SITE, '_catalog', 'thumbs')   # make_catalog.py's thumbnails, named only when the site has them (no 404s)
    out = {}
    for sec in SECTIONS:
        for d, dirs, fs in os.walk(os.path.join(ROOT, sec), followlinks=True):   # Modules/<CAT>/<M> are links to the clones
            dirs[:] = [x for x in dirs if not x.startswith(('.', '_')) and x not in SKIP]
            fs = sorted((f for f in fs if not f.startswith('.') and not f.endswith(('.md', '.json', '.html'))), key=natural)
            if not fs:
                continue
            rel = os.path.relpath(d, ROOT).replace(os.sep, '/')
            items = []
            for f in fs:
                t = hashlib.sha1(f'{rel}/{f}'.encode()).hexdigest()[:20]
                items.append([f, t if os.path.exists(os.path.join(thumbs, t + '.jpg')) else ''])
            out[f'_catalog/folders/{fnv(rel)}.js'] = 'window.WBS_FOLDER=' + json.dumps({'d': rel, 'f': items}, ensure_ascii=False, separators=(',', ':')) + ';'
    return out


def file_types():
    """FILE-TYPES.md: the files of each type in the archive's sections, most first."""
    counts = Counter()
    for d in ('Modules', 'Products', 'Consoles', 'ADVERTISEMENTS', 'PARTS', 'Engineering'):
        for _, dirs, fs in os.walk(os.path.join(ROOT, d), followlinks=True):
            dirs[:] = [x for x in dirs if not x.startswith('.') and x not in SKIP]   # not a clone's .git or build output
            for f in fs:
                e = os.path.splitext(f)[1].lower().lstrip('.')
                if e and not f.endswith(('.json',)) and e not in JUNK:
                    counts[e] += 1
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
    return '\n'.join(lines), len(counts)


def file_types_html(md):
    """FILE-TYPES.html: FILE-TYPES.md as a wiki sheet, by the site's wiki renderer (make_html.render), with the chrome."""
    sys.argv, argv = ['make_html', SITE], sys.argv   # make_html remembers its root from the command line at import
    try:
        import make_html   # needs the markdown package: run this with python3, not python3 -I
    finally:
        sys.argv = argv
    make_html.configure(SITE)
    page = make_html.render(os.path.join(SITE, 'FILE-TYPES.md'), os.path.join(SITE, 'FILE-TYPES.html'), text=md, write=False)
    return page_chrome.stamp(page, 'FILE-TYPES.html')


def main():
    global ROOT, SITE, make_site, page_chrome
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree, read (default: WBSps.ca/2026)')
    ap.add_argument('--site', default=os.path.join(TOP, 'WBSps.ca'), help='the site root the pages are written in (default: the WBSps.ca repo)')
    ap.add_argument('--dry-run', action='store_true', help='say what would change; write nothing')
    ap.add_argument('--check', action='store_true', help='write nothing; exit 1 when a page or list differs from what this would write')
    args = ap.parse_args()
    ROOT, SITE = os.path.abspath(args.root), os.path.abspath(args.site)
    sys.path.insert(0, HERE)
    import make_site as _ms, page_chrome as _pc   # the publishing gate and the shared page chrome
    make_site, page_chrome = _ms, _pc
    make_site.configure(ROOT, SITE)
    quiet = args.dry_run or args.check
    with open(os.path.join(HERE, 'viewer_template.html'), encoding='utf-8') as f:
        page = f.read()
    page = page_chrome.stamp(page.replace('/*APPS*/null', json.dumps({k: {'what': v[0], 'apps': v[1]} for k, v in APPS.items()})),
                             'viewer.html')
    md, n_types = file_types()
    want = {'viewer.html': page, 'FILE-TYPES.md': md, 'FILE-TYPES.html': file_types_html(md)}
    lists = folders()
    want.update(lists)
    states = Counter()
    for rel, text in want.items():
        st = make_site.publish(rel, text, dry_run=quiet)
        states[st or 'not published'] += 1
        if st in ('new', 'changed') and not rel.startswith('_catalog/folders/'):
            print(f'{"would write" if quiet else "wrote"} {rel} ({st})')
    old = {f'_catalog/folders/{f}' for f in os.listdir(os.path.join(SITE, '_catalog', 'folders'))} \
        if os.path.isdir(os.path.join(SITE, '_catalog', 'folders')) else set()
    kept = len(old - set(lists))   # lists of folders the archive tree no longer has (older pages still link those paths): kept
    print(f'viewer.html + FILE-TYPES ({n_types} file types); {len(lists)} folder lists; '
          f'{", ".join(f"{v} {k}" for k, v in sorted(states.items()))}; {kept} older lists kept'
          + ('; nothing written' if quiet else ''))
    if args.check:
        sys.exit(0 if set(states) <= {'same', 'not published'} else 1)


if __name__ == '__main__':
    main()
