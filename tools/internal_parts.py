#!/usr/bin/env python3
"""Internal parts: the Ward-Beck custom WBS 10-0XX potentiometers, the Elma knobs and knob caps, and the switch caps.

Data:   _catalog/internal_parts.json  (gathered from every parts list, schematic, standard-parts drawing, the 1995 item
        master and the 2015 ERP / label / vintage-stock lists in the archive)
Output: the "Internal parts" section of PARTS.md and PARTS.html, between <!-- internal-parts --> markers, with a line in
        each page's contents list. Run it again after anything rebuilds PARTS.md / PARTS.html.

  python3 tools/internal_parts.py
"""
import html, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, '_catalog', 'internal_parts.json')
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
    md += ['Numbers in the 10-0XX block that no source names: ' + ', '.join(data['pot_numbers_unused']) + '. '
           + ' '.join(f"{m['pn']} is an OCR misreading of {m['is']}." for m in data['pot_misreads']), '',
           '_Synthesized by `tools/internal_parts.py` from `_catalog/internal_parts.json`._', END]

    # html
    h = [START, '<h2 id="internal-parts">Internal parts</h2>', f'<p>{html.escape(intro)}</p>']
    sec[0] = (sec[0][0], sec[0][1] + ' On their own sheet: WBS-10SeriesPotentiometers.htm.', *sec[0][2:])
    for title, blurb, head, rows in sec:
        if title.startswith('Potentiometers'):
            blurb = html.escape(blurb).replace('WBS-10SeriesPotentiometers.htm',
                                               '<a href="WBS-10SeriesPotentiometers.htm">WBS 10 Series Potentiometers</a>')
            h += [f'<h3 id="potentiometers-wbs-10-0xx">{html.escape(title)}</h3>', f'<p>{blurb}</p>',
                  '<table>', '<thead>', '<tr>' + ''.join(f'<th>{html.escape(x)}</th>' for x in head) + '</tr>', '</thead>', '<tbody>']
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
    h += [f'<p>Numbers in the 10-0XX block that no source names: {html.escape(", ".join(data["pot_numbers_unused"]))}. '
          + html.escape(' '.join(f"{m['pn']} is an OCR misreading of {m['is']}." for m in data['pot_misreads'])) + '</p>',
          '<p><small>Synthesized by <code>tools/internal_parts.py</code> from <code>_catalog/internal_parts.json</code>.</small></p>', END]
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
# the WBS STANDARD PARTS drawings (≤1 MB copies), from the repos that hold them
DRAWINGS = {'10-014': 'MODULES/INPUT-PRE-AMPS/MODULES.INPUT-PRE-AMPS.M470-Input-Module/PHOTOS/'
                      '1988 - WBS 10-014 - WBS STANDARD PARTS POTENTIOMETER SINGLE 7K5 OHM RZ (B) TAPER - DRN GEB.jpg',
            '10-015': 'PHOTOS/Drawings/1988 - WBS 10-015 - DRN GEB - ISS 4.jpg'}
G = os.path.join(ROOT, 'WBSps.ca', 'Github.WardBeckSystems')
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'


def is_described(p):
    return bool(p.get('values') or p.get('used_in'))


def headline(p):
    """'quad 1K', 'single 7K5 linear (B / RZ)' …"""
    b = (p.get('build') or '').split('(')[0].split(',')[0].strip()
    return ' '.join(x for x in [b, ' + '.join(p.get('values') or []), p.get('taper') or ''] if x)


def site_module(code):
    return f'PAGES/{code}.html' if os.path.exists(os.path.join(ROOT, 'PAGES', code + '.html')) else None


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
        src = DRAWINGS.get(p['pn'])
        if src:
            name = os.path.basename(src)
            shutil.copy2(os.path.join(G, src), os.path.join(d, name))
            if os.path.exists(os.path.join(G, src + '.md')):
                shutil.copy2(os.path.join(G, src + '.md'), os.path.join(d, name + '.md'))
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


