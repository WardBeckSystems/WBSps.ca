#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""The archive's front page, index.html: a typed index of every model, styled as a 1970s Ward-Beck manual.

A black vinyl binder with a typed spine card; inside, typewritten letter pages on paper (the "binder" family that
tools/pipeline/page_chrome.py tags and wbs_skin.css leaves on its own typed paper). Page 1 is the contents and the
category index with page numbers, page 2 the about sheet, then one sheet per category (28 typed lines a sheet, long
categories run on to "continued" sheets): the console models first, then the modules by category, the transformers
and the products by series. Each row: the model number (a link to its home, or <span class="mn"> when it has none),
its name (or its family's) and its PDF, the sub-assemblies, boards and transformers it uses, the consoles and jobs it
was built into, and its year as YYYY|n (n = YYYY - 1967). A find box searches the rows. Every fact comes from data:

    modules      one row per module repo (MODULES.<CAT>.<M>-<Function>, found by tools/wbs_home.py), in its repo's
                 category; linked to the repo's page; its PDF the best one in the clone (manual, then data sheet)
    products     the database's models of the product series (8200 SERIES, METERING, PODS …), linked to a page of
                 their own under Engineering/ if the site has one, else to their folder <code>/ in a PRODUCTS.* repo
    consoles     the database's CONSOLE models, linked to their CONSOLE.MODEL.<code> repo on GitHub, plus the
                 hand-listed consoles of index_extra.json (R2K)
    transformers the registers' 60-n / 70-n / 80-n items and the modules each was built into
    every row    name and year (modules), parts used (reg_used), consoles / jobs and documents naming it (job_modules,
                 mentions) from the pipeline database; checked traced front panels from _catalog/panels/
    about sheet  the counts of models and categories; Files: the database's files catalogued under the listed models

Reads:   tools/pipeline/wbs_timeline.db (read-only: modules, reg_items, reg_used, job_modules, mentions, files); the
         clones in WBSps.ca/Github.WardBeckSystems (tools/wbs_home.py: MODULES.* repos, the top folders of the
         PRODUCTS.* repos at HEAD, every PDF in them); git ls-files Engineering/; PAGES/ (which pages exist);
         _catalog/panels/<code>.svg; tools/engineering/index_extra.json (the contents list, the about text, the R2K
         consoles and the few facts no other data holds); WBS_Logo.svg; THANKS.md; tools/pipeline/wbs_scan.js and
         wbs_skin.css (their version stamps, as tools/pipeline/page_chrome.py writes them)
Writes:  index.html at the site root (or --out); only when it changed. Nothing with --dry-run or --check
Status:  active; reproduces the root index.html (2026-12-06) from data. Not run by tools/pipeline/run_all.sh
Rerun:   safe: the page is written fresh from the data each time, and left alone when nothing but the date would
         change. "Issued" is the day the page last changed, so --check stays quiet from one day to the next
Needs:   standard library only; git (the PRODUCTS.* folders, the Engineering pages)

Usage:
    python3 tools/engineering/make_index.py --help
    python3 tools/engineering/make_index.py --dry-run           # build the page, report its counts, write nothing
    python3 tools/engineering/make_index.py --check             # exit 1 when index.html differs from what it would write
    python3 tools/engineering/make_index.py                     # write index.html
    python3 tools/engineering/make_index.py --out /tmp/i.html   # write it somewhere else

Tutorial:
    1. Change the data, not the page: a module's name or year in the pipeline database, a module's category by moving
       its repo (tools/recategorize_modules.py), a product's home by giving it a <code>/ folder in its PRODUCTS.* repo,
       a contents line or a console without a repo in tools/engineering/index_extra.json.
    2. Run --dry-run: it prints the counts of models, categories and sheets, and whether index.html would change.
    3. Run it, then `git diff --stat index.html`, look at the page (node tools/screenshot.mjs --serve . --out
       /tmp/index.png /index.html) and check its links (python3 tools/qc_links.py index.html).
    4. Commit index.html with explicit paths. Before a push, --check tells whether someone edited the page by hand
       (exit 1): carry such an edit into the data or into this script, never into the page.

Related: tools/wbs_home.py, tools/pipeline/page_chrome.py, tools/pipeline/make_registers.py (reg_items, reg_used),
         tools/pipeline/make_mentions.py, tools/engineering/make_catalog.py (search.html), tools/qc_links.py
"""
import argparse
import datetime
import html
import json
import os
import re
import sqlite3
import subprocess
import sys
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SITE = os.path.join(os.path.dirname(TOOLS), 'WBSps.ca')   # the folder the site serves as its root (2026-12-06)
DB = os.path.join(TOOLS, 'pipeline', 'wbs_timeline.db')
EXTRA = os.path.join(HERE, 'index_extra.json')
OUT = os.path.join(SITE, 'index.html')
GITHUB = 'https://github.com/WardBeckSystems/'
ROWS_PER_PAGE = 28   # what fits on a typed 8.5 x 11 sheet
FIRST = 3            # 1 contents, 2 about
e = html.escape


def href(*parts):
    return '/'.join(quote(p) for p in parts)


def site(*parts):
    return os.path.join(SITE, *parts)


def exists(*parts):
    return os.path.exists(site(*parts))


_published = None


def published(*parts):
    """A page or folder the site publishes: tracked by git in this repo (as tools/qc_links.py counts it), so a file
    another session has deleted but not committed yet still counts, and an untracked one does not."""
    global _published
    if _published is None:
        files = set(git_lines('-C', SITE, 'ls-files'))
        for g in [l.split('\t', 1)[1] for l in git_lines('-C', SITE, 'ls-files', '-s') if l.startswith('160000')]:
            files |= {g + '/' + f for f in git_lines('-C', site(g), 'ls-files')}   # a submodule publishes its files
        _published = files | {f.rsplit('/', i)[0] for f in files for i in range(1, f.count('/') + 1)}
    return '/'.join(parts).rstrip('/') in _published


def natkey(s):
    """Model numbers in number order: POD2 < POD10 < POD10A < POD12, M402 < M1026."""
    return [int(t) if t.isdigit() else t.upper() for t in re.split(r'(\d+)', s)]


def wy(y):
    """Years as Ward-Beck years: 1975|8 is the eighth year after the company opened in 1967|0."""
    return f'{y}|{int(y) - 1967}' if y else '--'


def git_lines(*args):
    out = subprocess.run(['git', *args], capture_output=True, text=True)
    return [l for l in out.stdout.split('\n') if l] if out.returncode == 0 else []


# ---------------------------------------------------------------------------------------------------- the data

def database():
    """What the pipeline database knows: {code: (category, year, name)}, the parts each model uses, the registers'
    transformers, and the consoles / jobs / documents that name each model."""
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    models = {c: (cat, y, (n or '').strip()) for c, cat, y, n in con.execute('SELECT code, category, year, name FROM modules')}
    subs = {}
    for code, item, title, fam, _ in con.execute(
            '''SELECT u.code, u.item, i.title, i.family, MAX(u.weight) w FROM reg_used u JOIN reg_items i ON i.item = u.item
               GROUP BY u.code, u.item ORDER BY u.code, w DESC, u.item'''):
        subs.setdefault(code, []).append((item, title or '', fam))
    items = con.execute("SELECT item, family, title, year FROM reg_items WHERE family LIKE '%transformers%'").fetchall()
    used = {}
    for item, code in con.execute('SELECT DISTINCT item, code FROM reg_used'):
        used.setdefault(item, []).append(code)
    context = {}
    for j, c in con.execute('SELECT job, code FROM job_modules ORDER BY job'):
        context.setdefault(c, ([], [0]))[0].append(j)
    for c, n in con.execute("""SELECT m.code, COUNT(DISTINCT m.sha256) FROM mentions m JOIN files f ON f.sha256 = m.sha256
                               WHERE f.kind NOT IN ('job', 'console') GROUP BY m.code"""):
        context.setdefault(c, ([], [0]))[1][0] = n
    files = {}   # the archive's files catalogued under each model (not the notes and sidecars beside them)
    for dest, item in con.execute('SELECT dest, item FROM files'):
        if item and not dest.endswith(('.json', '.md', ' (traced).dxf')):
            files[item] = files.get(item, 0) + 1
    con.close()
    return {'models': models, 'subs': subs, 'transformers': items, 'used': used, 'files': files,
            'context': {c: (js, n[0]) for c, (js, n) in context.items()}}


def module_repos(wbs_home):
    """{code: (category, repo name, clone folder)} for every MODULES.<CAT>.<code>[-<Function>] clone."""
    out = {}
    for name, path in wbs_home.repos().items():
        if name.startswith('MODULES.') and name.count('.') >= 2:
            _, cat, rest = name.split('.', 2)
            out[re.match(r'[^-]+', rest).group()] = (cat, name, path)
    return out


def product_homes(wbs_home):
    """{code: (repo name, folder)}: the top folders of the PRODUCTS.* repos (one per product, as committed)."""
    out = {}
    for name, path in sorted(wbs_home.repos().items()):
        if name.startswith('PRODUCTS.'):
            for d in git_lines('-C', path, 'ls-tree', '-d', '--name-only', 'HEAD'):
                out.setdefault(d, (name, os.path.join(path, d)))
    return out


def engineering_pages():
    """{folder name: its page}: the pages the site publishes under Engineering/ (the shortest path of a name wins)."""
    out = {}
    for f in sorted(git_lines('-C', SITE, 'ls-files', 'Engineering'), key=lambda f: (f.count('/'), f)):
        parts = f.split('/')
        if parts[-1] == 'index.html' and len(parts) > 2:
            out.setdefault(parts[-2], f)
    return out


_homed = None


def wiki_page(code):
    """The model's wiki sheet, PAGES/<code>.html (a name with spaces is written with dashes there), or its page in its
    own repo when tools/device_pages_home.py moved it there (PAGES/<code>.html is then only a redirect)."""
    global _homed
    if _homed is None:
        _homed = {}
        tsv = os.path.join(TOOLS, 'device_pages_home.tsv')
        if os.path.exists(tsv):
            for l in open(tsv, encoding='utf-8'):
                x = l.rstrip('\n').split('\t')
                if not l.startswith('#') and len(x) >= 2 and x[0].endswith('.html'):
                    _homed[os.path.relpath(x[0], 'WBSps.ca')] = os.path.relpath(x[1], 'WBSps.ca')
    for name in (code, code.replace(' ', '-')):
        own = _homed.get('PAGES/' + name + '.html')
        if own and published(*own.split('/')):
            return href(*own.split('/'))
        if published('PAGES', name + '.html'):
            return href('PAGES', name + '.html')
    return None


def best_pdf(folder):
    """The model's own PDF to jump straight to: a manual first, then a data sheet / brochure, the biggest of a kind."""
    found = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith('.')]
        for f in files:
            if f.lower().endswith('.pdf'):
                n = f.lower()
                rank = 0 if re.search(r'manual|tech|instruction|service', n) else 1 if re.search(r'data|spec|brochure|sheet', n) else 2
                p = os.path.join(root, f)
                found.append((rank, -os.path.getsize(p), os.path.relpath(p, SITE).replace(os.sep, '/')))
    return min(found)[2] if found else None


