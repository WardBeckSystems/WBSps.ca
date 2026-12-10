#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Publish Ward-Beck's own internal parts: the WBS 10-0XX potentiometers, the Elma knobs and caps, the switch caps.

The data, _catalog/internal_parts.json, was gathered from every parts list, schematic, standard-parts drawing, the
1995 item master and the 2015 ERP, label and vintage-stock lists in the archive. From it this writes the "Internal
parts" section of PARTS.md and PARTS.html (between <!-- internal-parts --> markers, plus a contents line); the
potentiometers' own wiki sheet PAGES/Potentiometers.md, rendered to .html and to WBS-10SeriesPotentiometers.htm with
the site's renderer (tools/pipeline/make_html.py) and the chrome copied from PAGES/Transformers.html; the register
PAGES/Register-Potentiometers-10-0XX.md/.html and its line on PAGES/Registers; the Potentiometers repo clone (a folder
per number with its README, the 10-014 and 10-015 drawings copied in); and the links that name the sheet on index.html,
Home.md and Home.html. Elma numbers seen only in parts lists are spelled out from the number. Nothing is guessed: a
blank taper means no source prints one. render_wiki() is also used by tools/split_parts.py.

Reads:   _catalog/internal_parts.json; PARTS.md, PARTS.html; PAGES/Transformers.html (the chrome); index.html, Home.*,
         PAGES/Registers.*; the repo list (wbs_home.repos()) for module links; the drawings in the PHOTOS and
         MODULES.INPUT-PRE-AMPS.M470-Input-Module clones
Writes:  PARTS.md, PARTS.html (the section); PAGES/Potentiometers.md/.html; WBS-10SeriesPotentiometers.htm;
         PAGES/Register-Potentiometers-10-0XX.md/.html; PAGES/Registers.md/.html; index.html, Home.md, Home.html
         (a link, once); the Potentiometers clone (wbs_home.repo_dir('Potentiometers')): README.md, <pn>/README.md,
         drawings and their notes
Status:  active (render_wiki is a library: imported by tools/split_parts.py)
Rerun:   safe: every section and file is replaced between its markers or rewritten whole; links are added only once
Needs:   standard library only (imports tools/pipeline/make_html.py, which needs its own packages)

Usage:
    python3 tools/internal_parts.py --help
    python3 tools/internal_parts.py               # rewrite every page, sheet, register and the Potentiometers clone

Tutorial:
    1. Change the data, not the pages: edit _catalog/internal_parts.json (potentiometers, knobs, knob_caps,
       switch_caps, pot_numbers_unused, pot_misreads), each fact from a source in the archive.
    2. Run it again after anything rebuilds PARTS.md / PARTS.html (the pipeline), or the section is gone.
    3. Look at PARTS.html#internal-parts, PAGES/Potentiometers.html and the register in a browser.
    4. `git -C <Potentiometers clone> status`: commit and push the clone, then commit the WBSps.ca pages and the
       gitlink with explicit paths.

Related: tools/split_parts.py, tools/pipeline/make_parts.py, tools/pipeline/make_html.py, tools/wbs_home.py
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'internal_parts.json')
GH = 'https://github.com/WardBeckSystems/'
START, END = '<!-- internal-parts -->', '<!-- /internal-parts -->'

# Elma numbering, read off the catalogue rows that spell it out (knob 02T-SHCF, cap 040-SLCF)
KNOB_TYPE = {'0': 'no line', '1': 'with line', '3': 'wing and line'}
KNOB_SIZE = {'1': '9mm', '2': '10mm', '3': '14.5mm'}
SHAFT = {'2': '1/8"', '5': '1/4"'}
CAP_SIZE = {'1': '7mm (for 10mm knob)', '3': '10mm (for 14.5mm knob)'}
CAP_LINE = {'0': 'no line', '6': 'with line'}
COLOUR = {'1': 'grey', '2': 'black', '3': 'red', '5': 'yellow', '6': 'green'}
FINISH = {'0': 'glossy', '5': 'matte'}