def pot_page(parts_html, section, data):
    """WBS-10SeriesPotentiometers.htm: the potentiometers on their own sheet, in PARTS.html's frame —
    the summary table, then an entry per number (like the Transformers sheet)."""
    links = module_links()
    head = parts_html[:parts_html.index('<h1>')].replace('<title>Ward-Beck Parts</title>', '<title>WBS 10 Series Potentiometers</title>')
    foot = parts_html[parts_html.rindex('<div class="foot">'):].replace('generated from PARTS.md',
                                                                       'synthesized by tools/internal_parts.py from _catalog/internal_parts.json')
    a = section.index('<h3 id="potentiometers')
    b = section.index('<h3', a + 3)
    table = section[section.index('</p>', a) + 4:b]
    gaps = re.search(r'<p>Numbers in the 10-0XX block.*?</p>', section).group(0)
    pots = data['potentiometers']
    stacked = sum(1 for p in pots if re.search(r'dual|quad|triple|3-section|stack|gang|concentric|4x', p.get('build') or '', re.I))
    e = html.escape
    def mod(u):
        code = re.sub(r'^.*/', '', u['module']); m = re.match(r'([A-Z]*\d[A-Z0-9]*)-', code); code = m.group(1) if m else code
        if code in ('PHOTOS', 'DOCUMENTS', 'Engineering'):
            return None
        url = site_module(code) or (GH + links[code] if code in links else None)
        return (f'<a href="{url}">{e(code)}</a>' if url else e(code)) + (e(' ' + ', '.join(u['refs'])) if u.get('refs') else '')
    entries = []
    for p in pots:
        if not is_described(p):
            continue
        uses = [x for x in (mod(u) for u in p.get('used_in') or []) if x]
        facts = ' · '.join(e(x) for x in [p.get('maker') or '', ('switch' if p.get('switch') else ''),
                                          ('centre detent' if p.get('detent') else '')] if x)
        entries += [f'<h2 id="{p["pn"]}">{e(p["pn"])} — {e(headline(p))}</h2>',
                    f'<p>{facts} · <a href="{GH}{POT_REPO}/tree/main/{p["pn"]}">folder</a></p>' if facts else
                    f'<p><a href="{GH}{POT_REPO}/tree/main/{p["pn"]}">folder</a></p>']
        if uses:
            entries.append('<p><strong>Used in:</strong> ' + ', '.join(uses) + '</p>')
        if p.get('notes'):
            entries.append(f'<p>{e(p["notes"])}</p>')
        if p['pn'] in DRAWINGS:
            name = os.path.basename(DRAWINGS[p['pn']]).replace(' ', '%20').replace('(', '%28').replace(')', '%29')
            raw = f'https://raw.githubusercontent.com/WardBeckSystems/{POT_REPO}/main/{p["pn"]}/{name}'
            entries.append(f'<p><a href="{raw}"><img src="{raw}" alt="WBS {e(p["pn"])} drawing" loading="lazy"></a></p>')
    body = [
        '<h1>WBS 10 Series Potentiometers</h1>',
        f'<p>Ward-Beck&rsquo;s own potentiometers, part numbers <strong>WBS 10-0XX</strong>: {len(pots)} numbers, '
        f'{stacked} of them stacked (duals, quads, concentric pairs, three-section frequency + Q controls). They are '
        'rare: each was specified for Ward-Beck and appears across many modules&rsquo; parts lists. Makers: Allen-Bradley '
        '(A/B in the parts lists) until August 1988, then Clarostat, with Bourns, Philips, Piher and TOCOS on some.</p>',
        '<p>Every value, taper and build comes from a parts list, a schematic, a WBS STANDARD PARTS drawing, the 1995 '
        'item master or the 2015 ERP list. A blank taper means no source prints one: it is not guessed. One folder per '
        f'number in <a href="{GH}{POT_REPO}">WardBeckSystems/{POT_REPO}</a>. Knobs, knob caps and switch caps are in '
        '<a href="PARTS.html#internal-parts">Internal parts</a>.</p>',
        table, gaps] + entries
    open(os.path.join(ROOT, POT_PAGE), 'w', encoding='utf-8').write(head + '\n'.join(body) + foot)
    pot_repo(data, links)


def main():
    data = json.load(open(DATA, encoding='utf-8'))
    md, h = build(data)
    p = os.path.join(ROOT, 'PARTS.md')
    t = open(p, encoding='utf-8').read()
    t = place(t, md, '## Part naming convention', '- [Part naming convention](#part-naming-convention)',
              '- [Internal parts](#internal-parts) — custom potentiometers, Elma knobs and caps, switch caps')
    open(p, 'w', encoding='utf-8').write(t)
    p = os.path.join(ROOT, 'PARTS.html')
    t = open(p, encoding='utf-8').read()
    t = place(t, h, '<h2>Part naming convention</h2>', '<li><a href="#part-naming-convention">Part naming convention</a></li>',
              '<li><a href="#internal-parts">Internal parts</a> — custom potentiometers, Elma knobs and caps, switch caps</li>')
    open(p, 'w', encoding='utf-8').write(t)
    pot_page(t, h, data)
    print('internal parts:', len(data['potentiometers']), 'pots,', len(data['knobs']), 'knobs,',
          len(data['knob_caps']), 'caps,', len(data['switch_caps']), 'switch caps')


if __name__ == '__main__':
    main()
