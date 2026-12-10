#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""The site's publishing gate: what a page may show, and every published text scrubbed of private details.

A library. The site is the WBSps.ca repo root; the generators that write root pages in place (make_sim.py,
make_viewer.py, make_timeline.py, make_everything.py) write through publish() here, which applies the rules the old
site/ copy applied file by file: no file on the ban list (data/banned.json, by SHA-256: every filed copy) or filed from
a private original (_private/, e-mails .eml/.msg, the upload notes, the MicroCOM project) is shown, catalogues lose
their records of such files, a page showing one shows a "kept in the archive" card, notes keep a pointer instead of
their traced line drawing, the timeline CSVs lose their rows about them, and every text loses logins, passwords and
e-mail addresses (none at all on the site, 2026-10-22). tools/make_project_repos.py (site_gate) uses the same rules
for the console and intercom repos.

Retired 2026-12-06 (tools/REORGANIZE.md step 6): the main that rebuilt site/, a whole copy of 2026/ beside the repo
(its own git history, never pushed), with the search-text, traces and YOU_TUBE passes that only served that copy. The
site is built in place now; restore the old main with `git show 78ddebd9f:tools/pipeline/make_site.py`
(tools/RETIRED.tsv).

Reads:   ROOT_2026 (WBSps.ca/2026, the archive working tree: notes that name private originals, _catalog/drive/*.json);
         tools/pipeline/wbs_timeline.db (files, originals; read-only); data/banned.json
Writes:  nothing itself; publish() writes the one file it is given, under the site root it is given (default WBSps.ca)
Status:  library (tools/pipeline/make_sim.py, make_viewer.py, make_timeline.py, make_everything.py; tools/make_project_repos.py
         imports configure, is_banned, PRIVATE_SRC, scrub)
Rerun:   yes; the command line only reports
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_site.py --help
    python3 tools/pipeline/make_site.py --dry-run               # build the ban list and say how big it is; nothing written
    python3 tools/pipeline/make_site.py PATH ...                # is each 2026-relative path published? (yes / no)
    from make_site import configure, publish; configure(root_2026); publish('viewer.html', text)   # as a library

Tutorial:
    1. Ban a file from the website: add it to data/banned.json (path and sha256); the next generator run leaves it out.
    2. Ask about a path: `make_site.py "Consoles/1990-1999/<job>/<file>"` says whether a page may show it.
    3. In a generator: call configure(ROOT_2026) once, then publish(rel, text_or_bytes) for each file it writes at the
       root (rel is the path below the site root, the same layout 2026/ has). It returns False and writes nothing for a
       file the site never carries.
    4. Importers that only need the ban list: configure(root) first, or let is_banned() set itself up from the command
       line given before the import (sys.argv[1]) or the default 2026/.

Related: tools/make_project_repos.py, tools/pages_build.py, tools/pipeline/page_chrome.py, tools/RETIRED.tsv
"""
import argparse, html, json, os, re, sqlite3, sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
sys.path.insert(0, os.path.join(TOP, 'tools'))
from module_layout import KINDS, module_dir_of  # noqa: E402  module files: note in <M>/OCR/, files in kind folders

# ROOT, SITE and the ban list are set by configure() (main() calls it; is_banned() and the other helpers call it on
# first use, with the archive tree named on the command line before the import, or 2026/). Only the arguments are
# remembered here, nothing is read at import.
_ARGV = sys.argv[1:2]
ROOT = SITE = None
BANNED, PRIVATE_ORIGINALS, BANNED_IDS, BANNED_FORMS = set(), set(), set(), set()
TEXT = {'.html', '.md', '.js', '.json', '.txt', '.csv', '.yaml', '.yml', '.svg', '.kicad_pcb', '.kicad_sch', '.kicad_sym',
        '.kicad_pro', '.kicad_prl', '.kicad_mod', '.css'}
KEEP_EMAIL = set()   # no e-mail addresses on the site at all, not even the company's (Anthony, 2026-10-22)
# private: what archive_store.py sorted into 2026/_private/ (table originals), e-mails, the upload notes, the MicroCOM
# project; the old "wbsPS-NOT UPLOADED" folder no longer marks a file private (its public photos are filed like the rest)
PRIVATE_SRC = re.compile(r'(?i)\.(eml|msg)$|Archive adding|(?:^|/)_private/|wbsPS-NOT UPLOADED/Microcom software|DO NOT UPLOAD')
LOGIN = re.compile(r'(?i)(user\s*name|login|password|passwd|pwd)\s*[:=]\s*\S+')
# also as OCR reads them: "drthomas@telus net"
EMAIL = re.compile(r'[A-Za-z0-9._%+-]+\s?@\s?[A-Za-z0-9-]+(?:[ .][A-Za-z0-9-]+)*?[ .](?:com|net|ca|org|edu|gov|info|biz|co|uk|us)\b', re.I)
SKIP_DIRS = {'YOU_TUBE', '_packages', '.git', '__pycache__', 'venv', 'Scans', '_tools', 'thumbs', 'extractors', 'node_modules',
             '_private', '_inbox', '_sidecars'}   # _inbox: not sorted or checked yet; _sidecars: the archive's own metadata


def _banned():
    """data/banned.json: files never published (by SHA-256: every filed copy), as 2026 paths."""
    here = HERE
    try:
        with open(os.path.join(here, 'data', 'banned.json'), encoding='utf-8') as f:
            b = json.load(f).get('files', [])
    except (OSError, ValueError):
        return set()
    shas, paths = {f.get('sha256') for f in b if f.get('sha256')}, {f.get('path') for f in b if f.get('path')}
    try:
        con = sqlite3.connect(f'file:{os.path.join(here, "wbs_timeline.db")}?mode=ro', uri=True)
        for d, src, h in con.execute('SELECT dest, source, sha256 FROM files'):
            if h in shas:   # its 2026 path and its archive path (the Drive lookup knows both)
                paths |= {d, '../WBSps.env/' + src, src}
    except sqlite3.Error:
        pass
    return paths


def _private_dests():
    """Files filed from a private original (one archive_store.py homed in _private/, an e-mail, the upload notes), wherever
    in 2026 they landed, with the archive paths the Drive lookup knows them by."""
    try:
        con = sqlite3.connect(f'file:{os.path.join(HERE, "wbs_timeline.db")}?mode=ro', uri=True)
        private = {s for s, home in con.execute('SELECT src, home FROM originals') if home.startswith('_private/')} \
            if con.execute("SELECT name FROM sqlite_master WHERE name='originals'").fetchone() else set()
        PRIVATE_ORIGINALS.update(private)
        out = {'../WBSps.env/' + s for s in private} | private
        for d, src in con.execute('SELECT dest, source FROM files'):
            if src in private or PRIVATE_SRC.search(src or ''):
                out |= {d, '../WBSps.env/' + src}
        return out
    except sqlite3.Error:
        return set()


def note_targets(note):
    """2026-relative note -> the file(s) it can describe: beside it, or for <M>/OCR/<name>.md, <name> in any kind folder."""
    head, _, name = note.rpartition('/')
    if os.path.basename(head) == 'OCR' and module_dir_of(note) == os.path.dirname(head):
        mod = os.path.dirname(head)
        return [f'{mod}/{k}/{name[:-3]}' for k in KINDS if k != 'OCR'] + [f'{mod}/{name[:-3]}']
    return [note[:-3]]


def _private_notes():
    """Files whose own note names a private original: the database may not have them yet (filed since it was built)."""
    out, orig = set(), re.compile(r'^- \*\*Original file:\*\* `([^`]*)`', re.M)
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(('.', '_old_', '_catalog', '_previews', '_traces'))]
        for fn in files:
            if fn.endswith('.md') and fn != 'README.md':
                try:
                    head = open(os.path.join(root, fn), encoding='utf-8', errors='replace').read(4000)
                except OSError:
                    continue
                if any(PRIVATE_SRC.search(o) or o.removeprefix('WBSps.env/') in PRIVATE_ORIGINALS for o in orig.findall(head)):
                    out.update(note_targets(os.path.relpath(os.path.join(root, fn), ROOT).replace(os.sep, '/')))
    return out


def _banned_ids():
    """The Drive copies of banned files: every archive path that points at one of them is dropped too."""
    ids, d = set(), os.path.join(ROOT, '_catalog', 'drive')
    for f in (os.listdir(d) if os.path.isdir(d) else []):
        try:
            with open(os.path.join(d, f), encoding='utf-8') as fh:
                ids |= {v[0] for k, v in json.load(fh).items() if k in BANNED and v}
        except (OSError, ValueError):
            pass
    return ids


def configure(root, site=None):
    """Point the builder at an archive tree and a site folder, and work out what is never published: the ban list,
    files filed from private originals (PRIVATE_ORIGINALS: their archive paths), files whose note names one, and the
    Drive IDs of all of them."""
    global ROOT, SITE, BANNED, BANNED_IDS, BANNED_FORMS
    ROOT, SITE = os.path.abspath(root), os.path.abspath(site or TOP)   # SITE: where publish() writes by default
    PRIVATE_ORIGINALS.clear()
    BANNED = _banned()
    BANNED |= _private_dests()   # never published: treated as the ban list treats its files
    BANNED |= _private_notes()
    BANNED_IDS = _banned_ids()
    BANNED_FORMS = {f for b in BANNED for f in (b, quote(b), html.escape(b))}   # as a page may write each banned path


def _ensure():
    if ROOT is None:
        configure(_ARGV[0] if _ARGV and os.path.isdir(_ARGV[0]) else os.path.join(TOP, '2026'))


def is_banned(key):
    """A 2026 path (or its note, or its preview) that the website never shows."""
    _ensure()
    return key in BANNED or (key.endswith('.md') and any(t in BANNED for t in note_targets(key))) or \
        (key.startswith('_previews/') and key[len('_previews/'):].rsplit('.', 1)[0] in BANNED)


KEPT = ('data:image/svg+xml,' + quote('<svg xmlns="http://www.w3.org/2000/svg" width="320" height="220"><rect width="100%" height="100%" '
        'fill="#fbfaf4" stroke="#cfcabc" stroke-dasharray="6 4"/><text x="50%" y="52%" text-anchor="middle" font-family="Courier New" '
        'font-size="16" fill="#6d6a63">kept in the archive</text></svg>'))


def _hidden(v):
    _ensure()
    return isinstance(v, str) and (PRIVATE_SRC.search(v) or is_banned(v) or v.removeprefix('WBSps.env/') in BANNED)


def strip_hidden(o):
    """A catalogue (dict / list): no entries keyed by, or records naming, a private or banned file."""
    if isinstance(o, dict):
        if 'd' in o and 'f' in o and isinstance(o['f'], list):   # a folder's filmstrip: drop its private files
            o = {**o, 'f': [x for x in o['f'] if not (isinstance(x, list) and x and is_banned(f"{o['d']}/{x[0]}"))]}
        return {k: strip_hidden(v) for k, v in o.items() if not _hidden(k)}
    if isinstance(o, list):
        return [strip_hidden(x) for x in o if not (isinstance(x, dict) and any(_hidden(v) for v in x.values()))]
    return o


PREVIEW_END = re.compile(r'\.(?:jpg|png)')


def unban(text):
    """A page that shows a banned file shows a 'kept in the archive' card instead (its preview is not published).
    Looks only at the page's own _previews/… links (33 000 banned paths, tried one by one, took half a second a page)."""
    _ensure()
    if '_previews/' not in text:
        return text
    out, pos = [], 0
    i = text.find('_previews/')
    while i >= 0:
        start = i + len('_previews/')
        for m in PREVIEW_END.finditer(text, start, min(len(text), start + 600)):
            if text[start:m.start()] in BANNED_FORMS:
                out += [text[pos:i], KEPT]
                pos = m.end()
                break
        i = text.find('_previews/', max(pos, i + 1))
    return ''.join(out) + text[pos:]


def wanted(rel):
    parts, ext = rel.split('/'), os.path.splitext(rel)[1].lower()
    if set(parts[:-1]) & SKIP_DIRS or PRIVATE_SRC.search(rel) or is_banned(rel):
        return False
    if parts[0] == 'timelines':   # the timeline page and its data, not the scripts or the database
        if re.search(r'drive_listing|banned|originals', rel):   # the whole Drive (private files' names and IDs), the ban list and the originals' sources stay home
            return False
        return rel in ('timelines/timeline.html',) or (parts[1:2] == ['data'] and ext in ('.csv', '.json'))
    if parts[:2] in (['Engineering', 'CAM'], ['Engineering', 'Plots'], ['Engineering', 'ORCAD']):   # Gerbers, drill tapes, pen plots: drawn live by cam.js
        return True
    if parts[0] == 'Engineering':   # drawings made here: KiCad, renders, pinout sheets
        return ext in TEXT | {'.png', '.pdf'} and not rel.startswith('Engineering/Scans')
    if parts[0] == '_previews':   # PCB viewers, SVG renders and text previews, not converted scans
        if parts[1:2] == ['ADVERTISEMENTS'] and ext in ('.jpg', '.png'):   # except the ads timeline's small pictures
            return True
        return ext in ('.html', '.svg', '.txt', '.js')
    if parts[0] == '_catalog':
        return rel in ('_catalog/catalog.js', '_catalog/everything.js', '_catalog/hotspots.js', '_catalog/drive_lookup.js', '_catalog/rotation.js',
                       '_catalog/trace_overlay.js', '_catalog/trace_cad.js', '_catalog/pdfjs/pdf.min.mjs', '_catalog/pdfjs/pdf.worker.min.mjs', '_catalog/wbs_reels.js', '_catalog/wbs_drawings.js', '_catalog/wbs_pinout.js', '_catalog/wbs_scan.js', '_catalog/wbs_skin.css', '_catalog/wbs_panel.js', '_catalog/cam.js') \
            or (rel.startswith('_catalog/drive/') and rel.endswith('.json')) \
            or (rel.startswith('_catalog/traces/') and rel.endswith('.json')) \
            or (rel.startswith('_catalog/text/') and ext == '.js') \
            or (rel.startswith('_catalog/folders/') and ext == '.js') \
            or rel == '_catalog/wbs_live_panel.js' \
            or (rel.startswith('_catalog/libcontrol/') and ext in ('.js', '.css', '.json', '.wasm') and not rel.endswith('test.html')) \
            or (rel.startswith('_catalog/panels/') and ext == '.svg')   # traced front panels in the index margin
    if parts[0] == 'siumulation-plugins':   # the device simulations: plugins, catalogue, panel art and previews, not the build tools
        return parts[1:2] != ['tools'] and ext in ('.js', '.json', '.png', '.jpg', '.svg')
    if parts[0] == 'XTM.WBSps.ca':
        return False   # the XTM app is hosted at https://xtm.wbsps.ca/, not copied into the site
    if rel == 'PAGES/wbs_spice.js':
        return True
    if rel in ('WBS_Logo.svg',):
        return True
    return ext in ('.html', '.md') and not rel.startswith('WBSps-Archive-Letter')


def scrub(text):
    text = LOGIN.sub(lambda m: m.group(1) + ': [removed]', text)
    return EMAIL.sub(lambda m: m.group(0) if re.sub(r'\s', '', m.group(0)).lower() in KEEP_EMAIL else '[e-mail removed]', text)


def slim_contents(text):
    """A note's Contents (JSON) block without the drawing's outlines and centre lines (hundreds of kB each): the website
    keeps that drawing once, in _traces/<sha16>.svg.gz, and the block points there; the archive's own note and the
    "(traced).dxf" beside the drawing hold it in full."""
    m = re.search(r'(## Contents \(JSON\)\n\n```json\n)(.*?)(\n```)', text, re.S)
    if not m:
        return text
    try:
        data = json.loads(m.group(2))
    except ValueError:
        return text
    d = data.get('drawing') or {}
    for k in ('outlines', 'centre_lines'):
        if k in d:
            d[k] = f'see {d.get("svg", "_traces")}.gz (in full in the archive copy of this note and its "(traced).dxf")'
    return text[:m.start(2)] + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + text[m.end(2):]


def public_text(rel, text):
    """A text file as the site may show it (rel: its path below the site root, the layout 2026/ has): the record and
    row filters, the kept-in-the-archive cards, then scrub(). What the old site/ copy did to each text file."""
    _ensure()
    if rel == '_catalog/everything.js':   # leave out the private files' records altogether
        head, _, body = text.partition('=')
        recs = json.loads(body.strip().rstrip(';'))
        recs = [r for r in recs if not PRIVATE_SRC.search(r.get('o', '') + ' ' + r.get('n', '') + ' ' + r.get('k', ''))
                and r.get('o', '') not in PRIVATE_ORIGINALS and not r.get('k', '').startswith(('_private/', '_inbox/'))
                and not any(isinstance(v, str) and is_banned(v) for v in r.values())]
        text = head + '= ' + json.dumps(recs, separators=(',', ':')) + ';\n'
    if rel.startswith('_catalog/drive/'):   # no Drive IDs for the private files either
        text = json.dumps({k: v for k, v in json.loads(text).items()
                           if not PRIVATE_SRC.search(k) and not is_banned(k) and not (v and v[0] in BANNED_IDS)},
                          separators=(',', ':'))
    if rel.endswith('.md') and '"drawing":{' in text:   # the line drawing stays in the archive's notes; here a pointer
        text = slim_contents(text)
    if rel.startswith('timelines/data/') and rel.endswith('.csv'):   # no rows about private or banned files
        text = '\n'.join(l for l in text.split('\n') if not PRIVATE_SRC.search(l) and not any(b in l for b in BANNED)) + '\n'
    if rel.startswith('_catalog/') and re.match(r'(?s)\s*(window\.[\w.]+\s*=\s*)?[\[{]', text):   # catalogues and lookups
        m = re.match(r'(?s)\s*(window\.[\w.]+\s*=\s*)?(.*?);?\s*$', text)
        try:
            text = (m.group(1) or '') + json.dumps(strip_hidden(json.loads(m.group(2))), ensure_ascii=False, separators=(',', ':')) + \
                (';\n' if m.group(1) else '')
        except ValueError:
            pass
    if BANNED and rel.endswith(('.html', '.js', '.json', '.md')):
        text = unban(text)
    return scrub(text)


def publish(rel, data, out=None, dry_run=False):
    """Write one file at the site root (out, default the WBSps.ca repo) as the site may show it. data: the text (str)
    or the bytes. Returns 'same', 'new' or 'changed' when the file is published, None when the site never carries it
    (banned, private, a scan, over 90 MB). Text files go through public_text(); nothing is written when it is the same
    or with dry_run."""
    _ensure()
    rel = rel.replace(os.sep, '/')
    size = len(data.encode('utf-8') if isinstance(data, str) else data)
    if not wanted(rel) or size > 90_000_000:
        return None
    if isinstance(data, str) and os.path.splitext(rel)[1].lower() in TEXT and not rel.startswith('_catalog/libcontrol/'):
        data = public_text(rel, data).encode('utf-8')
    elif isinstance(data, str):
        data = data.encode('utf-8')
    dst = os.path.join(os.path.abspath(out or SITE), rel)
    try:
        with open(dst, 'rb') as f:
            if f.read() == data:
                return 'same'
        state = 'changed'
    except OSError:
        state = 'new'
    if not dry_run:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        with open(dst, 'wb') as f:
            f.write(data)
    return state


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0],
                                 epilog='A library: the generators publish through it. The old site/ copy is retired.')
    ap.add_argument('paths', nargs='*', help='2026-relative paths to ask about: is each published?')
    ap.add_argument('--root', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='build the ban list and report its size; nothing written')
    args = ap.parse_args()
    configure(args.root)
    for p in args.paths:
        print(('yes  ' if wanted(p) else 'no   ') + p)
    if args.dry_run or not args.paths:
        print(f'gate: {len(BANNED)} banned or private paths, {len(BANNED_IDS)} Drive copies of them; nothing written')


if __name__ == '__main__':
    main()