def decode(pn):
    """A description spelled out from the Elma number, for numbers only seen in parts lists."""
    m = re.match(r'02(\d)-(\d)(\d)(\d)(\d)$', pn)
    if m:
        t, s, h, c, f = m.groups()
        return ', '.join(x for x in [
            f'knob {KNOB_SIZE.get(s, "size code " + s)}', f'{SHAFT.get(h, "shaft code " + h)} shaft',
            COLOUR.get(c, 'colour code ' + c), FINISH.get(f, ''), KNOB_TYPE.get(t, '')] if x)
    m = re.match(r'040-(\d)(\d)(\d)(\d)$', pn)
    if m:
        s, l, c, f = m.groups()
        return ', '.join(x for x in [
            f'cap {CAP_SIZE.get(s, "size code " + s)}', COLOUR.get(c, 'colour code ' + c), FINISH.get(f, ''),
            CAP_LINE.get(l, 'line code ' + l)] if x)
    return ''


def module_links():
    """module code → its repo on GitHub."""
    out = {}
    for name in wbs_home.repos():
        m = re.match(r'(?:MODULES|SUBASSEMBLY|CONSOLE)\.(?:[A-Z-]+\.)?([A-Z]*\d[\w]*?)(?:-|$)', name)
        if m:
            out.setdefault(m.group(1), name)
    return out


def used(entries, links, fmt):
    parts = []
    for u in entries:
        mod = u['module'] if isinstance(u, dict) else u
        refs = ' ' + ', '.join(u['refs']) if isinstance(u, dict) and u.get('refs') else ''
        if mod in ('PHOTOS', 'DOCUMENTS', 'Engineering'):
            continue                                    # the drawing or document itself, not a user of the part
        code = re.sub(r'^.*/', '', mod)
        m = re.match(r'([A-Z]*\d[A-Z0-9]*)-', code)     # a repo name → its module code
        code = m.group(1) if m else code
        repo = links.get(code)
        parts.append(fmt(code, repo, refs))
    return parts


