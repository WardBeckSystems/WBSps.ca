#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Build site/, the local public copy of the archive's pages: the pages and their meta links, no scans, nothing private.

Walks the archive working tree and copies what a website may show: the index binder, wiki (HTML + Markdown), timeline,
search, Everything finder, viewer, simulator, folder index pages, every file's .md note (its meta links), hover links,
the PCB viewers, the device simulations, and the drawings this pipeline makes itself (Engineering/ KiCad projects,
symbols, SVG/PNG renders, the RTO-144 pinout PDFs; Gerbers, drill tapes and pen plots, drawn live by cam.js). Left
out: archive scans, photos and PDFs, thumbnails, packages, the database, scripts, Engineering/Scans, _private/,
_inbox/, _sidecars/, e-mails (.eml/.msg), the upload notes, files over 90 MB, and every file on the ban list
(data/banned.json, by SHA-256: every filed copy) or filed from a private original. Every text file is scrubbed: no
logins / passwords, no e-mail addresses at all (2026-10-22). Notes keep a pointer instead of their traced line
drawing; traced drawings go once each to _traces/<tag>.svg.gz. YOU_TUBE pages are copied with their pictures shown
from the Drive. A wiki page that is a redirect at the site root (PAGES/<module>) stays a redirect.

site/ is a git checkout of the same GitHub remote as WBSps.ca with ANOTHER history: a local build mirror only.
NEVER push site/. The published site is WBSps.ca main (GitHub Pages serves the repo root).

