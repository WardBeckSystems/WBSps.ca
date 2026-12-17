#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Turn the timeline database and the archive tree into a Markdown wiki: one page per device, job, year, person and register.

Makes: Home.md (start page); PAGES/Timeline.md (every dated item, decade by decade); PAGES/Year-YYYY.md;
PAGES/<code>.md for every module, product and console model (dates and their evidence, prices, documents, drawings
with their traces, connections and pinout, manual sections, parts lists, sub-items, simulations, footnotes, package
link); PAGES/Job-<number>.md; Category-, Series-, Person-, Project-, Register-, Console- pages; the Modules / Products /
Consoles / Advertisements / About-the-data indexes. Pages carry YAML front matter (type, year, category, tags) for
Obsidian / Dataview. The database keeps 2026 paths; every file and folder link is sent through tools/where_now.py to
where it lives now (the repos under Github.WardBeckSystems/): on the site when the site serves it, else on GitHub
(private repos and files it cannot find: the name only, no link). Module categories come from the repo names.

Root mode (the default): writes the pages in place at the site root (WBSps.ca/WBSps.ca) through make_site.publish,
each .md and its .html (make_html.site_page: skin and page chrome). Left alone, never written over: redirect pages
(a page moved into its own repo), pages another tool makes (OWNED_ELSEWHERE, made_by other than make_wiki) and pages
with uncommitted changes (another session at work; --overwrite-dirty to write them anyway). Sections other tools add
to its pages are carried over (CARRY: the Console series of make_console_series_pages.py, the Potentiometers lines of
internal_parts.py).

Reads:   DB (modules, jobs, job_modules, files, prices, title_blocks, dates, bom, sections, registers, mentions, io …);
         the input files where they live now (RTO-144, io.json, pins.json, _catalog/engineering/boards.json, previews,
         _catalog traces and rotation at the site); siumulation-plugins/_manifest.json and plugins.js; tools/pipeline/data
         (sim_links.json, device_links.json, names.json, inferred_years.json, software.json), projects.json;
         the redirect pages at the site (their canonical links: device links go straight to the moved pages)