def build(data):
    links = module_links()
    md_link = lambda c, r, refs: (f'[{c}]({GH}{r})' if r else c) + refs
    ht_link = lambda c, r, refs: (f'<a href="{GH}{r}">{html.escape(c)}</a>' if r else html.escape(c)) + html.escape(refs)
    pots = data['potentiometers']
    intro = ('Parts Ward-Beck numbered and stocked for itself. Gathered from every parts list, schematic and drawing in '
             'the archive. A blank taper means no source prints one: it is not guessed.')
    sec = [('Potentiometers (WBS 10-0XX)',
            f'{len(pots)} custom potentiometers, many stacked: duals, quads, concentric pairs, and three-section '
            'frequency + Q controls. Makers: Allen-Bradley (A/B) to 1988, then Clarostat, with Bourns, Philips, Piher and '
            'TOCOS on some.',
            ['Part', 'Value', 'Taper', 'Build', 'Maker', 'Used in', 'Notes'],
            [[p['pn'] + (' · drawing' if p.get('drawing') else ''), ' + '.join(p.get('values') or []),
              p.get('taper') or '', (p.get('build') or '') + (', switch' if p.get('switch') and 'switch' not in (p.get('build') or '') else '')
              + (', centre detent' if p.get('detent') and 'detent' not in (p.get('build') or '') else ''),
              p.get('maker') or '', p.get('used_in') or [], p.get('notes') or '', p] for p in pots])]
    for key, title, blurb in [('knobs', 'Elma knobs', 'Collet knobs. 02T-SHCF: T = line (0 none, 1 line, 3 wing and line), '
                               'S = size, H = shaft, C = colour, F = finish (0 glossy, 5 matte).'),
                              ('knob_caps', 'Elma knob caps', 'Caps for the knobs. 040-SLCF: S = size, L = line (0 none, 6 line), '
                               'C = colour (1 grey, 2 black, 3 red, 5 yellow, 6 green), F = finish (0 glossy, 5 matte).'),
                              ('switch_caps', 'Switch caps', 'Caps, buttons and lenses for the push switches.')]:
        rows = []
        for r in data[key]:
            d = r.get('description') or ''
            dec = '' if d else decode(r['pn'])
            rows.append([r['pn'], d or (dec + ' (decoded from the number)' if dec else ''), r.get('maker', ''),
                         r.get('status', ''), r.get('used_in') or [], r.get('source', '') or ('parts lists' if r.get('used_in') else ''), r])
        sec.append((title, blurb, ['Part', 'Description', 'Maker', 'Status', 'Used in', 'Source'], rows))

    # markdown
    md = [START, '## Internal parts', '', intro, '']
    for title, blurb, head, rows in sec:
        if title.startswith('Potentiometers'):   # the table is on its own sheet (never the same thing twice)
            md += [f'### {title}', '', blurb + ' Value, taper, build, maker and the modules each is in: '
                   '[WBS 10 Series Potentiometers](PAGES/Potentiometers.md).', '']
            continue
        md += [f'### {title}', '', blurb, '', '| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)]
        for row in rows:
            cells = []
            for i, c in enumerate(row[:-1]):
                if isinstance(c, list):
                    c = ', '.join(used(c, links, md_link))
                if i == 0 and row[-1].get('drawing'):
                    c = f"{row[-1]['pn']} ([drawing]({GH}PHOTOS/blob/main/{row[-1]['drawing'].split('/', 1)[1].replace(' ', '%20')}))"
                cells.append(str(c).replace('|', '/').replace('\n', ' '))
            md.append('| ' + ' | '.join(cells) + ' |')
        md.append('')
    md += ['_Synthesized by `tools/internal_parts.py` from `_catalog/internal_parts.json`._', END]

    # html
    h = [START, '<h2 id="internal-parts">Internal parts</h2>', f'<p>{html.escape(intro)}</p>']
    sec[0] = (sec[0][0], sec[0][1] + ' On their own sheet: WBS-10SeriesPotentiometers.htm.', *sec[0][2:])
    for title, blurb, head, rows in sec:
        if title.startswith('Potentiometers'):
            blurb = html.escape(blurb).replace('WBS-10SeriesPotentiometers.htm',
                                               '<a href="WBS-10SeriesPotentiometers.htm">WBS 10 Series Potentiometers</a>')
            h += [f'<h3 id="potentiometers-wbs-10-0xx">{html.escape(title)}</h3>',
                  f'<p>{blurb.replace(" On their own sheet: ", " Value, taper, build, maker and the modules each is in, on their own sheet: ")}</p>']
            continue
        else:
            h += [f'<h3 id="{re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")}">{html.escape(title)}</h3>', f'<p>{html.escape(blurb)}</p>',
              '<table>', '<thead>', '<tr>' + ''.join(f'<th>{html.escape(x)}</th>' for x in head) + '</tr>', '</thead>', '<tbody>']
        for row in rows:
            tds = []
            for i, c in enumerate(row[:-1]):
                if isinstance(c, list):
                    v = ', '.join(used(c, links, ht_link))
                elif i == 0 and row[-1].get('drawing'):
                    v = (f"{html.escape(row[-1]['pn'])} <a href=\"{GH}PHOTOS/blob/main/"
                         f"{html.escape(row[-1]['drawing'].split('/', 1)[1].replace(' ', '%20'))}\">drawing</a>")
                else:
                    v = html.escape(str(c))
                tds.append(f'<td>{v}</td>')
            h.append('<tr>' + ''.join(tds) + '</tr>')
        h += ['</tbody>', '</table>']
    h += ['<p><small>Synthesized by <code>tools/internal_parts.py</code> from <code>_catalog/internal_parts.json</code>.</small></p>', END]
    return '\n'.join(md), '\n'.join(h)


def place(text, block, before, toc_old, toc_new):
    if START in text:
        text = re.sub(re.escape(START) + '.*?' + re.escape(END), lambda m: block, text, flags=re.S)
    else:
        i = text.index(before)
        text = text[:i] + block + '\n' + text[i:]
    if toc_new not in text:
        text = text.replace(toc_old, toc_new + '\n' + toc_old, 1)
    return text


POT_PAGE = 'WBS-10SeriesPotentiometers.htm'
POT_REPO = 'Potentiometers'            # WardBeckSystems/Potentiometers: a folder per number, like Transformers
# the WBS STANDARD PARTS drawings (≤1 MB copies): (the repo that holds it, its path in the repo)
DRAWINGS = {'10-014': ('MODULES.INPUT-PRE-AMPS.M470-Input-Module',
                       'PHOTOS/1988 - WBS 10-014 - WBS STANDARD PARTS POTENTIOMETER SINGLE 7K5 OHM RZ (B) TAPER - DRN GEB.jpg'),
            '10-015': ('PHOTOS', 'Drawings/1988 - WBS 10-015 - DRN GEB - ISS 4.jpg')}


def drawing_file(pn):
    """The drawing of part pn in its repo clone (wbs_home finds the clone wherever it is nested)."""
    repo, path = DRAWINGS[pn]
    return os.path.join(wbs_home.repo_dir(repo), path)
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'


def is_described(p):
    return bool(p.get('values') or p.get('used_in'))


def headline(p):
    """'quad 1K', 'single 7K5 linear (B / RZ)' …"""
    b = (p.get('build') or '').split('(')[0].split(',')[0].strip()
    return ' '.join(x for x in [b, ' + '.join(p.get('values') or []), p.get('taper') or ''] if x)


def site_module(code):
    return f'PAGES/{code}.html' if os.path.exists(os.path.join(ROOT, 'WBSps.ca', 'PAGES', code + '.html')) else None


def pot_repo(data, links):
    """Write the Potentiometers repo clone: <pn>/README.md (+ drawing and its note) and the top README."""
    out = wbs_home.repo_dir(POT_REPO)
    os.makedirs(out, exist_ok=True)
    q = lambda s: s.replace(' ', '%20').replace('(', '%28').replace(')', '%29')
    def mod_md(u):
        code = re.sub(r'^.*/', '', u['module']); m = re.match(r'([A-Z]*\d[A-Z0-9]*)-', code); code = m.group(1) if m else code
        if code in ('PHOTOS', 'DOCUMENTS', 'Engineering'):
            return None
        pg = site_module(code)
        url = SITE + pg if pg else (GH + links[code] if code in links else None)
        return (f'[{code}]({url})' if url else code) + (' ' + ', '.join(u['refs']) if u.get('refs') else '')
    top = ['# Potentiometers', '',
           "Ward-Beck Systems' own potentiometers, the WBS 10-0XX part numbers: value, taper, build, maker and the "
           'modules each is used in (with their reference designators). One folder per number. A blank taper means no '
           'source prints one.', '', f'On the site: [WBS 10 Series Potentiometers]({SITE}{POT_PAGE}).', '',
           '| Part | Value | Taper | Build | Maker | Used in |', '|---|---|---|---|---|---|']
    for p in data['potentiometers']:
        if not is_described(p):
            continue
        d = os.path.join(out, p['pn']); os.makedirs(d, exist_ok=True)
        uses = [x for x in (mod_md(u) for u in p.get('used_in') or []) if x]
        L = [f"# WBS {p['pn']} · {headline(p)} potentiometer", '',
             f"Ward-Beck Systems part WBS {p['pn']}.", '',
             '| | |', '|---|---|',
             f"| Value | {' + '.join(p.get('values') or []) or '—'} |", f"| Taper | {p.get('taper') or 'not printed in any source'} |",
             f"| Build | {p.get('build') or '—'}{', with switch' if p.get('switch') and 'switch' not in (p.get('build') or '') else ''}"
             f"{', centre detent' if p.get('detent') and 'detent' not in (p.get('build') or '') else ''} |",
             f"| Maker | {p.get('maker') or '—'} |", '']
        if p.get('notes'):
            L += [p['notes'], '']
        if uses:
            L += ['## Used in', '', ' · '.join(uses), '']
        if p['pn'] in DRAWINGS:
            src = drawing_file(p['pn'])
            name = os.path.basename(src)
            shutil.copy2(src, os.path.join(d, name))
            if os.path.exists(src + '.md'):
                shutil.copy2(src + '.md', os.path.join(d, name + '.md'))
            L += ['## Drawing', '', f'![{name}]({q(name)})  ', f'[{name}]({q(name)}) · [note]({q(name)}.md)', '']
        if p.get('evidence'):
            L += ['## Sources', ''] + [f'- {e}' for e in p['evidence']] + ['']
        L += ['---', 'Synthesized by `tools/internal_parts.py` (WBSps.ca) from `_catalog/internal_parts.json`.', '',
              '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)', '']
        open(os.path.join(d, 'README.md'), 'w', encoding='utf-8').write('\n'.join(L))
        top.append(f"| [{p['pn']}]({p['pn']}/) | {' + '.join(p.get('values') or [])} | {p.get('taper') or ''} | "
                   f"{(p.get('build') or '').replace('|', '/')} | {p.get('maker') or ''} | "
                   + ', '.join(re.sub(r'\]\(.*?\)', ']', x).strip('[]').split(']')[0] for x in uses) + ' |')
    bare = [p['pn'] for p in data['potentiometers'] if not is_described(p)]
    top += ['', f"In the 1995 item master with no description (no folder): {', '.join(bare)}. "
            f"Never named anywhere: {', '.join(data['pot_numbers_unused'])}. "
            + ' '.join(f"{m['pn']} is an OCR misreading of {m['is']}." for m in data['pot_misreads']), '',
            'Knobs, knob caps and switch caps: [Internal parts](' + SITE + 'PARTS.html#internal-parts).', '',
            '---', 'Synthesized by `tools/internal_parts.py` (WBSps.ca) from `_catalog/internal_parts.json`.', '',
            'Part of the Ward-Beck Systems Preservation Society archive — https://WBSps.ca', '',
            '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)', '']
    open(os.path.join(out, 'README.md'), 'w', encoding='utf-8').write('\n'.join(top))
    return out


WIKI = os.path.join('PAGES', 'Potentiometers.md')


def wiki_md(data, links):
    """PAGES/Potentiometers.md: the wiki sheet, laid out like PAGES/Transformers.md (an entry per number)."""
    pots = data['potentiometers']
    stacked = sum(1 for p in pots if re.search(r'dual|quad|triple|3-section|stack|gang|concentric|4x', p.get('build') or '', re.I))
    def mod(u):
        code = re.sub(r'^.*/', '', u['module']); m = re.match(r'([A-Z]*\d[A-Z0-9]*)-', code); code = m.group(1) if m else code
        if code in ('PHOTOS', 'DOCUMENTS', 'Engineering'):
            return None
        url = (code + '.md') if os.path.exists(os.path.join(ROOT, 'WBSps.ca', 'PAGES', code + '.md')) else (GH + links[code] if code in links else None)
        return (f'[{code}]({url})' if url else code) + (' ' + ', '.join(u['refs']) if u.get('refs') else '')
    cell = lambda v: str(v or '').replace('|', '/')
    L = ['---', 'type: "index"', 'title: "WBS 10 Series Potentiometers"', 'tags: ["potentiometers", "parts"]', '---', '',
         '# WBS 10 Series Potentiometers', '',
         f"Ward-Beck's own potentiometers, part numbers **WBS 10-0XX**: {len(pots)} numbers, {stacked} of them stacked "
         '(duals, quads, concentric pairs, three-section frequency + Q controls). Rare parts, each specified for Ward-Beck, '
         'found across many modules\' parts lists. Makers: Allen-Bradley (A/B in the parts lists) until August 1988, then '
         'Clarostat, with Bourns, Philips, Piher and TOCOS on some.', '',
         'Every value, taper and build comes from a parts list, a schematic, a WBS STANDARD PARTS drawing, the 1995 item '
         'master or the 2015 ERP list. A blank taper means no source prints one: it is not guessed. One folder per number '
         f'in [WardBeckSystems/{POT_REPO}]({GH}{POT_REPO}). Knobs, knob caps and switch caps: '
         '[Internal parts](../PARTS.md#internal-parts). Also at [WBS-10SeriesPotentiometers.htm](../' + POT_PAGE + ').', '',
         '| Part | Value | Taper | Build | Maker |', '|---|---|---|---|---|']
    for p in pots:
        pn = f'[{p["pn"]}](#{p["pn"]})' if is_described(p) else p['pn']
        L.append(f'| {pn} | {cell(" + ".join(p.get("values") or []))} | {cell(p.get("taper"))} | {cell(p.get("build"))} | {cell(p.get("maker"))} |')
    L += ['', 'Never named anywhere: ' + ', '.join(data['pot_numbers_unused']) + '. '
          + ' '.join(f"{m['pn']} is an OCR misreading of {m['is']}." for m in data['pot_misreads']), '']
    for p in pots:
        if not is_described(p):
            continue
        facts = ' · '.join(x for x in [p.get('maker') or '', 'switch' if p.get('switch') else '',
                                       'centre detent' if p.get('detent') else '',
                                       f'[folder]({GH}{POT_REPO}/tree/main/{p["pn"]})'] if x)
        L += [f'<a id="{p["pn"]}"></a>', '', f'### {p["pn"]} — {headline(p)}', '', facts, '']
        uses = [x for x in (mod(u) for u in p.get('used_in') or []) if x]
        if uses:
            L += ['**Used in:** ' + ', '.join(uses), '']
        if p.get('notes'):
            L += [p['notes'], '']
        if p['pn'] in DRAWINGS:
            name = os.path.basename(DRAWINGS[p['pn']][1]).replace(' ', '%20').replace('(', '%28').replace(')', '%29')
            raw = f'https://raw.githubusercontent.com/WardBeckSystems/{POT_REPO}/main/{p["pn"]}/{name}'
            L += [f'[![WBS {p["pn"]}]({raw})]({raw})', '']
    L += ['_Synthesized by `tools/internal_parts.py` from `_catalog/internal_parts.json`._', '']
    open(os.path.join(ROOT, WIKI), 'w', encoding='utf-8').write('\n'.join(L))


REGISTER = os.path.join('PAGES', 'Register-Potentiometers-10-0XX.md')


def register_md(data, links):
    """PAGES/Register-Potentiometers-10-0XX.md: the register, laid out like the other part-number registers."""
    def mod(u):
        code = re.sub(r'^.*/', '', u['module']); m = re.match(r'([A-Z]*\d[A-Z0-9]*)-', code); code = m.group(1) if m else code
        if code in ('PHOTOS', 'DOCUMENTS', 'Engineering'):
            return None
        url = (code + '.md') if os.path.exists(os.path.join(ROOT, 'WBSps.ca', 'PAGES', code + '.md')) else (GH + links[code] if code in links else None)
        return f'[{code}]({url})' if url else code
    L = ['---', 'type: "register"', 'title: "Potentiometers (WBS 10-0XX)"', '---', '', '# Potentiometers (WBS 10-0XX)', '',
         '[← Registers](Registers.md) · [WBS 10 Series Potentiometers](Potentiometers.md)', '']
    for p in data['potentiometers']:
        L += [f'<a id="{p["pn"]}"></a>', '', f'### {p["pn"]} — {(headline(p) or "no description").upper()}', '']
        meta = []
        if p['pn'] in DRAWINGS:
            meta += ['[1988|21](Year-1988.md)', 'drawn GEB', '1 drawing']
        meta.append(p.get('maker') or '')
        L += [' · '.join(x for x in meta if x) or 'In the 1995 item master, no description.', '']
        uses = sorted({x for x in (mod(u) for u in p.get('used_in') or []) if x})
        if uses:
            L += ['Used in: ' + ', '.join(uses), '']
        if p['pn'] in DRAWINGS:
            name = os.path.basename(DRAWINGS[p['pn']][1])
            raw = f'https://raw.githubusercontent.com/WardBeckSystems/{POT_REPO}/main/{p["pn"]}/' + name.replace(' ', '%20').replace('(', '%28').replace(')', '%29')
            L += [f'[{name}]({raw})', '']
    L += ['_Synthesized by `tools/internal_parts.py` from `_catalog/internal_parts.json`._', '']
    open(os.path.join(ROOT, REGISTER), 'w', encoding='utf-8').write('\n'.join(L))
    return len(data['potentiometers']), sum(1 for p in data['potentiometers'] if any(mod(u) for u in p.get('used_in') or []))


def render_wiki(out_rel, md=None):
    """Render the sheet with the site's own wiki renderer (make_html.render), then the shared chrome as on every sheet."""
    sys.path.insert(0, os.path.join(ROOT, 'tools', 'pipeline'))
    argv, sys.argv = sys.argv, ['make_html', ROOT]
    try:
        import make_html
    finally:
        sys.argv = argv
    out = os.path.join(ROOT, out_rel)
    make_html.render(os.path.join(ROOT, md or WIKI), out)
    ref = open(os.path.join(ROOT, 'WBSps.ca', 'PAGES', 'Transformers.html'), encoding='utf-8').read()   # the chrome every sheet has now
    skin = re.search(r'<link rel="stylesheet" href="([^"]*_catalog/wbs_skin\.css[^"]*)" data-wbs-skin>', ref).group(1)
    scan = re.search(r'<script src="([^"]*_catalog/wbs_scan\.js[^"]*)"></script>', ref).group(1)
    up = '' if os.path.dirname(out_rel) == '' else '../'
    t = open(out, encoding='utf-8').read()
    t = re.sub(r'<script src="[^"]*_catalog/drive_lookup\.js"></script>', f'<script src="{up}_catalog/drive_lookup.js"></script>', t)
    if 'data-wbs-skin' not in t:
        t = t.replace('</head>', f'<link rel="stylesheet" href="{up}{skin.split("_catalog/", 1)[1].join(["_catalog/", ""])}" data-wbs-skin></head>', 1)
        t = re.sub(r'<html\b', '<html data-skin="wiki"', t, count=1)
    if 'wbs_scan.js' not in t:
        i = t.rindex('</body>'); t = t[:i] + f'<script src="{up}_catalog/{scan.split("_catalog/", 1)[1]}"></script>' + t[i:]
    open(out, 'w', encoding='utf-8').write(t)


def listings():
    """Name the sheet where the Transformers are named: the index contents (re-lettered) and the wiki home."""
    p = os.path.join(ROOT, 'WBSps.ca', 'index.html'); t = open(p, encoding='utf-8').read()
    if 'PAGES/Potentiometers.html' not in t:
        tr = re.search(r'<li><span class="ix">[a-z]\)</span><span class="it"><a href="PAGES/Transformers.html".*?</li>', t).group(0)
        li = ('<li><span class="ix">x)</span><span class="it"><a href="PAGES/Potentiometers.html" title="Ward-Beck&#x27;s own '
              'WBS 10-0XX potentiometers: value, taper, build (many stacked), maker and the modules each is in">Potentiometers</a></span></li>')
        t = t.replace(tr, tr + li, 1)
        a = t.rfind('<ol class="contents">', 0, t.index(li)); b = t.index('</ol>', a)
        n = iter('abcdefghijklmnopqrstuvwxyz')
        t = t[:a] + re.sub(r'<span class="ix">[a-z]\)</span>', lambda m: f'<span class="ix">{next(n)})</span>', t[a:b]) + t[b:]
        open(p, 'w', encoding='utf-8').write(t)
    for name, old, new in [('Home.md', '[Transformers](PAGES/Transformers.md)',
                            '- [WBS 10 Series Potentiometers](PAGES/Potentiometers.md) — Ward-Beck\'s own WBS 10-0XX potentiometers, many stacked, and the modules each is in'),
                           ('Home.html', '<a href="PAGES/Transformers.html">Transformers</a>',
                            '<li><a href="PAGES/Potentiometers.html">WBS 10 Series Potentiometers</a> — Ward-Beck\'s own WBS 10-0XX potentiometers, many stacked, and the modules each is in</li>')]:
        p = os.path.join(ROOT, name)
        if not os.path.exists(p):
            continue
        t = open(p, encoding='utf-8').read()
        if 'PAGES/Potentiometers' in t or old not in t:
            continue
        i = t.index(old); j = t.index('\n', i)
        t = t[:j + 1] + new + '\n' + t[j + 1:]
        open(p, 'w', encoding='utf-8').write(t)


def registers_listing(n, used_n):
    """The line on PAGES/Registers (.md and .html), in its alphabetical place, with the counts."""
    md_line = f'- [Potentiometers (WBS 10-0XX)](Register-Potentiometers-10-0XX.md) — {n} items, {used_n} with known parent modules'
    ht_line = (f'<li><a href="Register-Potentiometers-10-0XX.html">Potentiometers (WBS 10-0XX)</a> — {n} items, '
               f'{used_n} with known parent modules</li>')
    for name, line, pat in [('Registers.md', md_line, r'^- \[Potentiometers \(WBS 10-0XX\)\].*$'),
                            ('Registers.html', ht_line, r'<li><a href="Register-Potentiometers-10-0XX\.html">.*?</li>')]:
        p = os.path.join(ROOT, 'WBSps.ca', 'PAGES', name); t = open(p, encoding='utf-8').read()
        if re.search(pat, t, flags=re.M):
            t = re.sub(pat, lambda m: line, t, flags=re.M)
        else:
            before = '- [Power transformers' if name.endswith('.md') else '<li><a href="Register-Power-transformers'
            i = t.index(before)
            t = t[:i] + line + '\n' + t[i:]
        open(p, 'w', encoding='utf-8').write(t)


def pot_page(parts_html, section, data):
    """The potentiometers' own sheet, like the Transformers: PAGES/Potentiometers.md → .html (and the same sheet at
    WBS-10SeriesPotentiometers.htm), the Potentiometers repo, and the listings that name them."""
    links = module_links()
    wiki_md(data, links)
    render_wiki(os.path.join('PAGES', 'Potentiometers.html'))
    render_wiki(POT_PAGE)
    n, used_n = register_md(data, links)
    render_wiki(REGISTER.replace('.md', '.html'), REGISTER)
    pot_repo(data, links)
    listings()
    registers_listing(n, used_n)


def main():
    argparse.ArgumentParser(description="Write the internal parts (WBS 10-0XX potentiometers, Elma knobs and caps, "
                            "switch caps) into PARTS, their sheets, register and the Potentiometers repo.").parse_args()
    data = json.load(open(DATA, encoding='utf-8'))
    md, h = build(data)
    p = os.path.join(ROOT, 'WBSps.ca', 'PARTS.md')
    t = open(p, encoding='utf-8').read()
    t = place(t, md, '## Part naming convention', '- [Part naming convention](#part-naming-convention)',
              '- [Internal parts](#internal-parts) — custom potentiometers, Elma knobs and caps, switch caps')
    open(p, 'w', encoding='utf-8').write(t)
    p = os.path.join(ROOT, 'WBSps.ca', 'PARTS.html')
    t = open(p, encoding='utf-8').read()
    t = place(t, h, '<h2>Part naming convention</h2>', '<li><a href="#part-naming-convention">Part naming convention</a></li>',
              '<li><a href="#internal-parts">Internal parts</a> — custom potentiometers, Elma knobs and caps, switch caps</li>')
    open(p, 'w', encoding='utf-8').write(t)
    pot_page(t, h, data)
    print('internal parts:', len(data['potentiometers']), 'pots,', len(data['knobs']), 'knobs,',
          len(data['knob_caps']), 'caps,', len(data['switch_caps']), 'switch caps')


if __name__ == '__main__':
    main()
