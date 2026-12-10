#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Draw a device's pinout and connections as plain SVG (no script), so every device page can show how to wire it.

pinout: the connector as Ward-Beck drew it in its rear views, a column of contacts per side, lettered A-Z (no G I O
Q) on the left, numbered 1-22 on the right, each with the signal its documents give it, coloured by kind; a contact
no page names is an empty dotted slot, drawn but never labelled. connections: the module as a block, inputs on the
left, outputs and buses on the right, power above, ground and control below; then the jobs / consoles,
sub-assemblies and modules it is drawn with, linked. Confidence is drawn on every contact: high (RTO-144 sheet, a
connector-layout page) solid; medium (rear-view drawing rows, a sentence of the manual) half-filled; low (a schematic
call-out) dashed; variant (a sibling model's pins) faded and dashed. make_wiki.py calls pinout_parts(), compose(),
connections_svg(), evidence_rows() and wy(), and writes the drawings to Engineering/IO/<CODE>.pinout.svg and
<CODE>.connections.svg.

Reads:   Engineering/IO/<CODE>.pins.json (made by make_io.py), passed in by the caller
Writes:  nothing when imported (returns SVG text); run on its own, the pinout SVG of one pins.json
Status:  library (imported by make_wiki.py); also a command-line preview
Rerun:   safe: pure functions.
Needs:   standard library only

Usage:
    python3 tools/pipeline/wbs_pinout.py --help
    python3 tools/pipeline/wbs_pinout.py 2026/Engineering/IO/M463.pins.json --dry-run   # count the contacts, no SVG
    python3 tools/pipeline/wbs_pinout.py 2026/Engineering/IO/M463.pins.json OUT.svg     # draw the pinout

Tutorial:
    1. To check how one device's pinout will look, run it on its pins.json and open the SVG in a browser.
    2. Wrong signals are a data problem: fix the readings (make_io.py, the RTO-144 sheets), not the drawing.
    3. Colours follow KIND (the wbs_spice.js palette); keep them in step with the site's other drawings.
    4. make_wiki.py draws every device's pinout and connections on its next run.

Related: tools/pipeline/make_wiki.py, tools/pipeline/make_io.py, tools/pipeline/wbs_spice.js
"""
import argparse
import html
import json
import re


INK, FAINT, RULE, PAPER, LINK = '#1f1e1c', '#6d6a63', '#cfcabc', '#fbfaf4', '#1f3f6b'
KIND = {   # colour, tint, short tag, legend — wbs_spice.js's palette
    'in': ('#2b7a8c', '#dcecef', 'IN', 'audio in'),
    'out': ('#2e6b34', '#dde9dc', 'OUT', 'audio out'),
    'audio': ('#6a4f7d', '#e8e0ee', 'BUS', 'audio bus / pair'),
    'power': ('#a8442a', '#f3ddd5', 'PWR', 'power rail'),
    'ground': ('#6d6a63', '#e6e3da', 'GND', 'ground / common'),
    'control': ('#b7791f', '#f4e7cc', 'CTL', 'control / tally'),
    'other': (INK, '#efece3', '', 'named, kind not clear'),
    'nc': (FAINT, PAPER, 'NC', 'not / internally connected'),
    'unread': (FAINT, PAPER, '?', 'used on a schematic, signal not read'),
}
LETTERS = 'ABCDEFHJKLMNPRSTUVWXYZ'
FONT = '"Courier Prime","Courier New",Courier,monospace'
STYLE = (f'<style>.wp text{{font-family:{FONT};fill:{INK};font-size:12px}} .wp .f{{fill:{FAINT};font-size:10.5px}} '
         f'.wp .h{{font-size:12.5px;font-weight:700;letter-spacing:.04em}} .wp .b{{font-size:17px;font-weight:700}} '
         f'.wp a text{{fill:{LINK};text-decoration:underline}} .wp a:hover rect{{fill:#efe9d2}}</style>')
W = 292          # one side of a connector: fits a phone; two sit side by side on the typed sheet
ROW = 21


def esc(s):
    return html.escape(str(s if s is not None else ''), quote=True)


def wy(y):
    """Years as Ward-Beck years: 1976|9."""
    try:
        return f'{int(y)}|{int(y) - 1967}'
    except (TypeError, ValueError):
        return ''


def cut(s, n):
    s = str(s or '')
    return s if len(s) <= n else s[:n - 1] + '…'


def conn_title(c, n_conns):
    if c['name']:
        return f'CONNECTOR {c["name"]}'
    return 'EDGE CONNECTOR' if n_conns == 1 else 'CONNECTOR (NOT NAMED)'


def mark(x, y, conf):
    """The confidence mark at the end of a row: ● high, ◐ medium, ○ low, dashed ○ variant."""
    if conf == 'high':
        return f'<circle cx="{x}" cy="{y}" r="3.6" fill="{INK}"/>'
    if conf == 'medium':
        return (f'<circle cx="{x}" cy="{y}" r="3.6" fill="none" stroke="{INK}" stroke-width="1"/>'
                f'<path d="M{x},{y - 3.6} A3.6,3.6 0 0 0 {x},{y + 3.6} Z" fill="{INK}"/>')
    dash = ' stroke-dasharray="1.6 1.4"' if conf == 'variant' else ''
    return f'<circle cx="{x}" cy="{y}" r="3.6" fill="none" stroke="{INK}" stroke-width="1"{dash}/>'


def tip(p, code):
    src = p.get('src') or {}
    bits = [f'{(p["conn"] + "-") if p["conn"] else ""}{p["pin"]}: {p["signal"] or "signal not read"}',
            f'{KIND.get(p["kind"], KIND["other"])[3]} · confidence {p["conf"]}' + (f' (from {p.get("variant_of") or "a variant"})' if p['conf'] == 'variant' else ''),
            f'{p["how"]} · {src.get("file", "").split("/")[-1]}, p. {src.get("page")}']
    if p.get('quote'):
        bits.append('“' + cut(p['quote'], 160) + '”')
    return esc('\n'.join(bits))


def side_svg(code, conn, side, pins, n_conns, variant_of=None):
    """One side of one connector: header, then a row per contact position."""
    rows = min(conn['rows'], len(LETTERS)) if side == 'letter' else conn['rows']   # 22 letters; a 44-way card numbers past them
    by_row = {p['row']: p for p in pins if p['conn'] == conn['name'] and p['side'] == side}
    h = 46 + rows * ROW + 8
    left = side == 'letter'   # lettered contacts on the left of the column, as in the rear views: labels | A 1 | labels
    fx = W - 50 if left else 8   # the finger
    o = [f'<svg class="wp" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" '
         f'aria-label="{esc(code)} {esc(conn_title(conn, n_conns).lower())}, {"lettered" if left else "numbered"} contacts" '
         f'style="width:100%;max-width:{W}px;height:auto;background:{PAPER}">{STYLE}']
    head = conn_title(conn, n_conns) + (' · A–' + LETTERS[rows - 1] if left else f' · 1–{rows}')
    o.append(f'<text x="{W - 4 if left else 4}" y="16" class="h" text-anchor="{"end" if left else "start"}">{esc(head)}</text>')
    sub = ('LETTERED SIDE' if left else 'NUMBERED SIDE') + (f' · AS ON {variant_of}' if variant_of else '')
    o.append(f'<text x="{W - 4 if left else 4}" y="32" class="f" text-anchor="{"end" if left else "start"}">{esc(sub)}</text>')
    # the card edge behind the fingers
    o.append(f'<rect x="{fx - 5 if left else fx - 4}" y="40" width="{50 if left else 49}" height="{rows * ROW + 6}" fill="#efe9d2" stroke="{RULE}"/>')
    for r in range(1, rows + 1):
        y = 44 + (r - 1) * ROW
        pid = LETTERS[r - 1] if left else str(r)
        p = by_row.get(r)
        if not p:   # a position no page names: the slot only
            o.append(f'<rect x="{fx + 6}" y="{y + 2}" width="30" height="{ROW - 6}" fill="none" stroke="{RULE}" stroke-dasharray="2 2"/>'
                     f'<text x="{fx + 21}" y="{y + 14}" class="f" text-anchor="middle">{pid}</text>')
            continue
        col, tint, tag, _ = KIND.get(p['kind'], KIND['other'])
        dash = ' stroke-dasharray="3 2"' if p['conf'] in ('low', 'variant') else ''
        op = ' opacity=".62"' if p['conf'] == 'variant' else ''
        lab = p['signal'] or 'signal not read'
        o.append(f'<g{op}><title>{tip(p, code)}</title>'
                 f'<rect x="{fx + 6}" y="{y + 2}" width="30" height="{ROW - 6}" rx="1.5" fill="{tint}" stroke="{col}" stroke-width="1.5"{dash}/>'
                 f'<text x="{fx + 21}" y="{y + 14}" text-anchor="middle" style="font-weight:700;fill:{col}">{pid}</text>')
        tx = fx - 6 if left else fx + 46
        pol = {'+': ' +', '-': ' −'}.get(p.get('pol'), '')
        cls = '' if p['signal'] else ' class="f"'
        o.append(f'<text x="{tx}" y="{y + 14}" text-anchor="{"end" if left else "start"}"{cls}>{esc(cut(lab, 23))}{pol}</text>')
        if tag:   # the kind, at the outer edge, then the confidence mark
            o.append(f'<text x="{20 if left else W - 20}" y="{y + 14}" class="f" text-anchor="{"start" if left else "end"}" '
                     f'style="fill:{col}">{esc(tag)}</text>')
        o.append(mark(8 if left else W - 8, y + 10, p['conf']) + '</g>')
    o.append('</svg>')
    return ''.join(o)


def legend_svg(kinds, confs):
    ks = [k for k in KIND if k in kinds]
    h = 22 + 18 * max(len(ks), len(confs)) + 6
    o = [f'<svg class="wp" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {h}" width="{W}" height="{h}" role="img" aria-label="legend" '
         f'style="width:100%;max-width:{W}px;height:auto;background:{PAPER}">{STYLE}<text x="4" y="14" class="h">KEY</text>']
    for i, k in enumerate(ks):
        col, tint, tag, txt = KIND[k]
        y = 22 + i * 18
        o.append(f'<rect x="4" y="{y + 2}" width="22" height="12" fill="{tint}" stroke="{col}" stroke-width="1.5"/>'
                 f'<text x="32" y="{y + 12}" class="f" style="fill:{col}">{esc(tag or "·")} {esc(txt)}</text>')
    words = {'high': 'high: sheet', 'medium': 'medium: drawing', 'low': 'low: schematic', 'variant': 'variant'}
    for i, c in enumerate(confs):
        y = 22 + i * 18
        o.append(mark(176, y + 8, c) + f'<text x="186" y="{y + 12}" class="f">{esc(cut(words[c], 15))}</text>')
    o.append('</svg>')
    return ''.join(o)


def pinout_parts(data):
    """[[svg, …], …] for a device's pins.json: per connector its lettered and numbered sides (side by side when the
    page is wide enough, one above the other on a phone), named connectors first; the key last."""
    code, conns = data['code'], sorted(data['connectors'], key=lambda c: (not c['name'], c['name']))
    out = []
    for c in conns:
        g = []
        if c['letters']:
            g.append(side_svg(code, c, 'letter', data['pins'], len(conns), data.get('variant_of')))
        if any(p['conn'] == c['name'] and p['side'] == 'num' for p in data['pins']) or not c['letters']:
            g.append(side_svg(code, c, 'num', data['pins'], len(conns), data.get('variant_of')))
        out.append(g)
    kinds = {p['kind'] for p in data['pins']}
    confs = [c for c in ('high', 'medium', 'low', 'variant') if any(p['conf'] == c for p in data['pins'])]
    out.append([legend_svg(kinds, confs)])
    return out


def compose(groups, gap=16):
    """The drawings in one file: nested <svg>s, a connector to a row."""
    y, body, width = 0, [], W
    for row in groups:
        x, hh = 0, 0
        for s in row:
            w, h = (int(v) for v in re.search(r'viewBox="0 0 (\d+) (\d+)"', s).groups())
            body.append(re.sub(r'^<svg ', f'<svg x="{x}" y="{y}" ', re.sub(r' style="[^"]*"', '', s, count=1)))
            x += w + gap
            hh = max(hh, h)
        width = max(width, x - gap)
        y += hh + gap
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {y}" width="{width}" height="{y}">'
            f'<rect width="100%" height="100%" fill="{PAPER}"/>' + ''.join(body) + '</svg>')


def ports(data):
    """Pins grouped into ports: one row per signal (a balanced pair is one port, its pins listed)."""
    if not data:
        return {}
    by = {}
    for p in data['pins']:
        if p['kind'] in ('nc', 'unread', 'other') or not p['signal']:
            continue
        key = (p['kind'], re.sub(r'[^A-Z0-9+±-]', '', p['signal'].upper()))
        e = by.setdefault(key, {'signal': p['signal'], 'kind': p['kind'], 'pins': [], 'conf': p['conf']})
        e['pins'].append(f'{p["conn"] + "-" if p["conn"] else ""}{p["pin"]}')
        if {'high': 3, 'medium': 2, 'low': 1, 'variant': 0}[p['conf']] > {'high': 3, 'medium': 2, 'low': 1, 'variant': 0}[e['conf']]:
            e['conf'] = p['conf']
    out = {}
    for (k, _), e in by.items():
        side = {'in': 'left', 'out': 'right', 'audio': 'right', 'power': 'top', 'ground': 'bottom', 'control': 'bottom'}[k]
        out.setdefault(side, []).append(e)
    return out


def connections_svg(code, title, data, jobs, parts, mods, href=lambda h: h):
    """The block view. jobs / parts / mods: [(label, href, note)]."""
    P = ports(data)
    L, R, T, B = (P.get(s, [])[:14] for s in ('left', 'right', 'top', 'bottom'))
    more = {s: max(0, len(P.get(s, [])) - 14) for s in ('left', 'right', 'top', 'bottom')}
    w, bx0, bx1 = 400, 136, 264
    o = []
    y = 4
    o.append(f'<text x="4" y="{y + 14}" class="h">{esc(cut(code + (" — " + title if title else ""), 52))}</text>')
    if data and data.get('variant_of'):
        o.append(f'<text x="4" y="{y + 30}" class="f">pins as on its variant {esc(data["variant_of"])} (not confirmed for {esc(code)})</text>')
    y += 40

    def chips(items, y0, up):   # power above / ground and control below: short chips, a line to the block
        out, x = [], 6
        rows_ = [[]]
        for e in items:
            lab = cut(e['signal'], 14) + ' ' + cut('·'.join(e['pins']), 9)
            cw = len(lab) * 6.6 + 12
            if x + cw > w - 4:
                rows_.append([])
                x = 6
            rows_[-1].append((x, cw, lab, e))
            x += cw + 6
        for i, row in enumerate(rows_):
            yy = y0 + i * 26
            for x, cw, lab, e in row:
                col, tint, _, _ = KIND[e['kind']]
                dash = ' stroke-dasharray="3 2"' if e['conf'] in ('low', 'variant') else ''
                out.append(f'<rect x="{x}" y="{yy}" width="{cw:.0f}" height="18" rx="2" fill="{tint}" stroke="{col}"{dash}/>'
                           f'<text x="{x + 6}" y="{yy + 13}" style="font-size:11px;fill:{col}">{esc(lab)}</text>')
        return out, len(rows_) * 26 if items else 0

    top, th = chips(T, y, True)
    o += top
    if more['top']:
        o.append(f'<text x="{w - 4}" y="{y + th + 2}" class="f" text-anchor="end">+{more["top"]} more</text>')
    y += th + (14 if T else 0)
    n = max(len(L), len(R), 3)
    by0, bh = y, 40 + n * 30
    if T:   # the rails down into the block
        o.append(f'<line x1="{(bx0 + bx1) / 2}" y1="{y - 14}" x2="{(bx0 + bx1) / 2}" y2="{by0}" stroke="{KIND["power"][0]}" stroke-width="1.6"/>')
    o.append(f'<rect x="{bx0}" y="{by0}" width="{bx1 - bx0}" height="{bh}" fill="#f4ecd2" stroke="{INK}" stroke-width="1.6"/>'
             f'<text x="{(bx0 + bx1) / 2}" y="{by0 + 26}" class="b" text-anchor="middle">{esc(code)}</text>')
    words, line, lines = (title or '').upper().split(), '', []
    for wd in words:
        if len(line) + len(wd) + 1 > 15:
            lines.append(line)
            line = wd
        else:
            line = (line + ' ' + wd).strip()
    lines.append(line)
    for i, ln in enumerate([l for l in lines if l][:3]):
        o.append(f'<text x="{(bx0 + bx1) / 2}" y="{by0 + 44 + i * 14}" class="f" text-anchor="middle">{esc(ln)}</text>')
    if not (L or R or T or B):
        o.append(f'<text x="{(bx0 + bx1) / 2}" y="{by0 + bh - 12}" class="f" text-anchor="middle">no pins read yet</text>')
    for side, items in (('left', L), ('right', R)):
        for i, e in enumerate(items):
            yy = by0 + 32 + i * 30 + (n - len(items)) * 15
            col = KIND[e['kind']][0]
            dash = ' stroke-dasharray="4 3"' if e['conf'] in ('low', 'variant') else ''
            x1, x2 = (6, bx0) if side == 'left' else (bx1, w - 6)
            o.append(f'<line x1="{x1}" y1="{yy}" x2="{x2}" y2="{yy}" stroke="{col}" stroke-width="1.8"{dash}/>')
            ax = bx0 if side == 'left' else w - 6   # the arrow: into the block, or out of it
            o.append(f'<path d="M{ax - 7},{yy - 4} L{ax},{yy} L{ax - 7},{yy + 4}" fill="none" stroke="{col}" stroke-width="1.6"/>')
            tx, anc = (bx0 - 6, 'end') if side == 'left' else (bx1 + 6, 'start')
            o.append(f'<text x="{tx}" y="{yy - 5}" text-anchor="{anc}" style="font-size:11.5px;fill:{col}">{esc(cut(e["signal"], 17))}</text>'
                     f'<text x="{tx}" y="{yy + 13}" text-anchor="{anc}" class="f">{esc(cut("·".join(e["pins"]), 18))}</text>')
        if more[side]:
            o.append(f'<text x="{6 if side == "left" else w - 6}" y="{by0 + bh + 12}" class="f" text-anchor="{"start" if side == "left" else "end"}">+{more[side]} more</text>')
    y = by0 + bh + (18 if more['left'] or more['right'] else 6)
    if B:
        o.append(f'<line x1="{(bx0 + bx1) / 2}" y1="{by0 + bh}" x2="{(bx0 + bx1) / 2}" y2="{y + 8}" stroke="{KIND["ground"][0]}" stroke-width="1.6"/>')
        y += 8
    bot, bh2 = chips(B, y, False)
    o += bot
    y += bh2 + (4 if B else 0)
    if more['bottom']:
        o.append(f'<text x="{w - 4}" y="{y + 8}" class="f" text-anchor="end">+{more["bottom"]} more</text>')
        y += 12

    def boxes(head, items):   # the linked things: two across
        nonlocal y
        if not items:
            return
        y += 14
        o.append(f'<text x="4" y="{y + 12}" class="h">{esc(head)}</text>')
        y += 20
        for i, (lab, hr, note) in enumerate(items[:24]):
            x, yy = 4 + (i % 2) * 198, y + (i // 2) * 40
            box = (f'<rect x="{x}" y="{yy}" width="192" height="34" fill="{PAPER}" stroke="{RULE}"/>'
                   f'<text x="{x + 6}" y="{yy + 14}">{esc(cut(lab, 24))}</text>'
                   f'<text x="{x + 6}" y="{yy + 28}" class="f">{esc(cut(note, 28))}</text>')
            o.append(f'<a href="{esc(href(hr))}">{box}</a>' if hr and hr != '#' else box)
        y += ((min(len(items), 24) + 1) // 2) * 40
        if len(items) > 24:
            o.append(f'<text x="4" y="{y + 10}" class="f">…and {len(items) - 24} more</text>')
            y += 14

    boxes(f'CONNECTED TO · CONSOLES & JOBS ({len(jobs)})', jobs)
    boxes(f'MADE OF · SUB-ASSEMBLIES ({len(parts)})', parts)
    boxes(f'DRAWN WITH · MODULES ({len(mods)})', mods)
    y += 8
    return (f'<svg class="wp" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {y}" width="{w}" height="{y}" role="img" '
            f'aria-label="{esc(code)} connections" style="width:100%;max-width:{w * 1.25:.0f}px;height:auto;background:{PAPER}">'
            f'{STYLE}{"".join(o)}</svg>')


def evidence_rows(data, file_href):
    """(pin, signal, kind, confidence, how, source link html) per contact, for the table under the drawing."""
    out = []
    for p in data['pins']:
        src = p.get('src') or {}
        f = src.get('file') or ''
        link = f'<a href="{esc(file_href(f))}">{esc(cut(f.split("/")[-1], 46))}</a>, p. {esc(src.get("page"))}' if f else ''
        q = f'<br><small>“{esc(cut(p["quote"], 140))}”</small>' if p.get('quote') else ''
        also = f'<br><small>also: {esc("; ".join(cut(a["signal"], 22) + " (" + a["how"] + ")" for a in p["also"] if a["signal"])[:160])}</small>' \
            if any(a['signal'] for a in p.get('also') or []) else ''
        out.append((f'{p["conn"] + "-" if p["conn"] else ""}{p["pin"]}', esc(p['signal'] or '—') + also,
                    esc(KIND.get(p['kind'], KIND['other'])[3]), esc(p['conf']), esc(p['how']), link + q))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('pins', help='a <CODE>.pins.json made by make_io.py')
    ap.add_argument('out', nargs='?', help='the pinout SVG to write')
    ap.add_argument('--dry-run', action='store_true', help='count the contacts and connectors; write nothing')
    a = ap.parse_args()
    with open(a.pins, encoding='utf-8') as f:
        data = json.load(f)
    pins = data.get('pins', [])
    print(f'{a.pins}: {len(pins)} contacts, {sum(1 for p in pins if p.get("signal"))} named')
    if a.dry_run:
        return
    if not a.out:
        ap.error('give OUT.svg, or --dry-run')
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write(compose(pinout_parts(data)))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