Reads:   ROOT_2026 (WBSps.ca/2026, the archive working tree); tools/pipeline/wbs_timeline.db (files, originals);
         data/banned.json; ROOT_2026/_catalog/drive/*.json; the YOU_TUBE repo (wbs_home.repo_dir) and the root PAGES/
         (redirect stubs)
Writes:  SITE_DIR (default WBSps.ca/site): everything in it except .git, CNAME and README.md is deleted first, then
         written again; README.md (pointing to the hosted site) and .nojekyll are rewritten
Status:  active (run_all.sh, after page_chrome.py and relink_media.py); library (tools/scrub_tracked.py and
         tools/make_advertisements_repo.py import is_banned, PRIVATE_SRC, TEXT, scrub)
Rerun:   safe; site/ is rebuilt from scratch each time (its .git is kept). Takes minutes
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_site.py --help
    python3 tools/pipeline/make_site.py --dry-run                 # count what would be copied, site/ untouched
    python3 tools/pipeline/make_site.py [ROOT_2026] [SITE_DIR]    # rebuild site/ (defaults: WBSps.ca/2026, WBSps.ca/site)

Tutorial:
    1. Ban a file from the website: add it to data/banned.json (path and sha256), then run this.
    2. --dry-run first: it computes the ban list and counts the files and MB it would copy.
    3. Run it; read the last line: files, MB, and how many files had private details removed.
    4. Look through site/ locally. Do NOT push site/ (same remote, other history). To publish, commit the pages at the
       WBSps.ca root and push WBSps.ca main.
    5. Importers: call configure(root, site) first, or let is_banned() set itself up from the command line given
       before the import (sys.argv[1:3]) or the defaults.

Related: tools/scrub_tracked.py, tools/make_advertisements_repo.py, tools/pages_build.py, tools/pipeline/page_chrome.py
"""
import argparse, gzip, html, json, os, re, shutil, sqlite3, sys
from urllib.parse import quote, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
sys.path.insert(0, os.path.join(TOP, 'tools'))
from module_layout import KINDS, module_dir_of  # noqa: E402  module files: note in <M>/OCR/, files in kind folders

# ROOT, SITE and the ban list are set by configure() (main() calls it; is_banned() and the other helpers call it on
# first use). Importers that set sys.argv before the import (scrub_tracked.py, make_advertisements_repo.py) get those
# paths: only the arguments are remembered here, nothing is read at import.
_ARGV = sys.argv[1:3]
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


def configure(root, site):
    """Point the builder at an archive tree and a site folder, and work out what is never published: the ban list,
    files filed from private originals (PRIVATE_ORIGINALS: their archive paths), files whose note names one, and the
    Drive IDs of all of them."""
    global ROOT, SITE, BANNED, BANNED_IDS, BANNED_FORMS
    ROOT, SITE = os.path.abspath(root), os.path.abspath(site)
    PRIVATE_ORIGINALS.clear()
    BANNED = _banned()
    BANNED |= _private_dests()   # never published: treated as the ban list treats its files
    BANNED |= _private_notes()
    BANNED_IDS = _banned_ids()
    BANNED_FORMS = {f for b in BANNED for f in (b, quote(b), html.escape(b))}   # as a page may write each banned path


def _ensure():
    if ROOT is None:
        root, site = (_ARGV if len(_ARGV) == 2 and os.path.isdir(_ARGV[0]) else
                      (os.path.join(TOP, '2026'), os.path.join(TOP, 'site')))
        configure(root, site)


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


def search_text():
    """The search text slices (_catalog/text/NN.js) and the catalogue they belong to, held to the rule the catalogue had
    when the text was in its records: a file whose record or text names a private or banned file is left out, record
    and text both."""
    cat = os.path.join(SITE, '_catalog', 'catalog.js')
    d = os.path.join(SITE, '_catalog', 'text')
    if not os.path.exists(cat) or not os.path.isdir(d):
        return
    head, _, body = open(cat, encoding='utf-8').read().partition('=')
    catalog = json.loads(body.strip().rstrip(';'))
    listed, shards = {r['p'] for r in catalog['files']}, {}
    for f in os.listdir(d):
        h, _, b = open(os.path.join(d, f), encoding='utf-8').read().partition('=')
        shards[f] = (h, json.loads(b.strip().rstrip(';')))
    hidden = {k for _, sh in shards.values() for k, v in sh.items() if _hidden(v)}
    for f, (h, sh) in shards.items():
        keep = {k: v for k, v in sh.items() if k in listed and k not in hidden}
        open(os.path.join(d, f), 'w', encoding='utf-8').write(h + '= ' + json.dumps(keep, ensure_ascii=False, separators=(',', ':')) + ';\n')
    catalog['files'] = [r for r in catalog['files'] if r['p'] not in hidden]
    catalog['count'] = len(catalog['files'])
    open(cat, 'w', encoding='utf-8').write(head + '= ' + json.dumps(catalog, ensure_ascii=False, separators=(',', ':')) + ';\n')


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


def traces(n, size):
    """The drawing tracer's SVGs (trace_drawings.py) for the drawings the website can show (those with a Drive copy),
    gzipped: trace_overlay.js unpacks them, and makes the DXF and KiCad files from them in the browser (trace_cad.js)."""
    shown = {}
    for f in os.listdir(os.path.join(SITE, '_catalog', 'drive')):
        shown.update(json.load(open(os.path.join(SITE, '_catalog', 'drive', f), encoding='utf-8')))
    src = os.path.join(ROOT, '_catalog', 'traces')
    if not os.path.isdir(src):
        return n, size
    os.makedirs(os.path.join(SITE, '_catalog', 'traces'), exist_ok=True)
    os.makedirs(os.path.join(SITE, '_traces'), exist_ok=True)
    tags = {}
    for f in sorted(os.listdir(src)):
        m = {k: v for k, v in json.load(open(os.path.join(src, f), encoding='utf-8')).items()
             if (b := re.sub(r'#p(?:\d+|ages)$', '', k)) in shown and not PRIVATE_SRC.search(b) and not is_banned(b)}   # a PDF page: "<path>#p3", its "<path>#pages"
        for k, v in m.items():
            tags[v[0]] = v[1]
        if m:
            dst = os.path.join(SITE, '_catalog', 'traces', f)
            json.dump(m, open(dst, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
            n, size = n + 1, size + os.path.getsize(dst)
    for tag, made in tags.items():
        for ext in ('svg',):
            f = os.path.join(ROOT, '_traces', f'{tag}.{ext}')
            if not os.path.exists(f):
                continue
            dst = os.path.join(SITE, '_traces', f'{tag}.{ext}.gz')
            data = scrub(open(f, encoding='utf-8', errors='replace').read()).encode('utf-8')
            with gzip.GzipFile(dst, 'wb', compresslevel=9, mtime=0) as z:   # mtime 0: unchanged traces stay byte-identical in git
                z.write(data)
            n, size = n + 1, size + os.path.getsize(dst)
    print(f'site: {len(tags)} traced drawings')
    return n, size


def you_tube(n, size):
    """The YouTube series (YOU_TUBE/): its index, scripts and shot lists. Their pictures are shown from the archive's Drive
    copies, as the viewer shows them; no videos (they go to YouTube), voice, or copied media."""
    import wbs_home   # its own repo: the clone in WBSps.ca/Github.WardBeckSystems (also linked beside 2026/)
    src = next((d for d in (os.path.join(ROOT, 'YOU_TUBE'), os.path.join(os.path.dirname(ROOT), 'YOU_TUBE'),
                            wbs_home.repo_dir('YOU_TUBE')) if os.path.isdir(d)), '')
    if not src:
        return n, size
    drive = {}
    for f in os.listdir(os.path.join(ROOT, '_catalog', 'drive')):
        drive.update(json.load(open(os.path.join(ROOT, '_catalog', 'drive', f), encoding='utf-8')))

    def shown(rel, link):
        """An archive file's picture (or, for a link, its Drive page); a 'kept in the archive' card when it is private or not on the Drive."""
        d = drive.get(rel)
        if not d or PRIVATE_SRC.search(rel) or is_banned(rel) or d[0] in BANNED_IDS:
            return '#' if link else KEPT
        key = '&resourcekey=' + quote(d[1]) if len(d) > 1 and d[1] else ''
        return f'https://drive.google.com/file/d/{d[0]}/view' + key.replace('&', '?', 1) if link else \
            f'https://drive.google.com/thumbnail?sz=w1000&id={d[0]}{key}'

    for root, dirs, files in os.walk(src):
        rel_dir = os.path.relpath(root, src).replace(os.sep, '/')
        dirs[:] = [] if rel_dir != '.' else [d for d in dirs if d.startswith('Episode ')]   # not vo/, video/, media/, sources/
        media = {}   # an episode's media/ copies, back to the archive files they came from
        if 'shot_list.csv' in files:
            import csv
            media = {r['media_file']: r['archive_file'] for r in csv.DictReader(open(os.path.join(root, 'shot_list.csv'), encoding='utf-8'))
                     if r.get('media_file')}
        for fn in files:
            if os.path.splitext(fn)[1].lower() not in ('.html', '.md', '.csv') or fn == 'spript editor.html':   # the editor works only at home
                continue
            text = open(os.path.join(root, fn), encoding='utf-8', errors='replace').read()
            if 'content="folder_index.py"' in text[:400]:   # the folder listings name the voice and video files
                continue

            def swap(m):
                attr, where, path = m.group(1), m.group(2), unquote(m.group(3))
                rel = os.path.normpath(os.path.join('YOU_TUBE', rel_dir, where + path)).replace(os.sep, '/')
                if where != 'media/' and rel.startswith('YOU_TUBE/') and not rel.startswith('YOU_TUBE/sources/'):
                    return m.group(0)       # the series' own pages
                rel = media.get(path, '') if where == 'media/' else rel
                url = shown(rel, attr in ('href', ']'))
                return f'{attr}({url})' if attr.endswith(']') else f"{attr}='{url}'"
            text = re.sub(r"(src|href)='(media/|(?:\.\./)+)([^']+)'", swap, text)
            text = re.sub(r"(!?\])\((media/|(?:\.\./)+)([^)]+)\)", swap, text)
            text = re.sub(r"<video[^>]*>.*?</video>", '', text, flags=re.S)
            text = re.sub(r"\s*·\s*\[video\]\([^)]*\)", '', text)
            dst = os.path.join(SITE, 'YOU_TUBE', rel_dir, fn)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            open(dst, 'w', encoding='utf-8').write(scrub(text))
            n, size = n + 1, size + os.path.getsize(dst)
    return n, size


def redirect_stub(rel):
    """A wiki page that is now a redirect at the root (PAGES/<module>: the module's own page is its repo's page):
    the stub, so a run does not bring the full copy back."""
    if not rel.startswith('PAGES/'):
        return None
    p = os.path.join(os.path.dirname(ROOT), rel)
    try:
        t = open(p, encoding='utf-8').read(800)
    except OSError:
        return None
    return t if ('http-equiv="refresh"' in t or "This is the module's own page now" in t) and len(t) < 800 else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0],
                                 epilog='site/ is a local mirror with its own history: never push it.')
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('site', nargs='?', default=os.path.join(TOP, 'site'), help='the site folder to rebuild (default: WBSps.ca/site)')
    ap.add_argument('--dry-run', action='store_true', help='count what would be copied; site/ is not touched')
    args = ap.parse_args()
    configure(args.root, args.site)
    if args.dry_run:
        n = size = 0
        for root, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('_old_')]
            for fn in files:
                src = os.path.join(root, fn)
                if wanted(os.path.relpath(src, ROOT).replace(os.sep, '/')) and os.path.getsize(src) <= 90_000_000:
                    n, size = n + 1, size + os.path.getsize(src)
        print(f'dry run: {n} files, {size / 1e6:.0f} MB (before scrubbing; traces and YOU_TUBE not counted) would go to {SITE}; '
              f'{len(BANNED)} banned or private paths left out; nothing written')
        return
    if os.path.isdir(SITE):   # rebuild the pages, keep the repository
        for name in os.listdir(SITE):
            if name not in ('.git', 'CNAME', 'README.md'):
                p = os.path.join(SITE, name)
                shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
    os.makedirs(SITE, exist_ok=True)
    n, size, scrubbed = 0, 0, 0
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith('_old_')]   # _old_*: run_all's previous trees, removed after
        for fn in files:
            src = os.path.join(root, fn)
            rel = os.path.relpath(src, ROOT).replace(os.sep, '/')
            if not wanted(rel) or os.path.getsize(src) > 90_000_000:
                continue
            dst = os.path.join(SITE, rel)
            stub = redirect_stub(rel)
            if stub:
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                open(dst, 'w', encoding='utf-8').write(stub)
                n += 1
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.splitext(fn)[1].lower() in TEXT and not rel.startswith('_catalog/libcontrol/'):   # vendored code is copied as it is
                text = open(src, encoding='utf-8', errors='replace').read()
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
                clean = scrub(text)
                scrubbed += clean != text
                open(dst, 'w', encoding='utf-8').write(clean)
            else:
                shutil.copy2(src, dst)
            n += 1
            size += os.path.getsize(dst)
    search_text()
    n, size = traces(n, size)
    n, size = you_tube(n, size)
    open(os.path.join(SITE, '.nojekyll'), 'w').close()
    with open(os.path.join(SITE, 'README.md'), 'w', encoding='utf-8') as f:   # always rewritten: it sends visitors to the hosted site
        f.write(
            '# WBSps.ca: the Ward-Beck Systems archive\n\n'
            '## ▶ Open the archive: **https://wardbecksystems.github.io/WBSps.ca/**\n\n'
            'This repository is the website itself. Browse it there, not here: the binder index, the wiki, the timeline, '
            'search and the viewer only work as a site.\n\n'
            '| Start here | |\n|---|---|\n'
            '| [The binder index](https://wardbecksystems.github.io/WBSps.ca/) | every module, product, console and transformer |\n'
            '| [Wiki](https://wardbecksystems.github.io/WBSps.ca/Home.html) | one page per model, job, year and person |\n'
            '| [Timeline](https://wardbecksystems.github.io/WBSps.ca/timelines/timeline.html) | 1967\\|0 to today |\n'
            '| [Search](https://wardbecksystems.github.io/WBSps.ca/search.html) · [Everything](https://wardbecksystems.github.io/WBSps.ca/everything.html) | every file and its text |\n\n'
            'An archive by Anthony Peter Kuzub · https://wbsps.ca\n\n'
            'The index, wiki, timeline and finder of the Ward-Beck Systems collection. The scans and originals are kept in the '
            'archive itself; this site holds the catalogue, the meta links between everything, and the drawings made from them.\n')
    print(f'site: {n} files, {size / 1e6:.0f} MB in {SITE}; {scrubbed} files had private details removed')


if __name__ == '__main__':
    main()
