#!/usr/bin/env python3
"""Internal parts: the Ward-Beck custom WBS 10-0XX potentiometers, the Elma knobs and knob caps, and the switch caps.

Data:   _catalog/internal_parts.json  (gathered from every parts list, schematic, standard-parts drawing, the 1995 item
        master and the 2015 ERP / label / vintage-stock lists in the archive)
Output: the "Internal parts" section of PARTS.md and PARTS.html, between <!-- internal-parts --> markers, with a line in
        each page's contents list. Run it again after anything rebuilds PARTS.md / PARTS.html.

  python3 tools/internal_parts.py
"""
import html, json, os, re, sys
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
    for title, blurb, head, rows in sec:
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
    print('internal parts:', len(data['potentiometers']), 'pots,', len(data['knobs']), 'knobs,',
          len(data['knob_caps']), 'caps,', len(data['switch_caps']), 'switch caps')


if __name__ == '__main__':
    main()