Writes:  SITE/Home.md|html, SITE/PAGES/*.md|html and PAGES/wbs_spice.js (only those that differ); DB column
         modules.name and tools/pipeline/data/software.json (not with --check / --dry-run); the Engineering/IO
         pinout SVGs only where 2026/Engineering/IO still exists (they live in the module repos' PINOUTS/ now)
Status:  active, root mode (tools/REORGANIZE.md step 6, 2026-12-06|59). run_all.sh runs it twice (before and after
         make_packages.py). 845 links (388 files) stay plain names: pictures dropped by the dedupe pass and RTO-144
         files in the private Engineering repo
Rerun:   safe; only pages that differ are written. Never edit the .md pages by hand: fix the data, run it again
Needs:   standard library and the python markdown package (the .html sheets); openpyxl / xlrd for the software
         listings (without them the last data/software.json is used)

Usage:
    python3 tools/pipeline/make_wiki.py --help
    python3 tools/pipeline/make_wiki.py                     # root mode: write the changed pages at the site root
    python3 tools/pipeline/make_wiki.py --check             # write nothing; exit 1 when a page differs (drift)
    python3 tools/pipeline/make_wiki.py --dry-run --verbose # list what would be written
    python3 tools/pipeline/make_wiki.py --out /tmp/wiki     # the same pages into /tmp/wiki (Home.md, PAGES/), to compare
    python3 tools/pipeline/make_wiki.py --root-2026 [DB_PATH] [ROOT_2026] [PROJECT_DIR]   # the old 2026/ layout

Tutorial:
    1. Run after every data step of run_all.sh (dates, sections, mentions, registers, IO, simulations).
    2. Read the last lines: links left as plain names, then pages changed / same / left (redirect, uncommitted).
    3. A page "left (uncommitted changes)": another session is editing it; run again once it is committed.
    4. Then python3 tools/qc_links.py --root WBSps.ca on the changed pages, and commit them by explicit path.
    5. Open a page in the browser: typed paper, never a dark panel skin.

Related: tools/pipeline/make_html.py, tools/pipeline/make_contents.py, tools/pipeline/wbs_pinout.py,
         tools/pipeline/software_listings.py, tools/pipeline/sim_links.py, tools/pipeline/make_packages.py
"""
import argparse, html as html_mod, json, os, re, sqlite3, sys
from collections import Counter, defaultdict
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
sys.path.insert(0, os.path.join(TOP, 'tools'))
from module_layout import KINDS, module_dir_of, note_for  # noqa: E402  module files: note in <M>/OCR/; elsewhere beside the file
import where_now  # noqa: E402  a 2026 path -> where it lives now (the repos)
import wbs_home  # noqa: E402

# Set by main() from the command line, before build() runs (nothing is read at import).
DB = ROOT = PROJECT = PAGES = OUT = None
SITE = wbs_home.SITE   # the site root: the pages link files where they live now, relative to it
SIM_PAGES, SIM_NAMES, MODELS, DEVICE_LINKS, SIM_FOOTNOTES = {}, {}, set(), {}, {}
EXTRA = {}      # other files the pages need (PAGES/wbs_spice.js), written beside them
MADE = {}       # page name ('Home' or 'PAGES/<name>') -> its Markdown: written at the end (write_out)
QUIET = False   # --check / --dry-run: the database, data/software.json and the pinout drawings are not written either
# Pages this tool never writes at the site root, whatever the data says: each has another owner. Redirect pages
# (a device's page moved into its own repo; PAGES/<page>.html forwards there) are found at run time (owned_elsewhere).
OWNED_ELSEWHERE = {
    # tools/pipeline/sim_pages.py: a page for each simulation's device that has no row in modules (made_by: "sim_pages")
    # tools/internal_parts.py, make_console_series_pages.py, make_module_svg_gallery.py: their own sheets
    'PAGES/Parts-internal', 'PAGES/Module-SVGs',
}


def _sim_links():
    """timelines/data/sim_links.json (sim_links.py): device page -> its simulations in siumulation-plugins/, and their names."""
    try:
        pages = _json(os.path.join(HERE, 'data', 'sim_links.json'))['pages']
    except (OSError, ValueError, KeyError):
        return {}, {}
    names = {}
    try:
        for e in _json(os.path.join(ROOT, 'siumulation-plugins', '_manifest.json')):
            names[e['id']] = re.sub(r'\s*#.*', '', e.get('product') or e['id']).strip()
    except (OSError, ValueError):
        pass
    return pages, names


def _json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _models():
    """The modules with a 3-D model (2026/stl.html, from tools/module_models.py)."""
    try:
        return {x['module'] for x in _json(os.path.join(ROOT, '_catalog', 'models', 'index.json'))['models']}
    except (OSError, ValueError, KeyError):
        return set()


def _device_links():
    """timelines/data/device_links.json: device page -> extra links under its title (a manual, a web remote)."""
    try:
        return _json(os.path.join(HERE, 'data', 'device_links.json'))['pages']
    except (OSError, ValueError, KeyError):
        return {}


def _sim_footnotes():
    """siumulation-plugins/plugins.js: each plugin's `footnotes` [{text, src}], the small details its artwork reveals."""
    try:
        with open(os.path.join(ROOT, 'siumulation-plugins', 'plugins.js'), encoding='utf-8') as f:
            body = f.read()
        cat, _ = json.JSONDecoder().raw_decode(body[body.index('=', body.index('window.SIM_CATALOG')) + 1:].lstrip())
        return {e['id']: e['footnotes'] for e in cat if e.get('footnotes')}
    except (OSError, ValueError):
        return {}


_md = lambda h: re.sub(r'\s+', ' ', re.sub(r'<(b|strong)>(.*?)</\1>', r'**\2**', re.sub(r'<(i|em)>(.*?)</\1>', r'*\2*',
                 re.sub(r'<span class="mono">(.*?)</span>', r'`\1`', str(h)))).replace('<br>', ' ')).strip()   # as sim_pages.py
md_strip = lambda h: re.sub(r'<[^>]+>', '', _md(h))


def footnotes_block(code):
    """## Footnotes: the details each of the device's simulations found in its artwork and files, numbered."""
    sims = [s for s in SIM_PAGES.get(code, []) if SIM_FOOTNOTES.get(s)]
    items = [(SIM_NAMES.get(s, s) if len(sims) > 1 else '', n) for s in sims for n in SIM_FOOTNOTES[s]]
    if not items:
        return []
    return ['## Footnotes', ''] + [f'{i}. ' + (f'**{who}:** ' if who else '') + md_strip(n.get('text', ''))
                                   + (f' — `{n["src"]}`' if n.get('src') else '') for i, (who, n) in enumerate(items, 1)] + ['']

PRODUCT_SERIES = {'OPENGEAR', '8200 SERIES', 'MICRO SERIES', 'PODS', 'METERING', 'BUDDIES', 'RTO', 'OTHER SOLUTIONS'}
DOC_EXT = {'.pdf', '.doc', '.docx', '.wpd', '.wp', '.txt', '.rtf', '.xls', '.xlsx'}
IMG_EXT = {'.jpg', '.jpeg', '.png', '.gif', '.tif', '.tiff', '.bmp'}


def slug(s):
    return re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-')


def page_name(kind, key):
    prefix = {'job': 'Job-', 'year': 'Year-', 'cat': 'Category-', 'series': 'Series-', 'person': 'Person-',
              'project': 'Project-', 'reg': 'Register-', 'console': 'Console-'}.get(kind, '')
    return prefix + slug(str(key))


def link(text, target):
    if re.match(r'https?://', target):   # already a URL
        return f'[{text}]({target})'
    return f'[{text}]({quote(target, safe="/?=&#,")})'   # keep ?m=… queries working


def wy(y):
    """Years as Ward-Beck years: 1975|8 is the eighth year after the company opened in 1967|0."""
    try:
        return f'{int(y)}|{int(y) - 1967}'
    except (TypeError, ValueError):
        return str(y or '')


def plink(kind, key, text=None):
    name = page_name(kind, key)
    if name in MOVED_PAGES:   # its page moved into its own repo (PAGES/<name>.html forwards there): link it there
        return link(text or str(key), MOVED_PAGES[name])
    if kind == 'year' and str(key).isdigit() and int(key) > 2026:   # a misread date (no year page): the text only
        return esc_md(text or wy(key))
    return link(text or (wy(key) if kind == 'year' else str(key)), name + '.md')


MOVED_PAGES = {}   # wiki page name -> its own page now (a repo's folder), read from the redirect pages (moved_pages)


def moved_pages(site):
    """{page name: link from PAGES/} of every PAGES/<name>.html that forwards to a page of its own (its canonical link)."""
    out, d = {}, os.path.join(site, 'PAGES')
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith('.html'):
            with open(os.path.join(d, f), encoding='utf-8', errors='replace') as fh:
                head = fh.read(3000)
            m = REDIRECT.search(head) and re.search(r'<link rel="canonical" href="([^"]+)"', head)
            if m and not re.match(r'[a-z]+:', m.group(1)):
                out[f[:-5]] = html_mod.unescape(m.group(1))
    return out


TIMELINE = 'timelines/timeline.html'   # the visual timeline (main(): in the timelines repo, at the site root)


def now(dest):
    """Where a 2026 path (a file, or a folder ending in '/') lives now, below the site root; None when no repo has it.
    With --root-2026 (the old layout) the path itself."""
    if ROOT_2026_LINKS:
        return dest
    return where_now.where_folder(dest) if dest.endswith('/') else where_now.where_or_copy(dest)


def href(q, embed=False):
    """The link from PAGES/ to a site path: on the site when the site serves it (a file, or a folder with its own
    index.html), else on GitHub (raw for a picture shown on the page: embed). Quoted, '#' and all."""
    if ROOT_2026_LINKS:
        return '../' + quote(q, safe='/,')
    full = os.path.join(SITE, q)
    if q.endswith('/') or os.path.isdir(full):
        q = q.rstrip('/') + '/'
        if os.path.exists(os.path.join(full, 'index.html')) and where_now.published(q):
            return '../' + quote(q, safe='/,')
        return where_now.github_url(q) or '../' + quote(q, safe='/,')
    if where_now.published(q, any_size=not embed):
        return '../' + quote(q, safe='/,')
    return where_now.github_url(q, embed=embed) or '../' + quote(q, safe='/,')


def flink(dest, text=None):   # from PAGES/ to a file where it lives now (tools/where_now.py)
    q = now(dest)
    if q is None:   # in no repo: its name, without a link that would go nowhere
        UNFOUND[dest.split('/')[0]] += 1
        UNFOUND_PATHS.add(dest)
        return esc_md(text or os.path.basename(dest))
    return f'[{text or os.path.basename(q)}]({href(q)})'


def dlink(d, text=None):   # from PAGES/ to a folder where it lives now
    q = now(d.rstrip('/') + '/')
    if q is None:
        return esc_md(text or d)
    return f'[{text or folder_text(q)}]({href(q)})'


def folder_rows(dirs, n):
    """('Folder', link) rows for the first n folders that a repo holds now, each home once (a folder no repo holds, or
    one emptied into many repos, gets no row)."""
    rows, seen = [], set()
    for d in dirs:
        q = now(d.rstrip('/') + '/')
        if q is None or q in seen:
            continue
        seen.add(q)
        rows.append(('Folder', dlink(d)))
    return rows[:n]


def folder_text(q):
    """A folder as a page names it: its repo, and the path inside it (Github.WardBeckSystems/… left out)."""
    r = where_now.repo_of(q.rstrip('/') + '/x')
    if not r:
        return q.rstrip('/')
    inner = os.path.dirname(r[2])
    return r[0] + (f'/{inner}' if inner else '')


def nlink(dest, text='note'):   # the note of a file: beside it, or <M>/OCR/<name>.md in a module repo
    q = now(dest)
    if q is not None and not ROOT_2026_LINKS:
        head, name = os.path.split(q)
        cands = [q + '.md']
        if os.path.basename(head) in KINDS[:-1]:
            cands.insert(0, f'{os.path.dirname(head)}/OCR/{name}.md')
        for c in cands:
            if os.path.exists(os.path.join(SITE, c)):
                return f'[{text}]({href(c)})'
    n = now(note_for(dest))
    return f'[{text}]({href(n)})' if n else '—'


def esc_md(t):
    return re.sub(r'([\\`*_\[\]])', r'\\\1', str(t))


UNFOUND_PATHS = set()
UNFOUND = Counter()   # links left out: files no repo has (by their old top folder)
ROOT_2026_LINKS = False   # --root-2026: link the 2026 paths as they are (the old layout, before the repos)


SECTION_KINDS = [('general', 'General description'), ('specs', 'Specifications'), ('circuit', 'Circuit description'),
                 ('installation', 'Installation'), ('operation', 'Operation'), ('maintenance', 'Maintenance & alignment'),
                 ('parts', 'Parts list (text)'), ('warranty', 'Warranty')]


def natkey(s):
    """Model numbers in number order: POD2 < POD10 < POD10A < POD12, M402 < M1026."""
    return [int(t) if t.isdigit() else t.upper() for t in re.split(r'(\d+)', str(s or ''))]


ACRONYMS = {'AES', 'EBU', 'DA', 'SDI', 'HD', 'SD', 'DARS', 'DC', 'AC', 'VU', 'ASI', 'NTSC', 'PAL', 'PPM', 'LED', 'XLR', 'SRC',
            'MD', 'HDTV', 'HDMI', 'MADI', 'USB', 'IP', 'RTO', 'TV', 'AM', 'FM', 'RF', 'II', 'III', 'IV'}


def title_case(t):
    """'HD-SDI DISTRIBUTION AMPLIFIER' -> 'HD-SDI Distribution Amplifier', '4X1' -> '4x1'."""
    def word(w):
        u = w.upper()
        if w != u or u in ACRONYMS or re.search(r'\d', u) and not re.fullmatch(r'\d+X\d+', u):
            return w   # DolbyE, 3G, AES stay
        return {'W': 'w'}.get(u, u.lower() if re.fullmatch(r'\d+X\d+', u) else w.capitalize())
    return re.sub(r'(?<=\d) X (?=\d)', ' x ', re.sub(r'[A-Za-z0-9]+', lambda m: word(m.group()), t))


def esc(s):
    return str(s or '').replace('|', '\\|').replace('\n', ' ')


def table(header, rows):
    if not rows:
        return ''
    out = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    out += ['| ' + ' | '.join(esc(c) for c in r) + ' |' for r in rows]   # links too: a year reads 1993|26
    return '\n'.join(out) + '\n'


def front(**kv):
    lines = ['---']
    for k, v in kv.items():
        if v in (None, '', []):
            continue
        lines.append(f'{k}: ' + (json.dumps(v) if isinstance(v, (list, str)) else str(v)))
    return '\n'.join(lines + ['---', ''])


KIND_TEXT = {'labelled': 'title-block date', 'manual_issue': 'manual issue date', 'copyright': 'copyright',
             'month': 'month & year', 'numeric': 'written date', 'year': 'year mention', 'family': 'estimate from a dated variant',
             'used in job': 'used in a dated job', 'drawing job number': 'job number on its drawing'}
GENERIC = re.compile(r'^(?:manual|user guide|user manual|information sheet.*|vint.*|vintage|p\d+|pg?\s*\d+|\d+|copy|scan.*|'
                     r'schematic|front|back|rear|top|side|label|old|new|temp|test)$', re.I)


JUNK_TITLE = re.compile(r'ward.?beck|\bwbs\b|\bdocs?\b|vint|vintage|\.\w{2,4}$|\b(?:inside|outside|front|back|rear|top|side|'
                        r'view|photo|img|dsc|scan|copy|old|new|temp|work|file|page|cover|label)\b|^\w\b|\b\w$|\b[A-Z]?\d{3,}\b|_', re.I)


SHEET_TITLE = re.compile(r'^(?:connector|component|wiring|pc ?board|board|front panel|rear panel|parts?)\b.*\b(?:layout|diagram|'
                         r'list|view|assembly|drawing)s?$|^(?:schematic|layout|functional|assembly)\b', re.I)
SPLIT_WORDS = ['Amplifier', 'Preamplifier', 'Oscillator', 'Equalizer', 'Distribution', 'Monitor', 'Module', 'Compressor',
               'Limiter', 'Submaster', 'Auxiliary', 'Switcher', 'Intercom', 'Crosspoint', 'Talkback', 'Summing', 'Supply']


def clean_name(t):
    """Rejoin words OCR split ('Ampl ifier' -> 'Amplifier') and tidy spacing; None if it doesn't look like a name."""
    if not t:
        return None
    for w in SPLIT_WORDS:
        t = re.sub(r'\b' + r'\s?'.join(map(re.escape, w)) + r'\b', w, t, flags=re.I) if ' ' in t else t
    t = re.sub(r'\s+', ' ', t).strip(' -.,')
    if (not t or t[0].islower() or JUNK_TITLE.search(t) or SHEET_TITLE.search(t)
            or re.fullmatch(r'[A-Z][a-z]+[A-Z][a-z]+\w*', t)   # CamelCase file-name fragments ("ThreeQuarter")
            or len(re.findall(r'[A-Za-z]{3,}', t)) < 2 and len(t) < 12
            or re.search(r'[A-Za-z]+\d+[-_]\d+|\d+[A-Za-z]+\d|\b[A-Z]{0,3}\d{3,}', re.sub(r'\b\d+x\d+\b', '', t))):   # 4x1 is a size
        return None
    return t


def kind_text(k):
    return KIND_TEXT.get(k, k)


def decade(y):
    return f'{y // 10 * 10}s'


def write(name, text):
    MADE['PAGES/' + name] = text


def made_text(name):
    """A page this run made already (the software listings check what is there), else the one on disk."""
    if 'PAGES/' + name in MADE:
        return MADE['PAGES/' + name]
    fp = os.path.join(PAGES, name + '.md')
    return open(fp, encoding='utf-8').read() if os.path.exists(fp) else ''


# Sections other tools put on pages this tool makes: carried over from the page at the site root as they are, so a
# rerun keeps them (their owner rewrites them in place). (page, the section, 'before' / 'after', where it goes)
CARRY = [
    ('PAGES/Consoles', r'(?s)^## Console series\n.*?\n(?=^## )', 'before', r'^## Console models\n'),   # make_console_series_pages.py
    ('PAGES/Project-R2K', r'^Console series: .*\n\n', 'after', r'^\[← Consoles & projects\]\(Consoles\.md\)\n\n'),   # the same
    ('PAGES/Project-Renaisance', r'^Console series: .*\n\n', 'after', r'^\[← Consoles & projects\]\(Consoles\.md\)\n\n'),
    ('Home', r'^- \[WBS 10 Series Potentiometers\].*\n', 'after', r'^- \[Transformers\]\(PAGES/Transformers\.md\).*\n'),   # internal_parts.py
    ('PAGES/Registers', r'^- \[Potentiometers \(WBS 10-0XX\)\].*\n', 'after', r'^- \[Output transformers \(70-n\)\].*\n'),
]


def carry(site, name, text):
    """The page with the sections other tools added to its copy at the site root (CARRY)."""
    for page, block, where, anchor in CARRY:
        if page != name:
            continue
        try:
            with open(os.path.join(site, name + '.md'), encoding='utf-8') as f:
                live = f.read()
        except OSError:
            continue
        b = re.search(block, live, re.M)
        a = re.search(anchor, text, re.M)
        if not b or not a or b.group(0) in text:
            continue
        at = a.start() if where == 'before' else a.end()
        text = text[:at] + b.group(0) + text[at:]
    return text


REDIRECT = re.compile(r'http-equiv="refresh"|location\.replace\(')


def owned_elsewhere(site, name):
    """Why a page at the site root is not this tool's to write (None when it is): in OWNED_ELSEWHERE, a redirect
    (its .html forwards to the device's own repo), or a page another tool made (made_by in its front matter)."""
    if name in OWNED_ELSEWHERE:
        return 'listed'
    base = os.path.join(site, name)
    try:
        with open(base + '.html', encoding='utf-8', errors='replace') as f:
            if REDIRECT.search(f.read(3000)):
                return 'redirect'
    except OSError:
        pass
    try:
        with open(base + '.md', encoding='utf-8', errors='replace') as f:
            head = f.read(600)
    except OSError:
        return None
    m = re.search(r'^made_by: "([^"]+)"', head, re.M)
    if m and m.group(1) != 'make_wiki':
        return m.group(1)
    if 'own page now' in head:
        return 'redirect'
    return None


def uncommitted(site):
    """Pages under site with changes git has not committed (another session's work in progress): {'PAGES/x.md', ...}."""
    import subprocess
    r = subprocess.run(['git', '-C', site, 'status', '--porcelain', '--', 'PAGES', 'Home.md', 'Home.html'],
                       capture_output=True, text=True)
    top = subprocess.run(['git', '-C', site, 'rev-parse', '--show-toplevel'], capture_output=True, text=True).stdout.strip()
    pre = os.path.relpath(site, top).replace(os.sep, '/') + '/' if top else ''
    return {l[3:].strip('"').removeprefix(pre) for l in r.stdout.splitlines() if len(l) > 3}


def write_out(args):
    """Write the pages made (MADE): at the site root through the publishing gate, leaving every page another tool owns;
    or plainly into --out. Returns {state: count}."""
    states = Counter()
    for name in list(MADE):
        MADE[name] = carry(SITE, name, MADE[name])
    html_of = lambda name, text: None
    if not ROOT_2026_LINKS and not args.no_html:   # the typed-paper sheet of each page (make_html.py, site mode)
        import make_html
        make_html.configure(SITE, site_mode=True)
        html_of = make_html.site_page
    if args.out:
        for name, text in list(MADE.items()) + [(k[:-3] if k.endswith('.md') else k + '\0', v) for k, v in EXTRA.items()]:
            if name.endswith('\0'):   # not a page: written under its own name
                p = os.path.join(OUT, name[:-1])
                if not QUIET:
                    with open(p, 'w', encoding='utf-8') as f:
                        f.write(text)
                continue
            p = os.path.join(OUT, name + '.md')
            os.makedirs(os.path.dirname(p), exist_ok=True)
            page = html_of(name, text) if not owned_elsewhere(SITE, name) else None
            if not QUIET:
                with open(p, 'w', encoding='utf-8') as f:
                    f.write(text)
                if page:
                    with open(p[:-3] + '.html', 'w', encoding='utf-8') as f:
                        f.write(page)
            states['written'] += 1
        return states
    import make_site   # the publishing gate: banned and private files out, every text scrubbed
    make_site.configure(ROOT, SITE)
    dirty = set() if args.overwrite_dirty else uncommitted(SITE)
    for rel, text in EXTRA.items():
        make_site.publish(rel, text, out=SITE, dry_run=QUIET)
    for name, text in sorted(MADE.items()):
        why = owned_elsewhere(SITE, name) or ('uncommitted changes' if {name + '.md', name + '.html'} & dirty else None)
        if why:
            states[f'left ({why})'] += 1
            if why == 'uncommitted changes' and args.verbose:
                print(f'left {name}: changed by someone and not committed')
            continue
        for ext, data in (('.md', text), ('.html', html_of(name, text))):
            if data is None:
                continue
            st = make_site.publish(name + ext, data, out=SITE, dry_run=QUIET)
            states[(st or 'not published') + ' ' + ext] += 1
            if st in ('new', 'changed') and args.verbose:
                print(f'{"would write" if QUIET else "wrote"} {name}{ext} ({st})')
    return states


def main():
    global DB, ROOT, PROJECT, PAGES, OUT, SIM_PAGES, SIM_NAMES, MODELS, DEVICE_LINKS, SIM_FOOTNOTES, QUIET, SITE, ROOT_2026_LINKS, TIMELINE
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('project', nargs='?', default=TOP, help='the folder with manual_inventory.json (default: the WBSps.ca repo)')
    ap.add_argument('--out', help='write Home.md and PAGES/ into this folder instead of the site root (to compare)')
    ap.add_argument('--site', default=SITE, help='the site root the pages are written in (default: WBSps.ca/WBSps.ca)')
    ap.add_argument('--check', action='store_true', help='write nothing; exit 1 when a page differs from what this would write')
    ap.add_argument('--dry-run', action='store_true', help='write nothing (not the database either); count what would change')
    ap.add_argument('--verbose', '-v', action='store_true', help='name every page that changes')
    ap.add_argument('--root-2026', action='store_true', help='link the 2026 paths as they are (the old layout)')
    ap.add_argument('--no-html', action='store_true', help='only the Markdown (make_html.py renders the .html)')
    ap.add_argument('--overwrite-dirty', action='store_true',
                    help='also write pages that have uncommitted changes (by default they are left: another session\'s work)')
    args = ap.parse_args()
    QUIET, ROOT_2026_LINKS = args.check or args.dry_run, args.root_2026
    DB, ROOT, PROJECT = args.db, os.path.abspath(args.root), args.project
    SITE = os.path.abspath(args.site)
    OUT = os.path.abspath(args.out or SITE)
    PAGES = os.path.join(SITE, 'PAGES')   # what is there now (the software listings look before they write)
    sys.path.insert(0, HERE)
    if not ROOT_2026_LINKS:
        TIMELINE = wbs_home.url('timelines') + '/timeline.html'
        MOVED_PAGES.update(moved_pages(SITE))
    SIM_PAGES, SIM_NAMES = _sim_links()
    MODELS, DEVICE_LINKS, SIM_FOOTNOTES = _models(), _device_links(), _sim_footnotes()
    build()
    states = write_out(args)
    total = len(MADE)
    if UNFOUND:
        print(f'{sum(UNFOUND.values())} file links left as plain names (in no repo): ' + ', '.join(f'{v} {k}' for k, v in UNFOUND.most_common()))
    print(f'wiki: {total} pages made (PAGES/ + Home.md): ' + ', '.join(f'{v} {k}' for k, v in sorted(states.items()))
          + (f' -> {OUT}' if args.out else '') + ('; nothing written' if QUIET else ''))
    if args.check:
        sys.exit(0 if all(k.split()[0] in ('same', 'not') or k.startswith('left') for k in states) else 1)


def build():
    con = sqlite3.connect(DB)
    mods = {r[0]: dict(zip(('code', 'category', 'year', 'source', 'detail', 'confidence', 'years'), r))
            for r in con.execute('SELECT * FROM modules')}
    if not ROOT_2026_LINKS:   # a module's category is the one its repo name gives it now (MODULES.<CAT>.<M>…)
        for c, m in mods.items():
            if m['category'] not in PRODUCT_SERIES and m['category'] != 'CONSOLE':
                m['category'] = where_now.module_category(c) or m['category']
    jobs = {r[0]: dict(zip(('job', 'year', 'name', 'files'), r)) for r in con.execute('SELECT * FROM jobs')}
    job_mods, mod_jobs = defaultdict(set), defaultdict(set)
    for j, c in con.execute('SELECT job, code FROM job_modules'):
        job_mods[j].add(c)
        mod_jobs[c].add(j)
    conn_ev, named_in = {}, defaultdict(list)   # make_mentions.py: the drawing that shows a job uses a module; other files naming it
    have_t = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    if 'connected' in have_t:
        for j, c, d, pg in con.execute('SELECT job, code, dest, page FROM connected ORDER BY dest'):
            conn_ev.setdefault((j, c), (d, pg))
        for d, pg, c in con.execute('''SELECT f.dest, m.page, m.code FROM mentions m JOIN files f ON f.sha256 = m.sha256
                                       WHERE f.kind NOT IN ('job', 'console') ORDER BY f.year, f.dest'''):
            named_in[c].append((d, pg))

    def seen_in(j, c):
        ev = conn_ev.get((j, c))
        return f' — named in {flink(ev[0])}, p. {ev[1]}' if ev else ''
    files = defaultdict(list)      # item -> [(dest, kind, year)]
    for dest, kind, item, year in con.execute('SELECT dest, kind, item, year FROM files'):
        for k in [x.strip() for x in (item or '').split(',') if x.strip()]:
            files[k].append((dest, kind, year))
    ads = [(dest, year, item) for dest, kind, item, year in con.execute('SELECT dest, kind, item, year FROM files')
           if kind == 'ad' and dest.startswith('ADVERTISEMENTS')]
    ocr = {h: t for h, t in con.execute('''SELECT d.sha256, group_concat(p.text, ' ') FROM pages p
                                          JOIN documents d ON d.id = p.doc_id GROUP BY d.sha256''')}
    sha_of = dict(con.execute('SELECT dest, sha256 FROM files'))
    dates_by_sha = defaultdict(list)
    for h, y, k, raw in con.execute('''SELECT d.sha256, t.year, t.kind, t.raw FROM dates t JOIN documents d
                                       ON d.id = t.doc_id WHERE t.score >= 2 ORDER BY t.year'''):
        dates_by_sha[h].append((y, k, raw))
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    tbs = [dict(zip(('source', 'page', 'number', 'job', 'model', 'dtype_name', 'title', 'date', 'year', 'drawn', 'checked',
                     'approved', 'issue'), r)) for r in con.execute(
        'SELECT source, page, number, job, model, dtype_name, title, date, year, drawn, checked, approved, issue FROM title_blocks')] \
        if 'title_blocks' in have else []
    tb_by_source = defaultdict(list)
    for t in tbs:
        tb_by_source[t['source']].append(t)
    prices = defaultdict(list)
    if 'prices' in have:
        for code, desc, price, cur, kind, year, eff, src, h in con.execute(
                'SELECT code, description, price, currency, kind, year, effective, source, sha256 FROM prices ORDER BY year'):
            prices[code].append({'desc': desc, 'price': price, 'cur': cur, 'kind': kind, 'year': year, 'eff': eff, 'src': src, 'sha': h})
    people = {r[0]: dict(zip(('initials', 'name', 'note', 'drawings', 'roles', 'first', 'last'), r))
              for r in con.execute('SELECT * FROM people')} if 'people' in have else {}
    dest_by_sha = defaultdict(list)
    for d, h in con.execute('SELECT dest, sha256 FROM files'):
        dest_by_sha[h].append(d)

    # the live drawing on each device page (wbs_spice.js): its RTO-144 connections as an ideal SPICE model,
    # and what it is made of / part of
    with open(os.path.join(HERE, 'wbs_spice.js'), encoding='utf-8') as src:
        EXTRA['PAGES/wbs_spice.js'] = src.read()

    def src_file(p):
        """A file the pages read, by its 2026 path: in 2026/ when it is still there, else where it lives now."""
        if os.path.exists(os.path.join(ROOT, p)) or ROOT_2026_LINKS:
            return os.path.join(ROOT, p)
        q = where_now.where(p)
        return os.path.join(SITE, q) if q else os.path.join(ROOT, p)

    items_of_file = [set(x.strip() for x in (it or '').split(',') if x.strip()) for (it,) in con.execute("SELECT item FROM files WHERE item LIKE '%,%'")]

    def spice_block(code):
        p = src_file(f'Engineering/RTO-144/{code}/{code}.rto144.json')
        rto = _json(p) if os.path.exists(p) else None
        if not (rto and rto.get('audio')):   # no RTO-144 sheet: the connections its own documents name (make_io.py)
            q = src_file('Engineering/IO/' + re.sub(r'[^A-Za-z0-9.-]+', '_', code) + '.io.json')
            rto = _json(q) if os.path.exists(q) else rto
        slug_ = lambda t: re.sub(r'[^A-Za-z0-9]+', '-', t).strip('-')
        parts = [{'item': it, 'title': reg_items[it]['title'], 'label': it + (f' {reg_items[it]["title"][:26]}' if reg_items[it]['title'] else ''),
                  'href': ('Transformers.html#' if re.match(r'(60|70|80)-', it) else f'Register-{slug_(reg_items[it]["family"])}.html#') + slug_(it).lower(),
                  'note': reg_items[it]['family']}
                 for w, it, ev in sorted(reg_by_code.get(code, []), key=lambda x: (-x[0], x[1])) if it in reg_items]
        js = sorted({j for (j, c) in conn_ev if c == code} | set(mod_jobs.get(code, ())), key=lambda j: (jobs.get(j, {}).get('year') or 9999, j))
        parents = [{'label': j, 'href': f'Job-{slug(j)}.html' if j in jobs else '#', 'note': (jobs.get(j) or {}).get('name') or 'console / job'}
                   for j in js]
        together = Counter(o for its in items_of_file if code in its for o in its if o != code and o in mods)
        for dest, _, _ in files.get(code, []):   # "M406 B COMPRESSOR M146": the drawing names the module it belongs to
            for o in set(re.findall(r'(?<![A-Za-z0-9])(R?M\d{3,4}[A-Z]?)(?![0-9])', dest.split('/')[-1])) - {code}:
                if o in mods:
                    together[o] += 1
        parents += [{'label': o, 'href': f'{slug(o)}.html', 'note': f'on {n} drawing{"s" * (n > 1)} with it' + (f': {titles[o][:24]}' if titles.get(o) else '')}
                    for o, n in together.most_common(8)]
        if not rto and not parts and not parents:
            esc = lambda v: str(v or '').replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')
            return ['## Front panel', '', f'<svg class="wbs-panel solo" data-m="{esc(code)}" data-n="{esc(titles.get(code, ""))}" '
                    f'data-cat="{esc(mods[code]["category"])}" role="img" aria-label="{esc(code)} front panel"></svg>', '']
        data = json.dumps({'code': code, 'title': titles.get(code, ''), 'rto': rto, 'parts': parts, 'parents': parents},
                          separators=(',', ':')).replace('</', '<\\/')
        audio = bool(rto and rto.get('audio'))
        head = '## Connections and circuit (ideal SPICE model)' if audio else '## Connections'
        about = ('_Drawn live from its RTO-144 connections: run the generator, turn the gain, watch the VU. '
                 'Open the netlist to see how the model is built._' if audio and not rto.get('derived') else
                 '_Inputs, outputs, power and control as its own documents name them (no RTO-144 sheet for it: pin numbers only '
                 'where the page gives them). Run the generator, turn the gain, watch the VU._' if audio else
                 '_What it is made of and what it is part of._')
        esc = lambda v: str(v or '').replace('&', '&amp;').replace('"', '&quot;').replace('<', '&lt;')
        panel = (f'<svg class="wbs-panel" data-m="{esc(code)}" data-n="{esc(titles.get(code, ""))}" data-cat="{esc(mods[code]["category"])}" '
                 f'role="img" aria-label="{esc(code)} front panel (drawn from the simulator\'s layout)"></svg>')   # drawn live: wbs_panel.js
        live = (f'<div class="wbs-live" data-m="{esc(code)}" data-n="{esc(titles.get(code, ""))}" data-cat="{esc(mods[code]["category"])}"></div>')
        panel = f'<div class="wbs-face">{live}{panel}</div>'   # live (OPEN-AIR controls) and as a CAD drawing
        return [head, '', about, '', f'<div class="wbs-conn">{panel}<div class="wbs-main"><div class="wbs-spice"></div>'
                f'<script type="application/json" class="wbs-spice-data">{data}</script></div></div>'
                f'<script src="wbs_spice.js"></script>', '']

    # ---- pinout & connections: the connector, each contact as its documents name it, and the module as a block with what
    # it connects to (wbs_pinout.py, plain SVG). From Engineering/IO/<code>.pins.json (make_io.py); the drawings are also
    # saved there as <code>.pinout.svg / <code>.connections.svg to download.
    sys.path.insert(0, HERE)
    import wbs_pinout
    import software_listings   # the engineering software listings (WBS - DATA SHUFFLER/*SOFTWARE LISTINGS*)
    sw_json = os.path.join(HERE, 'data', 'software.json')
    try:
        software = software_listings.parse()
        if not QUIET:
            with open(sw_json, 'w', encoding='utf-8') as f_:
                json.dump(software, f_, indent=1, ensure_ascii=False)
    except (OSError, ImportError) as e:   # python3 -I has no openpyxl / xlrd, or the workbooks moved: the last parse
        try:
            software = _json(sw_json)
            print('software listings: using data/software.json —', e)
        except (OSError, ValueError):
            print('software listings skipped:', e)
            software = None
    sw_dates = sorted(x['date'] for v in (software or {}).get('devices', {}).values()
                      for x in v['parts'] + [r for t in v['tables'] for r in t['rows']] if x['date'])
    sw_span = f'{wy(sw_dates[0][:4])} – {wy(2018)}' if sw_dates else ''   # the FULL HISTORY workbook's last notes are 2018
    io_dir = os.path.join(ROOT, 'Engineering', 'IO')   # the old layout: the drawings are saved there too
    draw_io = os.path.isdir(io_dir) and not QUIET   # since 2026-12-06 they live in each module repo's PINOUTS/
    for f_ in (os.listdir(io_dir) if draw_io else []):   # drawn fresh each time
        if f_.endswith(('.pinout.svg', '.connections.svg')):
            os.remove(os.path.join(io_dir, f_))

    def pinout_block(code):
        fn = re.sub(r'[^A-Za-z0-9.-]+', '_', code)
        p = src_file(f'Engineering/IO/{fn}.pins.json')
        pins = _json(p) if os.path.exists(p) else None
        js = sorted({j for (j, c) in conn_ev if c == code} | set(mod_jobs.get(code, ())), key=lambda j: (jobs.get(j, {}).get('year') or 9999, j))
        jl = [(j, page_name('job', j) + '.md' if j in jobs else '#',
               ' · '.join(x for x in ((jobs.get(j) or {}).get('name') or 'console / job', wbs_pinout.wy((jobs.get(j) or {}).get('year'))) if x))
              for j in js]
        pl = [(it, f'Register-{slug(reg_items[it]["family"])}.md#{slug(it).lower()}', reg_items[it]['title'] or reg_items[it]['family'])
              for w, it, ev in sorted(reg_by_code.get(code, []), key=lambda x: (-x[0], x[1])) if it in reg_items]
        together = Counter(o for its in items_of_file if code in its for o in its if o != code and o in mods)
        for dest, _, _ in files.get(code, []):   # "M406 B COMPRESSOR M146": the drawing names the module it belongs to
            for o in set(re.findall(r'(?<![A-Za-z0-9])(R?M\d{3,4}[A-Z]?)(?![0-9])', dest.split('/')[-1])) - {code}:
                if o in mods:
                    together[o] += 1
        ml = [(o, page_name('dev', o) + '.md', f'on {n} drawing{"s" * (n > 1)} with it') for o, n in together.most_common(8)]
        if not pins and not jl:
            return []
        in_file = lambda h: '#' if h == '#' else '../../PAGES/' + h.replace('.md', '.html', 1)   # links from Engineering/IO/
        conn_svg = wbs_pinout.connections_svg(code, titles.get(code, ''), pins, jl, pl, ml)
        if draw_io:
            open(os.path.join(io_dir, fn + '.connections.svg'), 'w', encoding='utf-8').write(
                wbs_pinout.connections_svg(code, titles.get(code, ''), pins, jl, pl, ml, href=in_file))
        out_ = ['## Pinout & connections', '']
        if pins:
            groups = wbs_pinout.pinout_parts(pins)
            if draw_io:
                open(os.path.join(io_dir, fn + '.pinout.svg'), 'w', encoding='utf-8').write(wbs_pinout.compose(groups))
            named = [x for x in pins['pins'] if x['signal']]
            conf = Counter(x['conf'] for x in named)
            size = next((c['size'] for c in pins['connectors'] if c.get('size')), None)
            v = pins.get('variant_of')
            about = (f'_No page of its own numbers {code}\'s contacts: these are its variant {plink("dev", v)}\'s, drawn faded — '
                     f'not confirmed for {code}._' if v else
                     f'_Each contact as its own documents name it: {len(named)} named (' +
                     ', '.join(f'{conf[c]} {c}' for c in ('high', 'medium', 'low') if conf[c]) + ' confidence). '
                     'An empty slot is a contact no page names. Hover a contact for its source; the table under the drawing lists them._')
            if size:
                about += f' _A {size["count"]}-pin connector, named in {flink(size["file"])}, p. {size["page"]}._'
            box = ''.join('<div style="display:flex;flex-wrap:wrap;gap:10px 16px;align-items:flex-start">' + ''.join(g) + '</div>'
                          for g in groups)
            ev_rows = wbs_pinout.evidence_rows(pins, lambda f: href(now(f)) if now(f) else '../' + quote(f))
            ev = ('<details><summary>Pin evidence — ' + str(len(ev_rows)) + ' contacts</summary><table><tr><th>Pin</th><th>Signal</th>'
                  '<th>Kind</th><th>Confidence</th><th>Read from</th><th>Source</th></tr>' +
                  ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in ev_rows) + '</table></details>')
            out_ += [about, '', f'<div class="wbs-pinout" style="display:flex;flex-direction:column;gap:14px;margin:8px 0 14px">{box}</div>', '']
        io_links = [(t, now(f'Engineering/IO/{fn}{ext}')) for t, ext in
                    [('pinout (SVG)', '.pinout.svg')] * bool(pins) + [('connections (SVG)', '.connections.svg')] +
                    [('pins (JSON)', '.pins.json')] * bool(pins)]
        io_links = [(t, q) for t, q in io_links if q]   # the drawings saved in the module's repo (PINOUTS/)
        out_ += [f'<div class="wbs-pinconn" style="margin:6px 0 10px">{conn_svg}</div>', '']
        if io_links:   # HTML, not [..](..): no thumbnail
            out_ += ['<p>' + ' · '.join(f'<a href="{html_mod.escape(href(q), quote=True)}">{t}</a>' for t, q in io_links) + '</p>', '']
        if pins:
            out_ += [ev, '']
        return out_

    def bom_src(source):   # a text parts list names its file; a scanned one is "sha256#page"
        if '#' in source and '/' not in source:
            h, page = source.split('#')
            return (flink(dest_by_sha[h][0]) if dest_by_sha.get(h) else h[:10]) + f', page {page} (scanned)'
        return source.split('/')[-1]

    def drawings_for(paths, job=None, model=None):
        seen, out = set(), []
        for t in tbs:
            if (t['source'] in paths or (job and t['job'] == job) or (model and t['model'] == model)) and \
                    (t['source'], t['page']) not in seen:
                seen.add((t['source'], t['page']))
                out.append(t)
        return sorted(out, key=lambda t: (t['year'] or 9999, t['number'] or ''))

    def person(ini):
        if not ini:
            return ''
        return plink('person', ini, ini + (f' ({people[ini]["name"]})' if ini in people and people[ini]['name'] else '')) \
            if ini in people else ini

    def drawing_rows(ds):
        return [(t['number'] or '—', t['title'] or '', plink('year', t['year']) if t['year'] else (t['date'] or ''),
                 person(t['drawn']), person(t['checked']), t['issue'] or '',
                 flink(t['source'], 'file') + (f' p.{t["page"]}' if t['page'] and t['page'] > 1 else '')) for t in ds]
    STAFF = 'People.md#drawing-staff'   # "Drawn by" / "Checked by" lead to the list of the drawing office
    DRAW_HDR = ['Drawing', 'Title', 'Date', link('Drawn by', STAFF), link('Checked by', STAFF), 'Iss.', 'Source']

    # the drawings gallery: each scan with its trace laid over it (trace_drawings.py; drawn by wbs_drawings.js)
    traced = {}   # 2026 path -> [sha16, "svg dxf kicad_sch"]
    cat_root = ROOT if ROOT_2026_LINKS else SITE   # the catalogues the pages load: at the site root
    tdir = os.path.join(cat_root, '_catalog', 'traces')
    for sh in sorted(os.listdir(tdir)) if os.path.isdir(tdir) else []:
        if sh.endswith('.json'):
            traced.update(_json(os.path.join(tdir, sh)))
    try:   # make_rotation.py: pictures shown turned (degrees counter-clockwise)
        turned = json.loads(open(os.path.join(cat_root, '_catalog', 'rotation.js'), encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
    except (OSError, ValueError, IndexError):
        turned = {}
    svg_head = {}
    DW_EXT = ('.jpg', '.jpeg', '.png', '.gif', '.tif', '.tiff', '.bmp')
    DW_KIND = {'01': 'functional', '02': 'schematic', '03': 'mechanical', '04': 'connector layout', '06': 'component layout',
               '09': 'wiring'}
    DW_ORDER = ['01', '02', '06', '04', '09', '03']

    def trace_head(tag):   # the trace's sheet facts: <svg data-*> and its viewBox
        if tag not in svg_head:
            try:
                h = open(os.path.join(cat_root, '_traces', tag + '.svg'), encoding='utf-8').read(1500).split('>', 1)[0]
            except OSError:
                h = ''
            svg_head[tag] = dict(re.findall(r'\b(data-[a-z]+|viewBox)="([^"]*)"', h))
        return svg_head[tag]

    def drawing_gallery(ds, paths):
        """Image drawings of this page (title blocks + traced files): one card each, the trace over the scan."""
        a = lambda v: html_mod.escape(str(v or ''), quote=True)
        tb_of = {}
        for t in ds:
            tb_of.setdefault(t['source'], t)
        cand = [p for p in dict.fromkeys(list(tb_of) + sorted(paths)) if p.lower().endswith(DW_EXT) and (p in traced or p in tb_of and (
                tb_of[p]['number'] or tb_of[p]['title'] or re.search(r'diagram|schematic|layout|wiring', p, re.I)))]   # not manual pages
        seen, cards = set(), []
        for p in cand:
            h = sha_of.get(p) or p
            if h in seen:   # one scan filed twice shows once
                continue
            seen.add(h)
            q = now(p)
            if q is None:   # in no repo: no card
                continue
            t, tr = tb_of.get(p, {}), traced.get(p)
            hd = trace_head(tr[0]) if tr else {}
            num = hd.get('data-number') or t.get('number') or ''
            dt = hd.get('data-dtype') or (re.search(r'-(\d\d)-\d{3}', num).group(1) if re.search(r'-(\d\d)-\d{3}', num) else '')
            kind = DW_KIND.get(dt) or t.get('dtype_name') or ''
            yr = t.get('year') or (int(os.path.basename(p)[:4]) if re.match(r'(19|20)\d\d\b', os.path.basename(p)) else None)
            title = hd.get('data-title') or t.get('title') or re.sub(r'\.\w+$', '', os.path.basename(q))
            vb = (hd.get('viewBox') or '').split()
            ar = f'{float(vb[2]) / float(vb[3]):.4f}' if len(vb) == 4 and float(vb[3] or 0) else ''
            dxf = os.path.splitext(q)[0] + ' (traced).dxf'
            attrs = (f' data-f="{a(p)}"' + (f' data-t="{a(tr[0])}" data-made="{a(tr[1])}"' if tr else '') +
                     (f' data-rot="{turned[p]}"' if turned.get(p) else '') + (' data-cl="1"' if tr and dt in ('01', '02', '03', '09') else '') +
                     (f' data-dxf="{a(dxf)}"' if tr and os.path.exists(os.path.join(ROOT if ROOT_2026_LINKS else SITE, dxf)) else '') +
                     (f' style="--ar:{ar}"' if ar else ''))
            cap = (f'<b>{a(num or "—")}</b>' + (f' · {a(kind)}' if kind else '') + (f' · {wy(yr)}' if yr else '') +
                   f'<br><span class="tt">{a(title)}</span>')
            pg = href(q)
            cards.append((DW_ORDER.index(dt) if dt in DW_ORDER else 9, yr or 9999, num, p,
                          f'<figure class="dw"{attrs}><a class="pg" href="{a(pg)}" title="{a(os.path.basename(q))}"></a>'
                          f'<figcaption>{cap}<span class="cad"><a href="{a(pg)}">viewer</a></span></figcaption></figure>'))
        cards.sort(key=lambda c: c[:4])
        if not cards:
            return [], 0
        n_tr = sum(1 for c in cards if 'data-t=' in c[4])
        return [f'<div class="wbs-dw" data-n="{len(cards)}" data-traced="{n_tr}">' + ''.join(c[4] for c in cards[:80]) + '</div>', ''], len(cards)

    reg_file = os.path.join(HERE, 'projects.json')   # was beside sys.argv[0]: the same file when run as a script
    reg = _json(reg_file) if os.path.exists(reg_file) else {}
    register, events = reg.get('projects', {}), reg.get('events', {})

    boards_by_sha = {}   # KiCad conversions by the Engineering tools (Engineering/PCB/boards.json)
    bj = src_file('Engineering/PCB/boards.json')
    if os.path.exists(bj):
        for b in _json(bj):
            if b.get('sha256'):
                boards_by_sha[b['sha256']] = b
    sha_of = dict(con.execute('SELECT dest, sha256 FROM files'))

    boms = defaultdict(list)   # make_bom.py: parts lists per device
    if 'bom' in have:
        for r in con.execute('SELECT board, device, ref, part, value, manufacturer, mpn, source FROM bom ORDER BY board, rowid'):
            boms[r[1]].append(r)

    secs, shared = defaultdict(list), {}   # make_sections.py: manual sections per device, boilerplate stored once
    if 'sections' in have:
        for r in con.execute('SELECT device, kind, heading, page, sha256, own_text, shared_ids FROM sections ORDER BY device, sha256, page'):
            secs[r[0]].append(r[1:])
        shared = {i: (k, t, n) for i, k, t, n in con.execute('SELECT id, kind, text, devices FROM shared_text')}

    reg_items, reg_by_code, reg_users = {}, defaultdict(list), defaultdict(set)   # make_registers.py
    if 'reg_items' in have:
        for item, fam, title, year, drawn, fjson in con.execute('SELECT * FROM reg_items'):
            reg_items[item] = {'family': fam, 'title': title, 'year': year, 'drawn': drawn, 'files': json.loads(fjson or '[]')}
        best = {}
        for item, code, ev, w in con.execute('SELECT item, code, evidence, weight FROM reg_used'):
            reg_users[item].add(code)
            k = (code, item)
            best[k] = max(best.get(k, (0, '')), (w, ev))
        for (code, item), (w, ev) in best.items():
            reg_by_code[code].append((w, item, ev))

    inv = defaultdict(list)
    inv_path = os.path.join(PROJECT, 'tools', 'pipeline', 'manual_inventory.json')
    if os.path.exists(inv_path):
        for r in _json(inv_path):
            for k in set(re.findall(r'\b(?:R?M\d{3,4}[A-Z]{0,3}|[6-9]\d{4,5}|POD\d+[A-Z]?)\b', r['item'] + ' ' + r['project'])):
                inv[k.upper()].append(r)

    def kind_of(code):
        c = mods[code]['category']
        return 'model' if c == 'CONSOLE' else 'product' if c in PRODUCT_SERIES else 'module'

    def loose_code(code):
        """'POD 7', 'POD-7' and the family's 'POD7' in a POD7A manual all name POD7A."""
        fam = re.match(r'([A-Za-z]+)(\d+)', code)
        return re.escape(fam.group(1)) + r'[- ]?' + fam.group(2) + r'[A-Z]?\b' if fam else re.escape(code)

    def caps_run(text, code):
        """The upper-case words after the model number: 'POD 3 STEREO LEVEL VU METER SPECIFICATIONS Frequency' -> 'STEREO LEVEL VU METER'."""
        words = []
        for w in text.split()[:10]:
            if re.search(r'[a-z]', w) or re.fullmatch(loose_code(code) + r'\W*|' + re.match(r'[A-Za-z]*', code).group() + r'S?', w):
                break
            words.append(w)
        run = re.match(r'.*?\b(?:AMPLIFIER|PREAMP|PREAMPLIFIER|SWITCHER|SELECTOR|CONVERTER|INTERFACE|METER|MUXER|DEMUXER|GENERATOR|'
                       r'DETECTOR|SUPPLY|FADER|MODULE|INDICATOR|SYSTEM|CONSOLE|MIXER|EQUALIZER|COMPRESSOR|LIMITER|OSCILLATOR)\b',
                       ' '.join(words))   # ends at what the device is; a panel runs on into its controls, a drawing into its notes
        if not run:
            return ''
        keep = []   # back from that word while it reads as a name: "ENG PA; ASSIGNMENT MODULE" -> "ASSIGNMENT MODULE"
        for w in reversed(run.group().split()):
            if w == 'SERIES':
                return ''   # "8200 SERIES DISTRIBUTION SYSTEM" names the series, not the device
            if not (re.fullmatch(r'[A-Z][A-Z/&-]*|\d+X\d+|&|-', w) or re.fullmatch(r'\d+', w) and keep and keep[-1] in ('WATT', 'CHANNEL')) \
                    or w in ('ENG', 'DRN', 'CKD', 'APP', 'DATE', 'FINISH', 'SCALE', 'ISS'):
                break
            keep.append(w)
        return ' '.join(reversed(keep)).strip(' -:')

    def text_titles(code):
        """Names the device's own text gives, best first: a manual cover ("<code> <description> by Ward-Beck"),
        "<code> <description> User Manual", a document that opens with "<code> <DESCRIPTION>",
        then front panels and title blocks ("POD-10 DIGITAL AUDIO SWITCHER", "POD 5 - DUAL HEADSET AMPLIFIER")."""
        found, panel, lc = [[], [], []], Counter(), loose_code(code)
        for dest, kind, _ in files.get(code, []):
            txt = re.sub(r'\s+', ' ', ocr.get(sha_of.get(dest), '') or '').strip('\ufeff ')
            head = re.match(r'(.{4,160}?)\s+by Ward-Beck', txt[:800], re.I)
            if head:
                words = [w for w in head.group(1).split() if not re.fullmatch(r'-?\d{5,}', w)]
                flat = re.sub(r'[^A-Z0-9]', '', code.upper())
                acc = ''
                while words and len(acc) < len(flat) and flat.startswith(acc + re.sub(r'[^A-Z0-9]', '', words[0].upper())):
                    acc += re.sub(r'[^A-Z0-9]', '', words.pop(0).upper())   # drop the model number ("POD 7", "AMS81")
                if words and words[0].upper() == 'OPENGEAR':
                    words.pop(0)   # and the series: the page already says openGear
                title = re.split(r'\s*' + re.escape(code) + r'/\d+', ' '.join(words))[0]   # rear-panel captions ("POD10A/75 REAR")
                if acc:   # not a panel's "PODS AES by Ward-Beck Systems"
                    found[0].append(re.sub(r'\s+(?:PODS|User Manual)$', '', title, flags=re.I).strip(' -:'))
            m = re.search(re.escape(code) + r'(?:-3G)?\s+(.{6,90}?)\s+(?:User\s+)?(?:Manual|Guide|Information Sheet)', txt[:800], re.I)
            if m:
                found[1].append(m.group(1).strip(' -:'))
            m = re.match(lc + r'\s+(.*)', txt[:300])
            if m:
                found[2].append(caps_run(m.group(1), code))
            for m in re.finditer(r'(?<![\w/])' + lc + r'(?:\s+-)?\s+(?=[A-Z])', txt):
                panel[caps_run(txt[m.end():m.end() + 200], code)] += 1
        out = [t for f in found for t in f] + [t for t, _ in panel.most_common()]
        return [title_case(t) if t.isupper() or re.search(r'\b(?!(?:' + '|'.join(ACRONYMS) + r')\b)[A-Z]{4,}\b', t) else t
                for t in out if re.search(r'[A-Za-z]{4}', t)]   # "STEREO Audio SWITCHER" too

    DOC_TYPE = re.compile(r' - (?:SCHEMATIC|DOCUMENT|DRAWING|LAYOUT|COMPONENT LAYOUT|PCB|WIRING|SPECIFICATIONS|PARTS LIST|'
                          r'FUNCTIONAL|TOC|PRICE LIST|UNKNOWN|FRONT PANEL)\b[^-]*$')

    def file_title(code):
        """Most common descriptive title among the device's own files (e.g. 'Program Summing Amp')."""
        t = Counter()
        for dest, kind, _ in files.get(code, []):
            stem, ext = os.path.splitext(os.path.basename(dest))
            m = re.match(r'(?:\d{4}|19xx) - ' + re.escape(code) + r' - (.*)', stem)
            if not m or kind != 'module':
                continue
            title = re.sub(r'\(\d+\)$', '', m.group(1)).strip(' -')
            title = re.sub(r'\s*[-_]?\s*(?:User\s+)?(?:Manual|Guide)\b.*$', '', title, flags=re.I).strip(' -_')
            title = re.sub(r'^(?:' + loose_code(code) + r' - )+', '', title)   # "POD3 - MAXIMUM INPUT LEVEL - SPECIFICATIONS"
            if JUNK_TITLE.search(title) or DOC_TYPE.search(title):   # a sheet of the documents, not the device
                continue
            if (re.search(r'[A-Za-z]{4}', title) and not GENERIC.match(title)
                    and not re.match(r'^[^A-Za-z]|^(IMG|DSC|P\d|page|file|Picture|wbsps)', title, re.I)
                    and not re.search(r'\b(?:Iss\s?\d|Rev\s?\d|resize|copy|_\d)', title, re.I)):
                t[title] += 3 if ext.lower() in DOC_EXT else 1
        return t.most_common(1)[0][0] if t else ''

    def title_for(code):
        text = next((t for t in text_titles(code) if clean_name(t)), '')
        if kind_of(code) == 'product':
            return text or file_title(code)
        return file_title(code) or text

    titles = {c: title_for(c) for c in mods}
    # names from price lists: the WBSps.ca price guide, then (overriding) the factory price list itself
    if 'prices' in have:
        for code, desc in con.execute("SELECT code, description FROM prices WHERE kind = 'used market value' ORDER BY year"):
            d = re.sub(r'\bR?M\d{3,4}[A-Z]{0,3}\b', '', desc).strip(' -.')
            d = re.sub(r'\s+', ' ', d)
            if code in titles and re.search(r'[A-Za-z]{4}', d) and len(d) <= 60 and ' and ' not in d.lower() \
                    and (not titles[code] or JUNK_TITLE.search(titles[code]) or len(titles[code]) < 6):
                titles[code] = d
        for code, desc in con.execute("SELECT code, description FROM prices WHERE kind = 'list price' AND description != ''"):
            d = re.sub(r'\s*\d[\d,]*\.\d\d\b.*$', '', desc).strip(' .-')   # drop a neighbouring row that OCR ran in
            if code in titles and re.search(r'[A-Za-z]{4}', d) and len(d) <= 70:
                titles[code] = d
    titles = {c: clean_name(t) or '' for c, t in titles.items()}
    # names read by eye where no text layer has them (CorelDRAW text): data/names.json {code: {name, source}}
    names_path = os.path.join(HERE, 'data', 'names.json')
    if os.path.exists(names_path):
        for c, v in _json(names_path).items():
            if c in titles:
                titles[c] = v['name']
    # a product variant with nothing of its own takes its family's name (POD6B <- POD6, POD5A <- POD5, POD22 <- POD22A)
    for c in sorted(titles, key=natkey):
        fam = re.match(r'[A-Za-z]*\d+', c)
        if not titles[c] and fam and kind_of(c) == 'product':
            kin = sorted((k for k in titles if titles[k] and re.match(r'[A-Za-z]*\d+', k)
                          and re.match(r'[A-Za-z]*\d+', k).group() == fam.group() and kind_of(k) == 'product'),
                         key=lambda k: (k != fam.group(), natkey(k)))
            if kin:
                titles[c] = titles[kin[0]]
    # store names so other pages (index.html, search, timeline.html) can show them
    if not QUIET:
        if 'name' not in [r[1] for r in con.execute('PRAGMA table_info(modules)')]:
            con.execute('ALTER TABLE modules ADD COLUMN name TEXT')
        con.executemany('UPDATE modules SET name = ? WHERE code = ?', [(t or None, c) for c, t in titles.items()])
        con.commit()

    def item_line(kind, key):
        if kind == 'job':
            j = jobs[key]
            return f'{plink("job", key)} — {j["name"] or "job / serial number"}'
        m = mods[key]
        return f'{plink("dev", key)}' + (f' — {titles[key]}' if titles[key] else '') + f' _({m["category"]})_'

    # ------------------------------------------------------------ device pages
    for code, m in mods.items():
        k = kind_of(code)
        fl = sorted(files.get(code, []), key=lambda x: (x[2] or 9999, x[0]))
        group = 'Category' if k == 'module' else 'Series' if k == 'product' else 'Consoles'
        cat_link = (plink('cat', m['category'], m['category']) if k == 'module' else
                    plink('series', m['category'], m['category']) if k == 'product' else link('Console models', 'Consoles.md'))
        fam = re.match(r'[A-Za-z]*\d+', code)
        siblings = sorted((c for c in mods if c != code and fam and re.match(r'[A-Za-z]*\d+', c) and
                           re.match(r'[A-Za-z]*\d+', c).group() == fam.group()), key=natkey)
        own_dirs = sorted({module_dir_of(d) or os.path.dirname(d) for d, kd, _ in fl if kd != 'ad' or not d.startswith('ADVERTISEMENTS')})
        pkg = re.sub(r'[^A-Za-z0-9.-]+', '-', code) + '.zip'
        tryit = [link(f'full simulation: {SIM_NAMES.get(s, s)}', f'../siumulation.html?plugin={s}') for s in SIM_PAGES.get(code, [])]
        tryit += [link('KiCad symbol generator', f'../kicad.html?m={code}')]   # the generic simulator.html is retired
        if code in MODELS:   # tools/module_models.py: a 3-D model from its mechanical drawing
            tryit += [link('3-D model (STL)', f'../stl.html?m={code}')]
        if ROOT_2026_LINKS and os.path.exists(os.path.join(ROOT, '_packages', pkg)):
            tryit.append(link('download package (zip)', f'../_packages/{pkg}'))
        elif not ROOT_2026_LINKS:   # the package is its repo, as a zip from GitHub
            home = next((r for r in (where_now.repo_of((now(d + '/') or '') + 'x') for d in own_dirs) if r), None)
            if home and home[0] not in where_now.PRIVATE:
                tryit.append(link('download package (zip)', f'https://github.com/{where_now.OWNER}/{home[0]}/archive/refs/heads/main.zip'))
        rows = [('Type', k), (group, cat_link), ('Try it', ' · '.join(tryit)),
                ('Earliest dated evidence', f'{plink("year", m["year"])} — {kind_text(m["source"])}' if m['year'] else 'not dated yet'),
                ('Evidence', m['detail'] or '—'), ('Confidence', m['confidence'] or '—')]
        if m['years']:
            rows.append(('All years found', ', '.join(plink('year', y) for y in sorted({int(x) for x in m['years'].split(',')}))))
        if mod_jobs.get(code):
            js = sorted((j for j in mod_jobs[code] if j in jobs), key=lambda j: jobs[j]['year'] or 0)
            others = sorted(j for j in mod_jobs[code] if j not in jobs)
            rows.append(('Used in jobs', ', '.join([f'{plink("job", j)} ({wy(jobs[j]["year"])})' for j in js] + others)))
        if siblings:
            rows.append(('Variants', ', '.join(plink('dev', s) for s in siblings)))
        rows += folder_rows(own_dirs, 3)
        out = [front(type=k, code=code, title=titles[code], category=m['category'], year=m['year'],
                     confidence=m['confidence'], tags=[k, slug(m['category']).lower()] + ([decade(m['year'])] if m['year'] else [])),
               f'# {code}' + (f' — {titles[code]}' if titles[code] else ''), '']
        if SIM_PAGES.get(code):   # its simulation, up front (tools/pipeline/sim_links.py)
            out += ['**▶ ' + ' · '.join(link(f'Open the {SIM_NAMES.get(s, s)} simulation', f'../siumulation.html?plugin={s}')
                                       for s in SIM_PAGES[code]) + '** — front panel, operator tutorial, one second in slow motion, '
                    'block diagram, schematics and how each control drives the firmware', '']
        if DEVICE_LINKS.get(code):   # manuals and web apps (timelines/data/device_links.json)
            out += ['**▶ ' + ' · '.join(link(l['label'], l['url']) for l in DEVICE_LINKS[code]) + '**', '']
        out += [table(['', ''], rows)]
        out += spice_block(code)
        out += pinout_block(code)   # pinout & connections (wbs_pinout.py)
        out += (software_listings.sections(code, software) or software_listings.family_pointer(code, software, mods) or
                (['<a id="software"></a>', '', '## Software', '', f'The {code} is not in the engineering '
                  f'{link("software listings", "Software.md")} ({sw_span}): no firmware version is recorded for it.', '']
                 if k == 'product' else [])) if software else []   # firmware, versions and change notes (software_listings.py)
        dated = []
        for dest, kd, _ in fl:
            for y, kind, raw in dates_by_sha.get(sha_of.get(dest), [])[:3]:
                dated.append((plink('year', y), kind_text(kind), f'`{raw}`', flink(dest)))
        if dated:
            out += ['## Dates found in the documents', '', table(['Year', 'Kind', 'Text', 'File'], dated[:40])]
        rto = [d for d, _, _ in fl if 'RTO-144 Connections' in d]
        if inv.get(code):
            out += ['## Physical manual inventory', '', table(['Item', 'Location', 'Status', 'Scanned'],
                    [(r['item'], r['location'], r['status'], r['scanned_status']) for r in inv[code]])]
        adl = [d for d, kd, _ in fl if kd == 'ad' and not d.startswith('ADVERTISEMENTS')]
        if adl:
            out += ['## Ads & brochures', ''] + [f'- {flink(d)}' for d in adl] + ['']
        docs = [(y or '?', flink(d), nlink(d)) for d, kd, y in fl
                if kd != 'ad' and os.path.splitext(d)[1].lower() in DOC_EXT]
        imgs = [(y or '?', flink(d), nlink(d)) for d, kd, y in fl
                if kd != 'ad' and os.path.splitext(d)[1].lower() in IMG_EXT]
        other = [(y or '?', flink(d), nlink(d)) for d, kd, y in fl
                 if kd != 'ad' and os.path.splitext(d)[1].lower() not in DOC_EXT | IMG_EXT]
        for title, rows_ in (('Documents', docs), ('Photos & scans', imgs), ('Drawings & design files', other)):
            if rows_:
                more = f'\n_…and {len(rows_) - 150} more in the folder._\n' if len(rows_) > 150 else ''
                out += [f'## {title} ({len(rows_)})', '', table(['Year', 'File', ''], rows_[:150]) + more]
        if prices.get(code):
            prow = []
            for pr in prices[code]:
                src = next((d for d in dest_by_sha.get(pr['sha'], []) if f'/{code}/' in d), (dest_by_sha.get(pr['sha']) or [''])[0])
                prow.append((plink('year', pr['year']) if pr['year'] else '—', pr['kind'],
                             f'{pr["price"]:,.2f} {pr["cur"]}'.strip() if pr['price'] is not None else 'on request',
                             pr['desc'], pr['eff'] or '', flink(src, 'source') if src else pr['src']))
            at = next((n for n, l in enumerate(out) if isinstance(l, str) and l.startswith(('<div class="wbs-spice">', '<div class="wbs-conn">', '<svg class="wbs-panel'))), 3) + 1
            pin = next((n for n, l in enumerate(out) if l == '## Pinout & connections'), None)
            if pin is not None:   # after the pinout too
                at = next((n for n in range(pin + 1, len(out)) if isinstance(out[n], str) and out[n].startswith('## ')), len(out))
            out.insert(at, '## Price history\n\n' + table(['Year', 'Kind', 'Price', 'Listed as', 'Effective', 'Source'], prow))
        brows = []
        for d, _, _ in fl:
            if os.path.splitext(d)[1].lower() not in ('.pcb', '.brd'):
                continue
            b = boards_by_sha.get(sha_of.get(d))
            links = [link('interactive viewer', '../_previews/' + d + '.html')] \
                if ROOT_2026_LINKS or os.path.exists(os.path.join(SITE, '_previews', d + '.html')) else []
            if b and b.get('kicad_pcb'):
                links.append(flink('Engineering/PCB/' + b['kicad_pcb'], 'KiCad board'))
                for side in ('top', 'bottom'):
                    if b.get(side):
                        links.append(flink('Engineering/PCB/' + b[side], f'{side} render'))
            brows.append((flink(d), (b or {}).get('title') or (b or {}).get('board', ''), ' · '.join(links)))
        if brows:
            out += [f'## Circuit boards ({len(brows)})', '', table(['File', 'Board', 'Open'], brows)]
        subs = sorted(reg_by_code.get(code, []), key=lambda x: (-x[0], x[1]))
        if subs:
            ev_text = {'board': 'its circuit board', 'folder': 'drawing filed with it', 'manual': 'named in its manual'}
            out += [f'## Sub-assemblies & parts used ({len(subs)})', '',
                    table(['Item', 'What', 'Family', 'Year', 'How we know'],
                          [(link(it, f'Register-{slug(reg_items[it]["family"])}.md#{slug(it).lower()}'), reg_items[it]['title'],
                            reg_items[it]['family'], reg_items[it]['year'] or '', ev_text.get(ev, ev))
                           for w, it, ev in subs if it in reg_items])]
        bom = boms.get(code, [])
        if bom:
            by_b = defaultdict(list)
            for r in bom:
                by_b[r[0]].append(r)
            for board, rs in by_b.items():
                out += [f'## Parts list — board {board} ({len(rs)} parts)', '', f'_From {bom_src(rs[0][7])}; also in `timelines/data/bom.csv`._', '',
                        table(['Ref', 'Part', 'Value', 'Manufacturer', 'Mfr part no.'], [r[2:7] for r in rs[:400]])]
        cj = sorted({j for (j, c) in conn_ev if c == code}, key=lambda j: (jobs.get(j, {}).get('year') or 9999, j))
        if cj:
            out += [f'## Consoles & jobs it is connected to ({len(cj)})', '', '_Their own drawings name this module._', '',
                    table(['Job', 'Year', 'Drawing', 'Page'],
                          [(plink('job', j) if j in jobs else j, (jobs.get(j) or {}).get('year') or '', flink(conn_ev[(j, code)][0]), conn_ev[(j, code)][1])
                           for j in cj])]
        if named_in.get(code):
            ni = named_in[code]
            out += [f'## Named in other drawings & documents ({len(ni)})', '',
                    table(['File', 'Page'], [(flink(d), pg) for d, pg in ni[:60]]) + (f'\n_…and {len(ni) - 60} more._\n' if len(ni) > 60 else '')]
        if secs.get(code):
            out += ['## From the manuals', '',
                    '_Each manual split into its sections. Text that is the same in many Ward-Beck manuals '
                    f'(warranty, address, standard notes) is kept once on the {link("Boilerplate", "Boilerplate.md")} page and linked._', '']
            seen_txt = set()
            for kind, label in SECTION_KINDS:
                rows_ = [r for r in secs[code] if r[0] == kind]
                if not rows_:
                    continue
                seen_txt = set()
                out.append(f'### {label} ({len(rows_)})')
                out.append('')
                rows_.sort(key=lambda r: -len(r[4]))   # the fullest copy of each section first
                also = []
                for _, head, page, h, own, refs in rows_:
                    src = next((d for d in dest_by_sha.get(h, []) if f'/{code}/' in d), (dest_by_sha.get(h) or [''])[0])
                    where = (flink(src, os.path.basename(src)) if src else h[:10]) + f', p. {page}'
                    key = re.sub(r'\W+', '', own.lower())[:400]
                    if (key and key in seen_txt) or len(seen_txt) >= 3:
                        also.append(where)
                        continue
                    seen_txt.add(key)
                    bp = [f'<a href="Boilerplate.md#bp-{i}">{shared[i][0]} boilerplate ({shared[i][2]} devices)</a>'
                          for i in refs.split(',') if i in shared]
                    body = html_mod.escape(own[:6000]).replace('\n\n', '</p><p>').replace('\n', ' ')
                    out.append(f'<details><summary>{html_mod.escape(head.title())} — {len(own.split())} words · '
                               f'{html_mod.escape(os.path.basename(src) or h[:10])}, page {page}</summary>'
                               f'<p>{body or "<em>(only shared text)</em>"}</p>'
                               + (f'<p class="bp">Also: {" · ".join(bp)}</p>' if bp else '') + '</details>')
                    out.append(f'- source: {where}')
                if also:
                    out.append(f'- also in: {" · ".join(also[:30])}' + (f' _…and {len(also) - 30} more_' if len(also) > 30 else ''))
                out.append('')
        ds = drawings_for({d for d, _, _ in fl}, model=code)
        gal, n_gal = drawing_gallery(ds, {d for d, _, _ in fl})
        if ds or gal:
            out += [f'## Drawings ({len(ds) or n_gal})', '']
            if gal:
                out += ['_Each scan with its trace laid over it: the slider runs from the scan to the vector drawing. '
                        'Click one to see it large and save it as SVG, DXF, KiCad, PDF or PowerPoint._', ''] + gal
            if ds:
                out += ['_Read from the drawing title blocks._', '', table(DRAW_HDR, drawing_rows(ds[:150]))]
        if rto:
            out.insert(4, f'**RTO-144 connection sheet:** {flink(rto[0])}\n')
        out += footnotes_block(code)   # the simulations' footnotes, last on the page
        write(page_name('dev', code), '\n'.join(out))

    # ------------------------------------------------------------ job pages
    for j, jj in jobs.items():
        fl = sorted(files.get(j, []))
        out = [front(type='job', job=j, year=jj['year'], title=jj['name'], tags=['job', decade(jj['year'])]),
               f'# Job {j}' + (f' — {jj["name"]}' if jj['name'] else ''), '',
               table(['', ''], [('Year', f'{plink("year", jj["year"])} (first two digits of the job number)')] +
                     ([('Client', register[j].get('client', ''))] if j in register else []) +
                     ([('Drawing date', register[j]['date'])] if register.get(j, {}).get('date') else []) +
                     ([(link('Drawn by', STAFF), person(register[j]['drawn']))] if register.get(j, {}).get('drawn') else []) +
                     ([('Source', register[j].get('source', '') + ' (project register, tools/pipeline/projects.json)')] if j in register else []) +
                     [('Files', len(fl))] +
                     folder_rows(sorted({os.path.dirname(d) for d, kd, _ in fl if kd == 'job'}), 2))]
        if job_mods.get(j):
            out += ['## Modules in this job', '', '_Connected: listed for the job, or named in one of its own drawings._', ''] + \
                   [f'- {item_line("dev", c)}{seen_in(j, c)}' for c in sorted(job_mods[j], key=natkey) if c in mods] + ['']
        ds = drawings_for({d for d, _, _ in fl}, job=j)
        if ds:
            who = Counter(x for t in ds for x in (t['drawn'], t['checked']) if x)
            years_d = sorted({t['year'] for t in ds if t['year']})
            out += [f'## Drawings ({len(ds)})', '',
                    (f'Dated {years_d[0]}–{years_d[-1]}. ' if years_d else '') +
                    ('People: ' + ', '.join(person(i) for i, _ in who.most_common(8)) if who else ''), '',
                    table(DRAW_HDR, drawing_rows(ds[:200]))]
        if inv.get(j):
            out += ['## Physical manual inventory', '', table(['Item', 'Location', 'Status'],
                    [(r['item'], r['location'], r['status']) for r in inv[j]])]
        if fl:
            more = f'\n_…and {len(fl) - 200} more in the folder._\n' if len(fl) > 200 else ''
            out += [f'## Files ({len(fl)})', '', table(['File', ''], [(flink(d), nlink(d)) for d, _, _ in fl[:200]]) + more]
        write(page_name('job', j), '\n'.join(out))

    # ------------------------------------------------------------ projects without a job number (console folders)
    projects = {r[0]: dict(zip(('name', 'y0', 'y1', 'files', 'modules', 'note'), r))
                for r in con.execute('SELECT * FROM projects')} if 'projects' in have else {}
    proj_files = defaultdict(list)
    if projects and 'project' in [r[1] for r in con.execute('PRAGMA table_info(files)')]:
        for d, pr, y in con.execute('SELECT dest, project, year FROM files WHERE project != ""'):
            proj_files[pr].append((d, y))
    for name, pj in projects.items():
        fl = [(d, y) for pn, lst in proj_files.items()
              if re.sub(r'\b(?:wbs|console|consoles|done|archived)\b|[^a-z0-9]', '', pn.lower()) ==
              re.sub(r'\b(?:wbs|console|consoles|done|archived)\b|[^a-z0-9]', '', name.lower()) for d, y in lst]
        mods_p = [c for c in (pj['modules'] or '').split(', ') if c in mods]
        ds = drawings_for({d for d, _ in fl})
        span = f'{pj["y0"]}–{pj["y1"]}' if pj['y0'] and pj['y1'] != pj['y0'] else (str(pj['y0']) if pj['y0'] else 'not dated yet')
        out = [front(type='project', title=name, year=pj['y0'], tags=['project'] + ([decade(pj['y0'])] if pj['y0'] else [])),
               f'# {name}', '', link('← Consoles & projects', 'Consoles.md'), '',
               table(['', ''], [('Years', span + ' (from the dated files in this project)'), ('Files', pj['files']),
                                ('Job number', 'none found yet')] +
                     folder_rows(sorted({os.path.dirname(d) for d, _ in fl}), 3))]
        if mods_p:
            out += ['## Modules', ''] + [f'- {item_line("dev", c)}' for c in mods_p] + ['']
        if ds:
            out += [f'## Drawings ({len(ds)})', '', table(DRAW_HDR, drawing_rows(ds[:200]))]
        if fl:
            more = f'\n_…and {len(fl) - 200} more._\n' if len(fl) > 200 else ''
            out += [f'## Files ({len(fl)})', '', table(['Year', 'File', ''],
                    [(y or '?', flink(d), nlink(d)) for d, y in sorted(fl, key=lambda x: (x[1] or 9999, x[0]))[:200]]) + more]
        write(page_name('project', name), '\n'.join(out))

    # ------------------------------------------------------------ years + timeline
    by_year = defaultdict(lambda: {'jobs': [], 'devs': [], 'ads': []})
    for j, jj in jobs.items():
        by_year[jj['year']]['jobs'].append(j)
    for c, m in mods.items():
        if m['year']:
            by_year[m['year']]['devs'].append(c)
    for dest, y, item in ads:
        if y:
            by_year[y]['ads'].append((dest, item))
    if 'projects' in have:
        for (y0,) in con.execute('SELECT year_from FROM projects WHERE year_from IS NOT NULL'):
            by_year[y0]
    years = sorted(by_year)
    for y in years:
        b = by_year[y]
        i = years.index(y)
        nav = ' · '.join(filter(None, [plink('year', years[i - 1], f'← {years[i - 1]}') if i else '',
                                       link('Timeline', 'Timeline.md'),
                                       plink('year', years[i + 1], f'{years[i + 1]} →') if i + 1 < len(years) else '']))
        out = [front(type='year', year=y, tags=['year', decade(y)]), f'# {wy(y)}', '', nav, '']
        if b['jobs']:
            out += ['## Jobs', ''] + [f'- {item_line("job", j)}' for j in sorted(b['jobs'])] + ['']
        if b['devs']:
            out += ['## Earliest dated evidence', '', '_Modules, products and console models whose earliest dated document is from this year._', '']
            out += [f'- {item_line("dev", c)} — {kind_text(mods[c]["source"])}' for c in sorted(b['devs'], key=natkey)] + ['']
        if b['ads']:
            out += ['## Ads & brochures', ''] + [f'- {flink(d)}' + (f' — about {it}' if it else '') for d, it in sorted(b['ads'])] + ['']
        write(page_name('year', y), '\n'.join(out))

    # the timeline is made of projects; devices, price lists and ads are context under each year
    drawings_by_job = defaultdict(list)
    for t in tbs:
        if t['job']:
            drawings_by_job[t['job']].append(t)
    for t in tbs:   # drawings dated inside a project folder count as activity on that project
        for j in jobs:
            if f'/{j}' in t['source'] and t not in drawings_by_job[j]:
                drawings_by_job[j].append(t)
    price_years = defaultdict(set)
    for code, prs in prices.items():
        for pr in prs:
            if pr['kind'] == 'list price' and pr['year']:
                price_years[pr['year']].add(pr['src'])
    tl = [front(type='index', title='Timeline'), '# Ward-Beck timeline', '',
          f'**[→ Switch to the visual timeline](../{TIMELINE})** (years left to right, projects wired to their modules)', '',
          'The timeline is built from **projects**: every job / serial number, dated by its number (first two digits) and by the '
          'dates on its drawings. Under each year: the modules used in those projects, then the price lists, the devices whose '
          'earliest dated document falls in that year, and the ads. Open a year for details.', '']
    for dec in sorted({decade(y) for y in years}):
        tl += [f'## {dec}', '']
        for y in [y for y in years if decade(y) == dec]:
            b = by_year[y]
            tl.append(f'### {plink("year", y)}')
            tl.append('')
            for j in sorted(b['jobs']):
                jj, dw = jobs[j], drawings_by_job.get(j, [])
                mods_j = sorted((c for c in job_mods.get(j, []) if c in mods), key=natkey)
                bits = [f'**{plink("job", j)}** — {jj["name"] or "project"}']
                if mods_j:
                    bits.append('modules ' + ', '.join(plink('dev', c) for c in mods_j[:12]) + (' …' if len(mods_j) > 12 else ''))
                if dw:
                    who = Counter(x for t in dw for x in (t['drawn'], t['checked']) if x)
                    bits.append(f'{len(dw)} drawings' + (' by ' + ', '.join(person(i) for i, _ in who.most_common(3)) if who else ''))
                tl.append('- ' + ' · '.join(bits))
            for name, pj in sorted(projects.items()):
                if pj['y0'] == y:
                    span = f'{pj["y0"]}–{pj["y1"]}' if pj['y1'] and pj['y1'] != pj['y0'] else str(y)
                    mods_p = [c for c in (pj['modules'] or '').split(', ') if c in mods]
                    tl.append(f'- **{plink("project", name, name)}** ({span}, no job number)' +
                              (' · modules ' + ', '.join(plink('dev', c) for c in mods_p[:12]) if mods_p else ''))
            for ev in events.get(str(y), []):
                tl.append(f'- **Company:** {ev["what"]} _({ev.get("source", "")})_')
            extra = []
            if price_years.get(y):
                extra.append(f'price list{"s" if len(price_years[y]) > 1 else ""}: ' + link(str(len(price_years[y])), 'Prices.md'))
            if b['devs']:
                extra.append('first documented: ' + ', '.join(plink('dev', c) for c in sorted(b['devs'], key=natkey)))
            if b['ads']:
                extra.append(f'{len(b["ads"])} ads')
            if extra:
                tl.append('- _' + ' · '.join(extra) + '_')
            tl.append('')
    undated = sorted((c for c, m in mods.items() if not m['year']), key=natkey)
    tl += [f'## Not dated yet ({len(undated)})', '', ', '.join(plink('dev', c) for c in undated), '']
    write('Timeline', '\n'.join(tl))

    # ------------------------------------------------------------ category / series indexes
    def dev_table(codes):
        return table(['Code', 'Name', 'Earliest evidence', 'Confidence', 'Files'],
                     [(plink('dev', c), titles[c], plink('year', mods[c]['year']) if mods[c]['year'] else '—',
                       mods[c]['confidence'] or '—', len(files.get(c, [])))
                      for c in sorted(codes, key=natkey)])   # model order: POD1, POD2 … POD10, POD10A
    cats = defaultdict(list)
    for c in mods:
        cats[(kind_of(c), mods[c]['category'])].append(c)
    for (k, cat), codes in cats.items():
        if k == 'model':
            continue
        kind = 'cat' if k == 'module' else 'series'
        write(page_name(kind, cat), '\n'.join([front(type='category' if k == 'module' else 'series', title=cat),
                                              f'# {cat}', '', link('← All ' + ('modules' if k == 'module' else 'products'),
                                              'Modules.md' if k == 'module' else 'Products.md'), '', dev_table(codes)]))
    for k, name, title, intro in (('module', 'Modules', 'Modules', 'Plug-in modules (M4xx–M6xx and friends), grouped by the categories used in `PUBLIC/RAW Photos`.'),
                                  ('product', 'Products', 'Products', 'Later product lines: openGear, 8200 series, micro series, PODs, metering, Buddies, RTO-144.')):
        out = [front(type='index', title=title), f'# {title}', '', intro, '']
        for (kk, cat), codes in sorted(cats.items(), key=lambda x: x[0][1]):
            if kk == k:
                out.append(f'- {plink("cat" if k == "module" else "series", cat, cat)} — {len(codes)} '
                           f'({sum(1 for c in codes if mods[c]["year"])} dated)')
        write(name, '\n'.join(out + ['']))

    und = defaultdict(int)
    for dest, kind, item, year in con.execute("SELECT dest, kind, item, year FROM files WHERE kind='console'"):
        und['/'.join(dest.split('/')[:3])] += 1
    inf_path = os.path.join(HERE, 'data', 'inferred_years.json')
    inferred = _json(inf_path).get('console_folders', {}) if os.path.exists(inf_path) else {}
    out = [front(type='index', title='Consoles'), '# Consoles & jobs', '',
           'Custom consoles and projects are known by their job / serial number; the first two digits are the year.', '']
    for dec in sorted({decade(j['year']) for j in jobs.values()}):
        out += [f'## {dec}', ''] + [f'- {item_line("job", j)} ({wy(jobs[j]["year"])})'
                                    for j in sorted(jobs, key=lambda j: (jobs[j]['year'], j)) if decade(jobs[j]['year']) == dec] + ['']
    out += ['## Projects without a job number', '', '_Console folders with no job number in their path, dated by their files._', '']
    out += [f'- {plink("project", n, n)} — ' + (f'{p["y0"]}–{p["y1"]}' if p['y0'] else 'not dated yet') + f', {p["files"]} files'
            for n, p in sorted(projects.items(), key=lambda kv: (kv[1]['y0'] or 9999, kv[0]))] + ['']
    models = sorted((c for c in mods if kind_of(c) == 'model'), key=natkey)
    out += ['## Console models', '', dev_table(models), '## Consoles without a job number', '',
            '_Folders of console material with no job number in their path, each dated by tracing what it holds: '
            'its project, the model it shows, its drawing set, its files and the modules they name._', '']
    def und_key(d):
        k = d.split('/')[-1]
        return (inferred.get(k, {}).get('year') or 9999, k)
    out += [f'- {dlink(d, d.split("/")[-1])} — ' +
            (f'{wy(inferred[d.split("/")[-1]]["year"])}, {inferred[d.split("/")[-1]]["how"]}' if d.split('/')[-1] in inferred else 'not dated yet') +
            f' · {n} files' for d, n in sorted(und.items(), key=lambda kv: und_key(kv[0]))] + ['']
    write('Consoles', '\n'.join(out))

    out = [front(type='index', title='Advertisements'), '# Advertisements, brochures & press', '',
           'Recovered text comes from OCR. Ads that name a device are also copied into that device\'s folder.', '']
    for y in sorted({y for _, y, _ in ads if y}) + [None]:
        sel = sorted((d, it) for d, yy, it in ads if yy == y)
        if not sel:
            continue
        out += [f'## {y or "Undated"}', '']
        for d, it in sel:
            txt = re.sub(r'\s+', ' ', ocr.get(sha_of.get(d), '') or '').strip()
            out.append(f'- {flink(d)}' + (f' — about {it}' if it else '') + (f'  \n  > {txt[:160]}…' if len(txt) > 20 else ''))
        out.append('')
    write('Advertisements', '\n'.join(out))

    # people
    out = [front(type='index', title='People'), '# People', '',
           f'{link("Oral History — Rumblings from the factory", "Oral-History.md")}: the Beck family\'s answers about the people, '
           'the factory and the modules (tools/factory_rumblings.py).', '', '<a id="drawing-staff"></a>', '## Drawing staff', '',
           'Initials from the drawing title blocks (DRN = drawn, CKD = checked, APP = approved, ENG = engineer). '
           'Names come from `tools/pipeline/people.json`; add a name there and re-run to fill in more.', '',
           table(['Initials', 'Name', 'Drawings', 'Roles', 'Active'],
                 [(plink('person', i, i), p['name'] or '—', p['drawings'], p['roles'] or '',
                   f'{p["first"]}–{p["last"]}' if p['first'] else '—')
                  for i, p in sorted(people.items(), key=lambda kv: (-(kv[1]['drawings'] or 0), kv[0]))])]
    write('People', '\n'.join(out))

    # console lives (make_consoles.py): a console's story goes on when it is re-homed, with the users who keep it
    lives = con.execute('SELECT name, model, owner, kind, note, modules, files FROM consoles').fetchall() if 'consoles' in have else []
    if lives:
        life = defaultdict(list)
        for n, y, what, place, src in con.execute('SELECT name, year, what, place, source FROM console_life ORDER BY name, seq'):
            life[n].append((y, what, place, src))
        rows = []
        for n, model, owner, kind, note, mods_s, files_s in lives:
            ys = [y for y, *_ in life[n] if y]
            rows.append((plink('console', n, n), model or '', owner, kind, ' → '.join(wy(y) for y in ys) or '—'))
            o = [front(type='console', title=n, tags=['console', 'user console' if kind == 'user console' else 'console life']),
                 f'# {n}', '', link('← Console lives', 'Console-lives.md'), '',
                 table(['', ''], [r for r in (('Model', model), ('Owner', owner), ('Kind', kind)) if r[1]]), '']
            if note:
                o += [note, '']
            o += ['## Life', '', '_It carries on each time it is re-homed._', '',
                  table(['Year', 'What happened', 'Where', 'Source'],
                        [(plink('year', y) if y else 'before', what, place, src) for y, what, place, src in life[n]])]
            ms = [m for m in json.loads(mods_s or '[]')]
            if ms:
                o += ['## Modules in it', '', ' · '.join(plink('dev', m, m) if m in mods else m for m in ms), '']
            fs = json.loads(files_s or '[]')
            if fs:
                imgs = [(p, d) for p, d in fs if os.path.splitext(p)[1].lower() in IMG_EXT]
                if ROOT_2026_LINKS:
                    cells = ''.join(f'<a href="../viewer.html?f={quote(d or "../WBSps.env/" + p)}"><img loading="lazy" alt="" '
                                    f'src="{quote("../" + d if d else "../../WBSps.env/" + p)}"></a>' for p, d in imgs[:40])
                    rows_ = [(link(os.path.basename(p), '../../WBSps.env/' + p), flink(d, 'copy') if d else '—') for p, d in fs[:120]]
                else:   # the archive original where it lives now (the Members' photos: preservation-society)
                    home = lambda p, d: (now(d) if d else None) or now('../WBSps.env/' + p)
                    cells = ''.join(f'<a href="../viewer.html?f={quote(q)}"><img loading="lazy" alt="" src="{html_mod.escape(href(q, embed=True), quote=True)}"></a>'
                                    for q in (home(p, d) for p, d in imgs[:40]) if q)
                    rows_ = [(flink('../WBSps.env/' + p, os.path.basename(p)) if now('../WBSps.env/' + p) else esc_md(os.path.basename(p)),
                              flink(d, 'copy') if d and now(d) else '—') for p, d in fs[:120]]
                o += [f'## Photos & documents ({len(fs)})', '', f'<div class="thumbs">{cells}</div>', '',
                      table(['File', 'Filed in 2026'], rows_)]
            write(page_name('console', n), '\n'.join(o))
        out = [front(type='index', title='Console lives'), '# Console lives', '',
               'Consoles outlive their first home. Each one here goes on being re-homed, rebuilt and recorded on by the users '
               'who keep them: from what the archivist knows (`tools/pipeline/console_lives.json`) and the Members folders of the archive.', '',
               table(['Console', 'Model', 'Owner', 'Kind', 'Years'], rows)]
        write('Console-lives', '\n'.join(out))
    for ini, p in people.items():
        ds = [t for t in tbs if ini in (t['drawn'], t['checked'], t['approved'])]
        ds.sort(key=lambda t: (t['year'] or 9999, t['number'] or ''))
        jobs_p = sorted({t['job'] for t in ds if t['job']} | {j for t in ds for j in jobs if f'/{j}' in t['source']})
        o = [front(type='person', initials=ini, title=p['name'] or ini, tags=['person']),
             f'# {p["name"] or ini}' + (f' ({ini})' if p['name'] else ''), '', link('← People', 'People.md'), '',
             table(['', ''], [('Initials', ini), ('Name', p['name'] or 'unknown — add to tools/pipeline/people.json'),
                              ('Note', p['note'] or '—'), ('Drawings', p['drawings']), ('Roles', p['roles'] or '—'),
                              ('Active (dated drawings)', f'{p["first"]}–{p["last"]}' if p['first'] else '—')] +
                   ([('Projects', ', '.join(plink('job', j) if j in jobs else j for j in jobs_p))] if jobs_p else []))]
        if ds:
            o += ['## Drawings', '', table(DRAW_HDR, drawing_rows(ds[:300]))]
        write(page_name('person', ini), '\n'.join(o))

    # part-number registers (transformers, boards, sub-assemblies, mechanical parts)
    if reg_items:
        fams = defaultdict(list)
        for it, r in reg_items.items():
            fams[r['family']].append(it)
        sortkey = lambda it: [int(x) if x.isdigit() else x for x in re.findall(r'\d+|\D+', it)]
        out = [front(type='index', title='Registers'), '# Part-number registers', '',
               'Ward-Beck\'s own numbering for parts and sub-assemblies, gathered from drawing title blocks and file names, '
               'with the modules each item is used in.', '']
        out += [f'- {link(f, "Register-" + slug(f) + ".md")} — {len(v)} items, '
                f'{sum(1 for i in v if reg_users.get(i))} with known parent modules' for f, v in sorted(fams.items())] + ['']
        write('Registers', '\n'.join(out))
        for f, its in fams.items():
            o = [front(type='register', title=f), f'# {f}', '', link('← Registers', 'Registers.md'), '']
            for it in sorted(its, key=sortkey):
                r = reg_items[it]
                users = sorted(reg_users.get(it, []))
                o += [f'<a id="{slug(it).lower()}"></a>', '', f'### {it}' + (f' — {r["title"]}' if r['title'] else ''), '',
                      ' · '.join(filter(None, [f'{plink("year", r["year"])}' if r['year'] else '', f'drawn {person(r["drawn"])}' if r['drawn'] else '',
                                               f'{len(r["files"])} drawing{"s" if len(r["files"]) != 1 else ""}'])), '']
                if users:
                    o += ['Used in: ' + ', '.join(plink('dev', u) if u in mods else u for u in users[:60]), '']
                if r['files']:
                    o += [', '.join(flink(d, os.path.basename(d)) for d in r['files'][:6]) + (' …' if len(r['files']) > 6 else ''), '']
            write(page_name('reg', f), '\n'.join(o))

    # transformers: their own page (Ward-Beck folklore)
    xf = {it: r for it, r in reg_items.items() if 'transformer' in r['family'].lower()}
    if xf:
        key = lambda it: (int(it.split('-')[0]), int(it.split('-')[1]))
        out = [front(type='index', title='Transformers', tags=['transformers']), '# Ward-Beck transformers', '',
               'Ward-Beck designed and drew its own audio transformers. The type numbers are a family code: **60-n input**, '
               '**70-n output** and **80-n power** transformers. Many of the early drawings (1966–68) are drawn or checked by '
               f'{person("RB") if "RB" in people else "R. Beck"}. Each entry shows the drawing(s), the date on the title block, '
               'and the modules the type is used in (from parts lists, filed drawings and manuals).', '',
               ' · '.join(link(lbl, f'#{a}') for lbl, a in (('Input 60-n', 'input'), ('Output 70-n', 'output'), ('Power 80-n', 'power'))), '']
        for fam, anchor, label in (('Input', 'input', 'Input transformers (60-n)'), ('Output', 'output', 'Output transformers (70-n)'),
                                   ('Power', 'power', 'Power transformers (80-n)')):
            its = sorted((i for i, r in xf.items() if r['family'].startswith(fam)), key=key)
            if not its:
                continue
            out += [f'<a id="{anchor}"></a>', '', f'## {label} — {len(its)} types', '']
            for it in its:
                r = xf[it]
                users = sorted(reg_users.get(it, []))
                out += [f'<a id="{it.lower()}"></a>', '', f'### {it}' + (f' — {r["title"].title()}' if r['title'] else ''), '',
                        ' · '.join(filter(None, [plink('year', r['year']) if r['year'] else 'date not read',
                                                 f'drawn {person(r["drawn"])}' if r['drawn'] else '',
                                                 f'{len(r["files"])} drawing{"s" if len(r["files"]) != 1 else ""}'])), '']
                if users:
                    out += ['**Used in:** ' + ', '.join(plink('dev', u) if u in mods else u for u in users), '']
                pics = [d for d in r['files'] if d.lower().endswith(('.png', '.jpg', '.jpeg', '.gif'))][:2]
                pics = [q for q in (now(d) if not ROOT_2026_LINKS else d for d in pics) if q]
                out += [' '.join(f'[![{it}]({href(q, embed=True)})]({href(q)})' for q in pics), ''] if pics else []
        write('Transformers', '\n'.join(out))

    # (no Recordings page: the archive's audio list had no value as a page; timelines/data/audio.csv keeps it)

    # parts lists index
    if 'bom' in have:
        out = [front(type='index', title='Parts lists'), '# Parts lists (bills of materials)', '',
               'Component lists found in the archive\'s manuals and engineering files, by board. '
               'The full table is `timelines/data/bom.csv`; each device page shows its own list.', '',
               table(['Board', 'Device', 'Parts', 'Top manufacturers', 'Source'],
                     [(b, plink('dev', d) if d in mods else (d or '—'), n,
                       ', '.join(m for m, _ in Counter(x for (x,) in con.execute(
                           'SELECT manufacturer FROM bom WHERE board=? AND manufacturer != ""', (b,))).most_common(3)),
                       src.split('/')[-1])
                      for b, d, n, src in con.execute('SELECT board, device, COUNT(*), MIN(source) FROM bom GROUP BY board, device ORDER BY board')])]
        write('Parts-lists', '\n'.join(out))
    if shared:
        out = [front(type='index', title='Boilerplate'), '# Boilerplate in the manuals', '',
               f'Paragraphs that appear word for word in the manuals of five or more different devices: {len(shared)} of them. '
               'Device pages link here instead of repeating them.', '']
        for kind, label in SECTION_KINDS:
            rs = sorted(((n, i, t) for i, (k, t, n) in shared.items() if k == kind), reverse=True)
            if rs:
                out += [f'## {label} ({len(rs)})', '']
                for n, i, t in rs:
                    out += [f'<a id="bp-{i}"></a>', f'**{n} devices** — {esc(t)}', '']
        write('Boilerplate', '\n'.join(out))

    # prices
    out = [front(type='index', title='Prices'), '# Prices', '',
           '**List prices** come from original Ward-Beck price schedules (OCR, checked row by row); **used market value** '
           'comes from the WBSps.ca price guide in each website snapshot. "As read" keeps the raw OCR so any price can be checked.', '']
    allp = [(pr['year'] or 0, pr['kind'], code, pr) for code, prs in prices.items() for pr in prs]
    for (y, kind) in sorted({(a, b) for a, b, _, _ in allp}):
        sel = sorted(((c, pr) for yy, k, c, pr in allp if yy == y and k == kind), key=lambda cp: cp[0])
        srcs = sorted({pr['src'] for _, pr in sel})
        out += [f'## {y or "Undated"} — {kind}', '', 'Source: ' + ', '.join(
            flink(dest_by_sha[pr0['sha']][0], os.path.basename(s0)) if dest_by_sha.get(pr0['sha']) else s0
            for s0 in srcs for pr0 in [next(pr for _, pr in sel if pr['src'] == s0)]), '',
            table(['Model', 'Listed as', 'Price', 'Effective'],
                  [(plink('dev', c) if c in mods else c, pr['desc'],
                    f'{pr["price"]:,.2f} {pr["cur"]}'.strip() if pr['price'] is not None else 'on request', pr['eff'] or '')
                   for c, pr in sel])]
    write('Prices', '\n'.join(out))

    # documents (OCR'd scans filed with their devices / projects)
    docs = [(dest, year, item) for dest, kind, item, year in con.execute('SELECT dest, kind, item, year FROM files')
            if kind == 'doc' and dest.startswith('DOCUMENTS')]
    out = [front(type='index', title='Documents'), '# Documents', '',
           'Scanned documents with no device code in their file name, filed because their recovered text names a device or '
           'project. Each one is also copied into the folders of the devices / projects it mentions.', '']
    for folder in sorted({os.path.dirname(d) for d, _, _ in docs}):
        out += [f'## {folder}', ''] + [f'- {flink(d)}' + (f' ({y})' if y else '') + (f' — {it}' if it else '')
                                       for d, y, it in sorted(docs) if os.path.dirname(d) == folder] + ['']
    write('Documents', '\n'.join(out))

    write('About-the-data', '\n'.join([front(type='index', title='About the data'), '# About the data', '',
        'This wiki is generated from the archive in `WBSps.env` (never modified) by `tools/pipeline/run_all.sh`. '
        'Do not hand-edit generated pages; they are rewritten on every run. Add your own pages with new names.', '',
        '- **Database:** `timelines/wbs_timeline.db` (SQLite) — see `tools/pipeline/README.md` for every table.',
        '- **Data files:** `timelines/data/*.csv`, `timelines/data/timeline.json`.',
        '- **File history:** every JSON about a file is stored in order in the `blobs` table / `file_history` view.',
        '- **Per-file notes:** every copied file has a `.md` note (beside it; in a module folder, in its `OCR/` folder) with its year, origin and the dates found in it.', '',
        '## How dates are decided', '',
        '| Item | Source | Confidence |', '|---|---|---|',
        '| Job / serial number | first two digits | certain |',
        '| Module / product | earliest dated document: title-block `DATE`, `MANUAL ISSUE`, ©, month + year | high / medium |',
        '| No printed date | earliest job that references it | low |',
        '| Undated variant | earliest dated sibling (M402 ← M402B) | family |', '',
        'PDF creation dates (2003–2018 scans) are never used as design dates.', '']))

    # ------------------------------------------------------------ software: the index, and a page for each device known only from it
    if software:
        write('Software', software_listings.index_page(software, mods, front))
        for c in software['devices']:
            head = made_text(page_name('dev', c))[:400]
            # ours to write: no page yet, our own listing page, or a placeholder sim_pages.py made (make_wiki's pages win)
            if c not in mods and (not head or 'type: "software"' in head or 'made_by: "sim_pages"' in head):
                write(page_name('dev', c), software_listings.only_page(c, software, front))

    # ------------------------------------------------------------ home
    n_dev = len(mods)
    home = [front(type='home', title='Ward-Beck Systems archive'), '# Ward-Beck Systems archive (2026)', '',
            f'A wiki of the Ward-Beck Systems archive: **{n_dev}** modules, products and console models, '
            f'**{len(jobs)}** jobs, dated from **{min(years)}** to **{max(years)}**.', '',
            '## Start here', '',
            f'- {link("Timeline", "PAGES/Timeline.md")} — everything by year ({link("visual timeline", TIMELINE)})',
            f'- {link("Everything finder", "everything.html")} — search every file in the archive, filed or not, by name, code, year or text',
            f'- {link("Device simulations", "siumulation-index.html")} — {len(SIM_NAMES)} products, one second in slow motion: front panel, tutorial, block diagram, schematics, button → firmware trace',
            f'- {link("Modules", "PAGES/Modules.md")} — by category',
            f'- {link("Products", "PAGES/Products.md")} — openGear, 8200, micro, PODs, metering …',
            f'- {link("Consoles & jobs", "PAGES/Consoles.md")}',
            f'- {link("Console lives", "PAGES/Console-lives.md")} — consoles re-homed with their users: WILMA and the Members\' consoles',
            f'- {link("People", "PAGES/People.md")} — who drew and checked the drawings',
            f'- {link("Oral History", "PAGES/Oral-History.md")} — rumblings from the factory: the Beck family\'s answers',
            f'- {link("Prices", "PAGES/Prices.md")} — list prices and used values by year',
            f'- {link("Software", "PAGES/Software.md")} — firmware in every device: versions and what changed in each',
            f'- {link("Parts lists", "PAGES/Parts-lists.md")} — bills of materials by board',
            f'- {link("Transformers", "PAGES/Transformers.md")} — Ward-Beck\'s own 60-n input, 70-n output and 80-n power transformers',
            f'- {link("Boilerplate", "PAGES/Boilerplate.md")} — the text repeated across many manuals, kept once',
            f'- {link("Registers", "PAGES/Registers.md")} — transformers, boards, sub-assemblies and mechanical parts, and where they are used',
            f'- {link("Documents", "PAGES/Documents.md")} — scanned documents filed by what they mention',
            f'- {link("Advertisements", "PAGES/Advertisements.md")}',
            f'- {link("Parts", "PARTS.md")} — part numbers, naming convention, shelf locations',
            f'- {link("About the data", "PAGES/About-the-data.md")}',
            f'- {link("Live status", "status.html")} ({link("STATUS.md", "STATUS.md")}) — work in progress and archive figures, updated every minute', '',
            '## Folders', '',
            '| Folder | Contents |', '|---|---|',
            ] + (['| `Modules/<CATEGORY>/<code>/` | module files, named `YEAR - CODE - title`, in kind folders (`SCHEMATICS/`, `MANUALS/`, `PHOTOS/` …); each `.md` note in `OCR/` |',
                  '| `Products/<SERIES>/<model>/` | later product lines |',
                  '| `Consoles/<decade>/<job> - <project>/` | console and project files by job number; `Consoles/Models/` for M-numbered console models |',
                  '| `ADVERTISEMENTS/` | ads, brochures, press, NAB photos |',
                  '| `PARTS/`, `PARTS.md` | inventory and parts |',
                  '| `PAGES/` | the wiki pages |',
                  '| `timelines/` | database, data exports, scripts, visual timeline |', ''] if ROOT_2026_LINKS else [
                  '| `Github.WardBeckSystems/MODULES/<CATEGORY>/MODULES.<CATEGORY>.<code>-<function>/` | each module its own repo: files '
                  'named `YEAR - CODE - title` in kind folders (`SCHEMATICS/`, `MANUALS/`, `PHOTOS/` …); each `.md` note in `OCR/` |',
                  '| `Github.WardBeckSystems/PRODUCTS/PRODUCTS.<SERIES>/<model>/` | later product lines, a repo per series |',
                  '| `Github.WardBeckSystems/CONSOLE/Console/<job> - <project>/` | each console project its own repo (CONSOLE.\\*), '
                  'inside the Console index; console models in CONSOLE.MODEL.\\* |',
                  '| `Github.WardBeckSystems/INTERCOM/Intercom/<job> - <project>/` | each intercom project its own repo (INTERCOM.\\*) |',
                  '| `Github.WardBeckSystems/ADVERTISEMENTS/`, `PHOTOS/` | ads, brochures, press, NAB photos; photographs and drawings |',
                  '| `PARTS.md` | inventory and parts |',
                  '| `PAGES/` | the wiki pages |',
                  f'| `{wbs_home.url("timelines")}/` | the visual timeline and its data exports |', ''])
    MADE['Home'] = '\n'.join(home)


if __name__ == '__main__':
    main()