def panel_size(code):
    """A checked traced front panel, _catalog/panels/<code>.svg: (href, width, height) from its viewBox."""
    p = site('_catalog', 'panels', code + '.svg')
    if not os.path.exists(p):
        return None
    with open(p, encoding='utf-8') as f:
        m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', f.read(2000))
    return (href('_catalog', 'panels', code + '.svg'), round(float(m.group(1))), round(float(m.group(2)))) if m else None


def logo_svg():
    """WBS_Logo.svg inlined in the text colour, so CSS can tint it."""
    if not exists('WBS_Logo.svg'):
        return 'WBS'
    s = open(site('WBS_Logo.svg'), encoding='utf-8').read()
    s = s[s.index('<svg'):].replace('#231f20', 'currentColor')
    return re.sub(r'<svg [^>]*>(<title[^<]*</title>)?', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="178 214 437 183" aria-hidden="true">', s, 1).strip()


def thanks():
    """Names listed as '- name' in THANKS.md, then the wall of fame (preservation-society supporters.json) not already there.

    Why: the user asked for the wall of fame on the WBSps list (user, 2026-12-17: "the wall of fame should be added to
    the WBSPS list"). supporters.json stays the one list of the wall of fame (the XTM's QUOTES reads it too).
    """
    names = [l[2:].strip() for l in open(site('THANKS.md'), encoding='utf-8') if l.startswith('- ')] if exists('THANKS.md') else []
    fame = site('Github.WardBeckSystems', 'preservation-society', 'supporters.json')
    if os.path.exists(fame):
        for p in json.load(open(fame, encoding='utf-8')).get('people', []):
            if p.get('name') and p['name'] not in names:
                names.append(p['name'])
    # by surname, as THANKS.md is (a company or a family by its first word)
    return sorted(names, key=lambda n: ((n.split()[-1] if short_name(n) != n else n).lower(), n.lower()))


# A name that is a company, a site or a family, not one person: shown whole.
NOT_A_PERSON = re.compile(r'(\.(com|ca|org|net)\b|,|\bLLC\b|\bInc\b|\bElectronics\b|\bAudio\w*\b|\bFamily\b)', re.I)


def short_name(n):
    """A person's name as first name and last initial ("Richard L. Hess" -> "Richard H."); others whole.

    Why: the user asked for it (user, 2026-12-17: "first name last initial").
    """
    w = n.split()
    if len(w) < 2 or NOT_A_PERSON.search(n):
        return n
    return ' '.join(x for x in w[:-1] if not re.fullmatch(r'[A-Z]\.', x)) + f' {w[-1][0]}.'


# ---------------------------------------------------------------------------------------------------- the models

class Index:
    """Every model on the page, by group and category, with what each row shows."""

    def __init__(self, extra):
        sys.path.insert(0, TOOLS)
        import wbs_home
        self.extra = extra
        db = database()
        self.context, self.subs = db['context'], db['subs']
        self.names = {c: n for c, (_, _, n) in db['models'].items() if n and n.lower() != 'price list'}
        years = {c: y for c, (_, y, _) in db['models'].items() if y}
        mods, prods, pages = module_repos(wbs_home), product_homes(wbs_home), engineering_pages()
        self.skipped = []   # models the database lists in a module category that have no repo

        def entry(code, cat, link, wiki, home=None, **kw):
            pdf = best_pdf(home) if home else extra['pdfs'].get(code)
            return dict(code=code, name=self.names.get(code, ''), year=years.get(code), category=cat, href=link,
                        wiki=wiki, pdf=pdf, subs=self.subs.get(code, []), **kw)

        def module(code, repo, own=True):
            """A module row: linked to its repo's page; its PDF from the clone when the repo is its own."""
            cat, name, path = mods[repo]
            rel = wbs_home.url(name)
            link = rel + '/index.html' if os.path.exists(os.path.join(path, 'index.html')) else rel + '/'
            modules.setdefault(cat, []).append(entry(code, cat, href(*link.split('/')), href(*rel.split('/')) + '/', path if own else None))

        modules = {}
        for code in mods:
            module(code, code)

        consoles, products = [], {}
        module_cats = set(modules)
        for code, (cat, _, _) in db['models'].items():
            if cat == 'CONSOLE':
                consoles.append(entry(code, 'Models', GITHUB + 'CONSOLE.MODEL.' + quote(code), wiki_page(code)))
            elif code in mods:
                continue
            elif cat in module_cats:   # a variant kept in its family's repo (M923A in M923's), else not listed
                fam = max((r for r in mods if code.startswith(r) and code[len(r):].isalpha()), key=len, default=None)
                if fam:
                    module(code, fam, own=False)
                else:
                    self.skipped.append(code)
            else:   # a product: its page on the site, else its folder in its PRODUCTS.* repo, else no link
                repo, folder = prods.get(code, (None, None))
                link = href(*pages[code].split('/')) if code in pages else GITHUB + repo + '/tree/main/' + quote(code) if repo else None
                products.setdefault(cat, []).append(entry(code, cat, link, wiki_page(code), folder))
        for c in extra['consoles']:   # consoles with no repo of their own: their page and facts by hand
            consoles.append(dict(code=c['code'], name=c['name'], year=c['year'], category='Models', href=c['href'],
                                 wiki=None, pdf=None, subs=[], files=c.get('files')))

        page = {m['code']: m['href'] for ms in [consoles, *modules.values(), *products.values()] for m in ms if m['href']}
        self.groups = [
            ('Console Models', [{'name': 'Consoles', 'models': sorted(consoles, key=lambda m: (m['year'] or 9999, natkey(m['code'])))}]),
            ('Modules by Category', [{'name': c, 'models': sorted(modules[c], key=lambda m: natkey(m['code']))} for c in sorted(modules, key=natkey)]),
            ('Transformers', self.transformers(db['transformers'], db['used'], page)),
            ('Products by Series', [{'name': c, 'models': sorted(products[c], key=lambda m: natkey(m['code']))} for c in sorted(products, key=natkey)]),
        ]
        self.groups = [(t, [c for c in cats if c['models']]) for t, cats in self.groups]
        self.groups = [(t, cats) for t, cats in self.groups if cats]
        self.categories = [c for _, cats in self.groups for c in cats]
        self.files = sum(db['files'].get(m['code'], 0) + (m.get('files') or 0) for c in self.categories for m in c['models'])
        self.traced = {c: v for c in extra['panels_checked'] for v in [panel_size(c)] if v}

    def transformers(self, items, used, page):
        """Ward-Beck transformer types (60-n input, 70-n output, 80-n power) from the registers, with the modules
        they were built into."""
        key = lambda it: (int(it.split('-')[0]), int(it.split('-')[1]))
        doc = href('PAGES', 'Transformers.html') if published('PAGES', 'Transformers.html') else href('PAGES', 'Registers.html')
        cats = []
        for fam, label in (('Input', '60-x Series input transformers'), ('Output', '70-x Series output transformers'),
                           ('Power', '80-x Series power transformers')):
            rows = sorted((r for r in items if r[1].startswith(fam)), key=lambda r: key(r[0]))
            cats.append({'name': label, 'models': [
                dict(code=it, name=(title or '').title(), year=yr, category='', href=doc + '#' + it.lower(), wiki=None,
                     pdf=None, subs=[], used=[(c, page.get(c)) for c in sorted(used.get(it, []), key=natkey)])
                for it, _, title, yr in rows]})
        return cats

    # ------------------------------------------------------------------------------------------------ the rows

    def spaced_name(self, name):
        """Folder names to headings: Input-Pre-Amps -> Input Pre Amps; a series like 60-x keeps its dash."""
        return re.sub(r'-(?!x\b)', ' ', self.extra['series_names'].get(name, name))

    def family_name(self, code):
        """A model with no name of its own takes its family's (M166A -> M166's), as the row above shows it."""
        fam = re.match(r'[A-Za-z]*\d+', code)
        if not fam:
            return ''
        N = self.names
        same = sorted((c for c in N if c != code and re.match(r'[A-Za-z]*\d+', c)
                       and re.match(r'[A-Za-z]*\d+', c).group() == fam.group() and N[c]), key=lambda c: (len(c), c))
        return N[same[0]] if same else ''

    def context_html(self, m):
        code = m['code']
        js, n = self.context.get(code, ([], 0))
        wiki = m['wiki']
        js = [j for j in js if j.isdigit() or re.fullmatch(r'[A-Z]{1,3}\d{3,5}[A-Z]?', j)]   # job numbers and console models, not folder names
        num = sorted((j for j in js if j.isdigit()), key=lambda j: (len(j), j)) + sorted((j for j in js if not j.isdigit()), key=natkey)
        shown = [f'<a href="{href("PAGES", "Job-" + j + ".html")}">{e(j)}</a>' if published('PAGES', 'Job-' + j + '.html') else e(j[:12])
                 for j in num[:2]]
        more = (f' <a href="{wiki}" title="all {len(num)} consoles / jobs">+{len(num) - 2}</a>' if wiki else f' +{len(num) - 2}') if len(num) > 2 else ''
        what = f'{n} doc{"s" * (n != 1)}'
        docs = (f'<a href="{wiki}" title="other drawings and documents that name {e(code)}">{what}</a>' if wiki else what) if n else ''
        if not num and not n:
            return f'<span class="ctx">{m["files"]} files</span>' if m.get('files') else '<span class="ctx">--</span>'
        return '<span class="ctx">' + (' · '.join(shown) + more + ('<br>' if docs and shown else '') if shown else '') + docs + '</span>'

    def register_href(self, item, fam):
        slug = lambda t: re.sub(r'[^A-Za-z0-9]+', '-', t).strip('-')
        return href('PAGES', f'Register-{slug(fam)}.html') + '#' + slug(item).lower()

    def row(self, m):
        pdf = m.get('pdf')
        pdf_link = (f' <a class="pdf" href="viewer.html?f={quote(pdf, safe="/()")}" title="Straight to its PDF: '
                    f'{e(os.path.basename(pdf))}">PDF</a>') if pdf else ''
        sb = m['subs']
        sub_html = ''
        if sb:   # sub-assemblies, boards and transformers this model uses (strongest evidence first)
            shown = [f'<a href="{self.register_href(it, fam)}" title="{e(fam)}">{e(it)}</a>' + (f' {e(t.title()[:34])}' if t else '')
                     for it, t, fam in sb[:4]]
            sub_html = '<span class="subs">↳ ' + ' · '.join(shown) + (f' · +{len(sb) - 4}' if len(sb) > 4 else '') + '</span>'
        used = m.get('used')
        if used:   # transformers: the modules they were built into
            shown = [f'<a href="{p}">{e(c)}</a>' if p else e(c) for c, p in used[:8]]
            sub_html = '<span class="subs">↳ used in ' + ' · '.join(shown) + (f' · +{len(used) - 8}' if len(used) > 8 else '') + '</span>'
        key = (m['code'] + ' ' + m['name'] + ' ' + ' '.join(it + ' ' + t for it, t, _ in sb) + ' ' + ' '.join(c for c, _ in used or [])).lower()
        tr = self.traced.get(m['code'])
        trace = f' data-tr="{tr[0]}" data-trw="{tr[1]}" data-trh="{tr[2]}"' if tr else ''
        num = f'<a href="{m["href"]}">{e(m["code"])}</a>' if m['href'] else f'<span class="mn">{e(m["code"])}</span>'
        return (f'<li class="row" data-code="{e(key)}" data-m="{e(m["code"])}" data-n="{e(m["name"])}" data-cat="{e(m["category"])}"{trace}>{num}'
                f'<span class="ti">{e(m["name"] or self.family_name(m["code"]))}{pdf_link}</span>'   # line 1: model, name and its PDF
                f'<span class="nm">{sub_html}</span>{self.context_html(m) if not used else "<span></span>"}'   # line 2
                f'<span>{wy(m["year"])}</span></li>')

    def lines(self, m):
        """Typed lines a row takes: a long name (about 22 characters to a line), context, parts used."""
        ctx = self.context.get(m['code'], ([], 0))
        return (1 + max(0, len(m['name']) - 1) // 22 + (1 if ctx[0] and ctx[1] and not m['subs'] else 0)
                + (min(4, len(m['subs'])) + 1) // 2 + (1 if m['subs'] else 0) + (1 if m.get('used') else 0))

    def sheets(self):
        """One letter page per category; long categories run on to "(continued)" sheets, filled by typed lines."""
        out = []   # (group title, category, models, continued?, total, more?)
        for title, cats in self.groups:
            for c in cats:
                chunk, used, start, models = [], 0, 0, c['models']
                for i, m in enumerate(models):
                    if chunk and used + self.lines(m) > ROWS_PER_PAGE:
                        out.append((title, c['name'], chunk, start > 0, len(models), True))
                        chunk, used, start = [], 0, i
                    chunk.append(m)
                    used += self.lines(m)
                if chunk:
                    out.append((title, c['name'], chunk, start > 0, len(models), False))
        return out


# ---------------------------------------------------------------------------------------------------- the page

def spaced(text):
    return '&nbsp;&nbsp;'.join(e(w) for w in text.split())


def contents_html(entries):
    """The contents list: a), b) … (a marked line keeps its mark and takes no letter); a missing page is stamped."""
    out, i = [], 0
    for x in entries:
        local = not re.match(r'https?:', x['href'])
        ready = not local or published(x['href'].split('#')[0].split('?')[0])
        name = (f'<a href="{e(x["href"])}" title="{e(x["text"])}">{e(x["title"])}</a>' if ready
                else f'<span title="{e(x["text"])}">{e(x["title"])}</span> <span class="stamp">in preparation</span>')
        ix = x.get('mark') or f'{chr(97 + i)})'
        i += 'mark' not in x
        out.append(f'<li><span class="ix">{e(ix)}</span><span class="it">{name}</span></li>')
    return ''.join(out)


def render(ix, issued):
    """The whole page, as a string, issued on the given day."""
    LOGO = logo_svg()
    LETTERHEAD = f'''<a class="letterhead" href="#p1" title="Back to the index">
      <div class="mark" role="img" aria-label="Ward-Beck Systems">{LOGO}</div>
      <p>WBSps.ca Archive Index<br><small>The records of Ward-Beck Systems Limited, Scarborough, Ontario</small></p>
    </a>'''
    HEAD = ('<ul class="tab"><li class="row head"><span>Model</span><span>Name</span><span title="consoles / jobs it was '
            'built into, and other drawings that show it">Module in context</span><span>Year</span></li>')

    sheets = ix.sheets()
    first_page = {}
    for n, (title, cat, *_) in enumerate(sheets):
        first_page.setdefault((title, cat), FIRST + n)

    def sheet(n, title, cat, models, cont, total, more):
        group = title.split(' by ')[0] if ' by ' in title else title
        head = f'{group} · {ix.spaced_name(cat)}' + (' (continued)' if cont else '')
        return f'''<article class="page sheet" id="p{n}">
    <div class="toner" aria-hidden="true"></div><div class="scan" aria-hidden="true"></div>
    <svg class="fp" aria-hidden="true"></svg>
    {LETTERHEAD}
    <h2 class="title"><u>{spaced(head)}</u></h2>
    <section class="cat" data-cat><h3><u>{e(ix.spaced_name(cat))}</u><span>{total} models</span></h3>
    {HEAD}
    {"".join(ix.row(m) for m in models)}</ul></section>
    {f'<p class="cont">- continued on page {n + 1} -</p>' if more else ''}
    <a class="back" href="#p1">&larr; Index</a>
    <div class="folio">- {n} -</div>
  </article>'''

    index_rows = []
    for title, cats in ix.groups:
        index_rows.append(f'<li class="grp">{e(title)}</li>')
        for c in cats:
            pg = first_page[(title, c['name'])]
            index_rows.append(f'<li class="lead" data-cat-link="{e(c["name"])}"><a href="#p{pg}">'
                              f'{e(re.sub(r"(?<=\d)-X", "-x", ix.spaced_name(c["name"]).title()))}</a><span class="dots" aria-hidden="true"></span>'
                              f'<span class="cnt">{len(c["models"])}</span><span class="pg">{pg}</span></li>')
    sheet_index = f'<ol class="leaders">{"".join(index_rows)}</ol>'
    listing_pages = '\n'.join(sheet(FIRST + n, *s) for n, s in enumerate(sheets))
    contents = contents_html(ix.extra['contents'])
    n_models = sum(len(c['models']) for c in ix.categories)
    names = thanks()
    THANKS = (f'''<h3 class="sect"><u>Special Thanks:</u></h3>
    <p class="para">This archive is kept online with help from these people:</p>
    <div class="thanks-roll"><ul class="thanks">{"".join(f"<li>{e(short_name(n))}</li>" for n in names)}</ul><ul class="thanks" aria-hidden="true">{"".join(f"<li>{e(short_name(n))}</li>" for n in names)}</ul></div>''' if names else '')
    FIND = '''<div class="find">
      <label for="q">Find model:</label>
      <input id="q" type="search" placeholder="M441M or summing" autocomplete="off" spellcheck="false">
      <span id="count" aria-live="polite"></span>
      <ol id="hits" hidden></ol>
    </div>'''
    LEGEND = '<p class="legend">Year is written YYYY|n: n years since Ward-Beck opened in 1967|0. "--" until the timeline build has dated the model.</p>'

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>WBSps Archive 2026</title>
<link rel="icon" href="WBS_Logo.svg">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:ital,wght@0,400;0,700;1,400&family=Michroma&display=swap">
<style>
/* Layout: a black vinyl WBS binder (spine card + logo) holding typewritten letter-size pages. Single look by design. */
:root {{
  --vinyl: #141414; --welt: #2a2a2a; --card: #ebe5cf; --paper: #fbfaf4; --type: #1c1c1c;
  --faint: #6d6a63; --rule: #1c1c1c; --stamp: #a52a22; --link: #1c1c1c; --logo: #c9c9c9;
  --typewriter: "Courier Prime", "Courier New", Courier, monospace;
  --logotype: "Michroma", "Eurostile", "Arial Black", sans-serif;
  color-scheme: dark;
}}
* {{ box-sizing: border-box }}
html {{ background: var(--vinyl) }}
body {{ margin: 0; color: var(--type); font: 16px/1.5 var(--typewriter);
  background: var(--vinyl) url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='120' height='120'><filter id='v'><feTurbulence type='fractalNoise' baseFrequency='1.4' numOctaves='3'/><feColorMatrix values='0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 .05 0'/></filter><rect width='100%' height='100%' filter='url(%23v)'/></svg>");
  padding-block: 28px 60px; padding-left: max(16px, env(safe-area-inset-left, 0px)); padding-right: max(16px, env(safe-area-inset-right, 0px)) }}
a {{ color: var(--link); text-decoration-thickness: 1px; text-underline-offset: 3px }}
a:hover {{ background: #efe9d2 }}
a:focus-visible, input:focus-visible {{ outline: 2px dashed var(--type); outline-offset: 3px }}
u {{ text-decoration-thickness: 1.5px; text-underline-offset: 4px }}

.binder {{ margin: 0 auto; display: grid; gap: 40px 34px; justify-items: center; justify-content: center;
  grid-template-columns: minmax(0, 8.5in) }}
.binder > .spine {{ grid-column: 1 / -1 }}
@media (min-width: 700px) {{ .binder {{ zoom: var(--z, 1); grid-template-columns: repeat(auto-fit, 8.5in) }} }}
.spine .by small {{ display: block; font-size: 14px; letter-spacing: .1em; text-transform: none; opacity: .8 }}
.spine .by a {{ color: inherit }}
.spine .by {{ color: var(--logo); text-transform: uppercase; text-align: center; letter-spacing: .14em; font-size: 20px; line-height: 1.9; margin: 0;
  writing-mode: vertical-rl; transform: rotate(180deg); margin-block: auto }}
/* the spine is one screen tall and is the measuring stick: it stands for an 11.5in binder, so --z scales every sheet below to match */
.spine {{ width: min(100%, 3.75in); height: 11.5in; padding: 22px; border-radius: 6px; display: flex; flex-direction: column;
  justify-content: flex-start; align-items: center; gap: 26px;
  background: #1b1b1b; box-shadow: inset 0 0 0 3px #101010, inset 0 0 0 7px var(--welt), inset 0 0 0 9px #0d0d0d }}
.window {{ width: 100%; padding: 12px; border-radius: 4px; background: #0e0e0e;
  box-shadow: inset 0 0 0 2px #2c2c2c, inset 0 6px 14px rgba(0,0,0,.8) }}
.card {{ background: var(--card); color: var(--type); text-align: center; text-transform: uppercase; padding: 22px 12px;
  font-size: 15px; line-height: 1.35; display: grid; gap: 16px; box-shadow: inset 0 0 18px rgba(120,100,50,.25) }}
.card p {{ margin: 0 }}
.logo {{ width: 82%; color: var(--logo) }}
.logo svg, .mark svg {{ display: block; width: 100%; height: auto }}
.mark {{ width: min(60%, 260px); margin: 0 auto 1.6em; color: var(--type) }}
/* the names roll up like film credits (user, 2026-12-17: "that list should scroll"); a hover holds them; still for a
   reader who asks for less motion, then all in two columns */
.thanks-roll {{ height: 12em; overflow: hidden; -webkit-mask-image: linear-gradient(transparent, #000 15%, #000 85%, transparent); mask-image: linear-gradient(transparent, #000 15%, #000 85%, transparent) }}
.thanks {{ list-style: none; margin: 0; padding: 0; text-align: center; animation: thanks-roll 60s linear infinite }}
.thanks-roll:hover .thanks {{ animation-play-state: paused }}
.thanks li {{ padding: 0.15em 0 }}
@keyframes thanks-roll {{ to {{ transform: translateY(-100%) }} }}
@media (prefers-reduced-motion: reduce) {{
  .thanks-roll {{ height: auto; -webkit-mask-image: none; mask-image: none }}
  .thanks {{ animation: none; columns: 2 16ch; column-gap: 2em; text-align: left }}
  .thanks[aria-hidden] {{ display: none }}
}}

.page {{ position: relative; width: 100%; max-width: 8.5in; background: var(--paper); color-scheme: light;
  padding: clamp(28px, 7vw, 76px) clamp(20px, 8vw, 84px) 64px clamp(34px, 10vw, 104px);
  box-shadow: 0 1px 0 #d8d4c6, 0 18px 40px rgba(0,0,0,.55); overflow: hidden }}
.page {{ min-height: calc(min(100vw - 32px, 8.5in) * 11 / 8.5) }}
/* standard letter 3-hole punch: 5/16in holes, centres 1/2in from the edge, 4 1/4in apart at 1 1/4, 5 1/2 and 9 3/4in down */
.page::before {{ content: ""; position: absolute; left: .25in; top: 0; width: .5in; height: 11in;
  background: radial-gradient(circle at 50% 1.25in, var(--vinyl) .15625in, rgba(0,0,0,.18) .17in, transparent .19in),
              radial-gradient(circle at 50% 5.5in, var(--vinyl) .15625in, rgba(0,0,0,.18) .17in, transparent .19in),
              radial-gradient(circle at 50% 9.75in, var(--vinyl) .15625in, rgba(0,0,0,.18) .17in, transparent .19in) }}
/* a sheet on the right of a two-page spread is punched on its right edge: the binder's rings are on that side */
.page.right {{ padding-left: clamp(20px, 8vw, 84px); padding-right: clamp(34px, 10vw, 104px) }}
.page.right::before {{ left: auto; right: .25in }}
/* a module's front panel, drawn as a CAD line drawing in the margin beside its row (the simulator's panel layouts) */
.sheet .fp {{ position: absolute; left: .78in; width: .6in; top: 1.2in; height: auto; overflow: visible; transition: top .25s ease; pointer-events: none }}
.page.right .fp {{ left: .2in }}
.fp .ln {{ fill: none; stroke: var(--type); stroke-width: 1.1 }} .fp .fi {{ fill: var(--type) }}
.fp text {{ fill: var(--type); font-family: Arial, sans-serif; font-weight: 700; text-anchor: middle }}
@media (min-width: 700px) {{ .page.sheet:not(.right) {{ padding-left: 1.5in }} .page.sheet.right {{ padding-left: .95in }} }}
@media (max-width: 699px) {{ .sheet .fp {{ display: none }} }}
.folio {{ position: absolute; left: 0; right: 0; bottom: 22px; text-align: center }}
.page h1, .page h2, .page h3 {{ font: inherit; margin: 0 }}

.cover {{ min-height: min(11in, 130vw); display: flex; flex-direction: column; justify-content: space-between; align-items: center; text-align: center }}
.cover h1 {{ margin-top: 22%; text-transform: uppercase; line-height: 2.2 }}
.address {{ text-align: left; display: grid; gap: 1.2em }}
.address p {{ margin: 0; white-space: pre }}
.by {{ text-align: center }}

.title {{ text-align: center; text-transform: uppercase; margin-bottom: 2.4em !important }}
.sect {{ margin: 2em 0 1em !important }}
.contents {{ list-style: none; margin: 0; padding: 0; display: grid; gap: .25em }}
.contents li {{ display: grid; grid-template-columns: 3.5em 1fr }}
.contents .desc {{ display: block; color: var(--faint) }}
.stamp {{ display: inline-block; margin-left: .6em; color: var(--stamp); border: 2px solid; padding: 0 .4em; text-transform: uppercase;
  font-size: 12px; font-weight: 700; letter-spacing: .08em; transform: rotate(-3deg); opacity: .85 }}
.para {{ max-width: 60ch; margin: 0 0 1em }}
.facts {{ display: grid; grid-template-columns: max-content 1fr; gap: .2em 2em; margin: 0 }}
.facts dt {{ margin: 0 }} .facts dd {{ margin: 0 }}

.find {{ display: flex; flex-wrap: wrap; gap: .4em 1em; align-items: baseline; margin-bottom: 1.6em }}
#q {{ font: inherit; color: var(--type); background: transparent; border: 0; border-bottom: 1.5px solid var(--rule);
  padding: 0 4px; width: 20ch; max-width: 100% }}
#count {{ color: var(--faint) }}
#hits {{ flex-basis: 100%; list-style: none; margin: .4em 0 0; padding: 0; border-left: 1.5px solid var(--type); padding-left: 1em }}
#hits li {{ display: grid; grid-template-columns: 9ch minmax(0, 1fr) auto; gap: 0 1.2ch; line-height: 1.7 }}
#hits .pg {{ color: var(--faint) }}
.row.flash {{ animation: flash 2.4s ease-out }}
@keyframes flash {{ 0%, 30% {{ background: #f3e7a6 }} 100% {{ background: transparent }} }}
.cat {{ margin-bottom: 2em; break-inside: avoid }}
.leaders {{ list-style: none; margin: 0 0 1.6em; padding: 0 }}
.leaders .grp {{ margin: 1.2em 0 .3em; text-transform: uppercase; text-decoration: underline; text-underline-offset: 4px }}
.lead {{ display: flex; align-items: baseline; gap: 1ch }}
.lead.head {{ color: var(--faint) }}
.lead a {{ white-space: nowrap }}
.lead .dots {{ flex: 1; border-bottom: 2px dotted var(--faint); transform: translateY(-4px); min-width: 2ch }}
.lead .cnt {{ width: 6ch; text-align: right }}
.lead .pg {{ width: 4ch; text-align: right }}
.lead.none {{ opacity: .35 }}
.cont {{ text-align: center; margin: 1.4em 0 0 }}
.back {{ position: absolute; left: clamp(34px, 10vw, 104px); bottom: 22px }}
.window {{ display: block; text-decoration: none; color: inherit }}
.letterhead {{ color: inherit; text-decoration: none }} .letterhead:hover {{ background: transparent }} .letterhead:hover p {{ text-decoration: underline }}
.letterhead {{ display: flex; gap: 14px; align-items: center; margin-bottom: 1.6em; font-size: 14px; line-height: 1.35 }}
.letterhead .mark {{ width: 70px; flex: none }}
.letterhead small {{ color: var(--faint) }}
.menu .contents li {{ grid-template-columns: 3em 1fr }}
.menu .leaders {{ columns: 2 18ch; column-gap: 3ch }}
.menu .leaders li {{ break-inside: avoid }}
.menu .lead .cnt {{ display: none }}
/* typed: every character sits on the baseline and margin; only the ink density varies (script below) */
.page {{ text-shadow: 0 0 .45px rgba(28,28,28,.55) }}
.tw {{ opacity: var(--ink, 1) }}
.tw.hard {{ text-shadow: .35px 0 0 rgba(28,28,28,.8), 0 0 .5px rgba(28,28,28,.6) }}
@media print {{ .page {{ break-after: page; box-shadow: none; transform: none }} }}
.cat h3 {{ display: flex; justify-content: space-between; text-transform: uppercase; margin-bottom: .5em }}
.cat h3 span {{ color: var(--faint) }}
.tab {{ list-style: none; margin: 0; padding: 0 }}
.row {{ display: grid; grid-template-columns: 12ch minmax(0, 1fr) 11ch 8ch; gap: 0 1.2ch; font-variant-numeric: tabular-nums; align-items: baseline }}
.row .nm {{ min-width: 0 }}
.row .ti {{ grid-column: 2 / -1; font-weight: 700 }}   /* line 1: the name (and its PDF) across the row, only wrapping when it must */
.row .ti {{ text-decoration: underline; text-decoration-thickness: 1.5px; text-underline-offset: 3px }} .row .ti .pdf {{ margin-left: .6em }}
.row .ti + .nm {{ grid-column: 2 }}   /* line 2: parts, then context and year */
.row .pdf {{ font-weight: 700; letter-spacing: .04em }}
.row .ctx {{ font-size: 12.5px; line-height: 1.35 }}
.row .subs {{ display: block; font-size: 12.5px; line-height: 1.35; color: var(--faint); margin: 1px 0 3px }}
.row .subs a {{ color: inherit }}
.row.head {{ color: var(--faint) }}
.row.head span {{ text-decoration: underline; text-underline-offset: 3px }}
.legend {{ color: var(--faint); margin-top: 2.4em }}

/* photocopy toner and the scanner bar, once per page, as it comes into view */
.toner, .scan {{ position: absolute; pointer-events: none }}
.toner {{ inset: 0; opacity: .09;
  background-image: url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='200' height='200'><filter id='n'><feTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='2'/><feColorMatrix values='0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.4 .62'/></filter><rect width='100%' height='100%' filter='url(%23n)'/></svg>") }}
.scan {{ left: 0; right: 0; height: 120px; top: -130px;
  background: linear-gradient(to bottom, transparent, rgba(150,210,255,.18) 75%, rgba(225,245,255,.6) 94%, transparent) }}
@media (prefers-reduced-motion: no-preference) {{
  .page.scanned .toner {{ animation: toner 2.2s ease-out both }}   /* "scanned": the sheet came into view (wbs_scan.js) */
  .page.scanned .scan {{ animation: scan 1.6s .5s ease-in both }}
  .page:nth-of-type(2) .toner {{ animation-delay: .5s }} .page:nth-of-type(2) .scan {{ animation-delay: 1s }}
  .page:nth-of-type(3) .toner {{ animation-delay: 1s }}  .page:nth-of-type(3) .scan {{ animation-delay: 1.5s }}
}}
@keyframes toner {{ 0% {{ opacity: 0 }} 35% {{ opacity: .38 }} 100% {{ opacity: .09 }} }}
@keyframes scan {{ to {{ top: 100% }} }}
@media (max-width: 560px) {{
  .page::before {{ display: none }}
  .row {{ grid-template-columns: 8ch minmax(0, 1fr) 8ch; font-size: 14px }}
  .row > span:nth-child(3), .row > span:nth-child(5), .row > span:nth-child(6) {{ display: none }}
  .contents li {{ grid-template-columns: 2.5em 1fr }}
}}
</style>
</head>
<body>
<div class="binder">
  <div class="spine" aria-label="Binder spine">
    <div class="logo" role="img" aria-label="Ward-Beck Systems">{LOGO}</div>
    <a class="window" href="#p1" title="Open the index"><div class="card">
      <p>WBSps.ca</p>
      <p>Archive<br>Index</p>
      <p>Modules · Consoles<br>Parts · Drawings</p>
      <p>Volume<br>2026</p>
    </div></a>
    <p class="by">An archive by Anthony Peter Kuzub
      <small><a href="https://wbsps.ca">WBSps.ca</a></small></p>
  </div>

  <article class="page menu" id="p1">
    <div class="toner" aria-hidden="true"></div><div class="scan" aria-hidden="true"></div>
    {LETTERHEAD}
    <h2 class="title"><u>Index</u></h2>
    {FIND}
    <h3 class="sect"><u>Contents:</u></h3>
    <ol class="contents">{contents}</ol>
    <h3 class="sect"><u>Sheets:</u></h3>
    {sheet_index}
    {LEGEND}
    <div class="folio">- 1 -</div>
  </article>

  <article class="page" id="p2">
    {LETTERHEAD}
    <div class="toner" aria-hidden="true"></div><div class="scan" aria-hidden="true"></div>
    <h2 class="title"><u>WBSps.ca&nbsp;&nbsp;Archive&nbsp;&nbsp;Index</u></h2>
    <h3 class="sect"><u>General Description:</u></h3>
    <p class="para">{e(ix.extra['description'], quote=False)}</p>
    <h3 class="sect"><u>Archive Data:</u></h3>
    <dl class="facts">
      <dt>Models:</dt><dd>{n_models} in {len(ix.categories)} categories</dd>
      <dt>Files:</dt><dd>{ix.files:,}</dd>
      <dt>Issued:</dt><dd>{issued} by make_index.py</dd>
    </dl>
    {THANKS}
    <a class="back" href="#p1">&larr; Index</a>
    <div class="folio">- 2 -</div>
  </article>

  {listing_pages}
</div>
<script src="_catalog/wbs_panel.js"></script>
<script>
// scale the binder so the spine (11.5in) fills one screen; on phones the sheets stay fluid
function fit() {{
  const wide = innerWidth >= 700;
  const z = wide ? Math.min((innerHeight - 88) / (11.5 * 96), (innerWidth - 32) / (8.5 * 96)) : 1;
  document.documentElement.style.setProperty('--z', Math.max(.4, z).toFixed(4));
}}
fit(); addEventListener('resize', fit);
const q = document.getElementById('q'), count = document.getElementById('count');
q.addEventListener('input', () => {{
  const term = q.value.trim().toLowerCase();
  let shown = 0;
  // the sections only (each row carries data-cat too: counting a row as a section hid every match)
  document.querySelectorAll('[data-cat]:not(.row)').forEach(sec => {{
    let n = 0;
    sec.querySelectorAll('.row[data-code]').forEach(r => {{
      const hit = !term || r.dataset.code.includes(term);
      r.hidden = !hit; n += hit;
    }});
    sec.hidden = n === 0; shown += n;
    const sheet = sec.closest('.sheet');
    if (sheet) sheet.hidden = n === 0;
  }});
  document.querySelectorAll('[data-cat-link]').forEach(li => {{
    const name = li.dataset.catLink;
    const any = [...document.querySelectorAll('.sheet')].some(p => !p.hidden && p.querySelector('h3 u').textContent === name.replace(/-(?!x\\b)/g, ' '));
    li.classList.toggle('none', !!term && !any);
  }});
  count.textContent = term ? shown + (shown === 1 ? ' match' : ' matches') + (shown ? ' — press Enter to go to the first' : '') : '';
  // the matches as an index of their own: model, name, sheet — each one takes you there
  const rows = term ? [...document.querySelectorAll('.row[data-code]:not([hidden])')].filter(r => r.closest('.sheet')) : [];
  hits.hidden = !rows.length;
  hits.innerHTML = rows.slice(0, 15).map((r, i) => {{
    const page = r.closest('.page'), code = r.querySelector('a').textContent;
    const nm = (r.querySelector('.ti')?.textContent || '').trim();
    return `<li><a href="#${{page.id}}" data-i="${{i}}">${{code}}</a><span>${{nm}}</span><span class="pg">page ${{page.id.slice(1)}}</span></li>`;
  }}).join('') + (rows.length > 15 ? `<li><span></span><span class="pg">…and ${{rows.length - 15}} more on the sheets below</span><span></span></li>` : '');
  hitRows = rows;
}});
let hitRows = [];
const hits = document.getElementById('hits');
function goTo(r) {{
  if (!r) return;
  r.scrollIntoView({{ behavior: 'smooth', block: 'center' }});
  r.classList.remove('flash'); void r.offsetWidth; r.classList.add('flash');
  history.replaceState(null, '', '#' + r.closest('.page').id);
}}
hits.addEventListener('click', ev => {{
  const a = ev.target.closest('a[data-i]');
  if (!a) return;
  ev.preventDefault();
  goTo(hitRows[+a.dataset.i]);
}});
q.addEventListener('keydown', ev => {{ if (ev.key === 'Enter') {{ ev.preventDefault(); goTo(hitRows[0]); }} }});
// Spreads: a sheet that does not sit in the left-hand column is a right-hand page (holes on its right edge).
(() => {{
  const pages = [...document.querySelectorAll('.page')];
  const mark = () => {{
    pages.forEach(p => p.classList.remove('right'));
    const left = Math.min(...pages.map(p => p.getBoundingClientRect().left));
    pages.forEach(p => p.classList.toggle('right', p.getBoundingClientRect().left > left + 20));
  }};
  mark();
  addEventListener('resize', mark);
}})();
// The spine is the cover: show it once. A reader who has already seen it opens on the first spread, pages 1/2.
try {{
  if (!location.hash && localStorage.getItem('wbs-seen-spine')) document.getElementById('p1').scrollIntoView();
  localStorage.setItem('wbs-seen-spine', '1');
}} catch (err) {{}}
// Front panels in the margin, beside the row the reader is on (drawn by _catalog/wbs_panel.js, wbsPanel)
(() => {{
  const draw = window.wbsPanel;
  if (!draw) return;
  document.querySelectorAll('.page.sheet').forEach(page => {{
    const svg = page.querySelector('.fp'), rows = [...page.querySelectorAll('.row[data-m]')];
    if (!svg || !rows.length) return;
    const show = r => {{
      if (svg.dataset.m !== r.dataset.m) {{
        if (r.dataset.tr) {{   // the traced CAD of its own front-panel drawing, when there is one
          const w = +r.dataset.trw, h = +r.dataset.trh;
          svg.setAttribute('viewBox', `0 0 ${{w}} ${{h}}`);
          svg.innerHTML = `<image href="${{r.dataset.tr}}" width="${{w}}" height="${{h}}"/>`;
        }} else draw(svg, r.dataset);
        svg.dataset.m = r.dataset.m;
      }}
      const pr = page.getBoundingClientRect(), rr = r.getBoundingClientRect(), z = pr.height / page.offsetHeight || 1;
      const h = svg.getBoundingClientRect().height / z;
      svg.style.top = Math.max(24, Math.min(page.offsetHeight - h - 40, (rr.top - pr.top) / z - 6)) + 'px';
    }};
    show(rows[0]);
    page.addEventListener('mouseover', e => {{ const r = e.target.closest('.row[data-m]'); if (r) show(r); }});
    page.addEventListener('focusin', e => {{ const r = e.target.closest('.row[data-m]'); if (r) show(r); }});
  }});
}})();

// Typewriter: each character gets a repeatable ink density and the odd hard strike; position is never altered,
// so the type stays straight and aligned. Seeded from position and character, so it never shimmers.
(() => {{
  const rnd = n => {{ n = Math.imul(n ^ (n >>> 15), 2246822507); n = Math.imul(n ^ (n >>> 13), 3266489909); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; }};
  let seq = 0;
  document.querySelectorAll('.page').forEach(page => {{
    const walker = document.createTreeWalker(page, NodeFilter.SHOW_TEXT, {{
      acceptNode: t => t.parentElement.closest('script, style, input, .toner, .scan') || !t.textContent.trim()
        ? NodeFilter.FILTER_REJECT : NodeFilter.FILTER_ACCEPT }});
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    nodes.forEach(t => {{
      const frag = document.createDocumentFragment();
      for (const ch of t.textContent) {{
        if (ch.trim() === '') {{ frag.appendChild(document.createTextNode(ch)); continue; }}
        const r2 = rnd(++seq * 17 + ch.charCodeAt(0)), r3 = rnd(seq * 13 + 3);
        const sp = document.createElement('span');
        sp.className = 'tw' + (r3 > .965 ? ' hard' : '');
        sp.style.setProperty('--ink', (.8 + r2 * .2).toFixed(2));
        sp.textContent = ch;
        frag.appendChild(sp);
      }}
      t.replaceWith(frag);
    }});
  }});
}})();
</script>
<script src="_catalog/wbs_scan.js"></script>
</body>
</html>
'''


def chrome(page):
    """The skin link, the binder family and the page script's version stamp, as tools/pipeline/page_chrome.py writes
    them (its own functions, so the two never disagree)."""
    sys.path.insert(0, os.path.join(TOOLS, 'pipeline'))
    import page_chrome
    src = os.path.join(TOOLS, 'pipeline')
    return page_chrome.chrome(page, '', page_chrome.sha8(os.path.join(src, 'wbs_scan.js')),
                              page_chrome.sha8(os.path.join(src, 'wbs_skin.css')), False)


ISSUED = re.compile(r'<dt>Issued:</dt><dd>(.*?) by make_index\.py</dd>')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('--out', default=OUT, help='the page to write (default: index.html at the site root)')
    ap.add_argument('--dry-run', action='store_true', help='build the page and report its counts, write nothing')
    ap.add_argument('--check', action='store_true', help='write nothing; exit 1 when the page differs from what this would write')
    args = ap.parse_args()

    with open(EXTRA, encoding='utf-8') as f:
        ix = Index(json.load(f))
    old = open(args.out, encoding='utf-8').read() if os.path.exists(args.out) else ''
    m = ISSUED.search(old)
    today = datetime.date.today()
    same = m and chrome(render(ix, m.group(1))) == old   # unchanged but for the day: keep the day it was issued
    page = old if same else chrome(render(ix, f'{today:%B} {today.day}, {today.year}'))

    n_models = sum(len(c['models']) for c in ix.categories)
    print(f'{n_models} models in {len(ix.categories)} categories, {len(ix.sheets()) + FIRST - 1} pages, {ix.files:,} files'
          + (f'; {len(ix.skipped)} database models with no repo left out ({", ".join(sorted(ix.skipped, key=natkey))})' if ix.skipped else ''))
    if args.check:
        print(f'{args.out}: {"up to date" if same else "differs from what make_index.py writes"}')
        sys.exit(0 if same else 1)
    if same:
        print(f'{args.out}: unchanged')
    elif args.dry_run:
        print(f'would write {args.out} ({len(page):,} characters)')
    else:
        with open(args.out, 'w', encoding='utf-8') as f:
            f.write(page)
        print(f'wrote {args.out}')


if __name__ == '__main__':
    main()
