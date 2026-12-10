#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Render old PCB layout files to layered SVG, so a board can be looked at in the browser without its CAD program.

Reads Tango-PCB PLUS ASCII (.pcb, 1980s, units = mils) and Eagle 6+ XML (.brd, units = mm), told apart by the
file's first bytes. Each layer becomes <g class="layer" id="L-<id>" data-name=".." data-color=".."> so the viewer
can toggle it; pads carry <title>REF pin</title> for hover. Y is flipped so the board reads as it does in the CAD
tool. render(path) returns the SVG text; make_previews.py calls it for every board in the archive.

Reads:   one .pcb (Tango) or .brd (Eagle) file
Writes:  OUT_SVG (overwritten) when run on its own; nothing when imported
Status:  library (imported by make_previews.py: render()); also a command-line tool
Rerun:   safe: the same board gives the same SVG.
Needs:   standard library only

Usage:
    python3 tools/pipeline/pcb_render.py --help
    python3 tools/pipeline/pcb_render.py BOARD.pcb --dry-run       # parse it and count the layers, nothing written
    python3 tools/pipeline/pcb_render.py BOARD.pcb BOARD.svg       # write the layered SVG

Tutorial:
    1. To check one board, run it with --dry-run: it prints how many layers it found, or why it is not a board.
    2. Write the SVG and open it in a browser; layers are <g> groups you can hide in the inspector.
    3. A layer with the wrong colour or name: the tables TANGO_LAYERS / EAGLE_LAYERS at the top map them.
    4. The site's viewer gets these SVGs through make_previews.py on the next run_all.sh.

Related: tools/pipeline/make_previews.py, tools/pipeline/import_cam.py
"""
import argparse
import html
import math
import re
import shlex
import xml.etree.ElementTree as ET

# ------------------------------------------------------------------ layer tables
TANGO_LAYERS = {0: ('Top copper', '#c83434'), 1: ('Bottom copper', '#3465c8'), 4: ('Board outline', '#d9b23a'),
                8: ('Top silkscreen', '#e8e8e8'), 9: ('Bottom silkscreen', '#b0b0b0'), 'pads': ('Pads', '#c9a227'),
                'vias': ('Vias', '#3aa37a'), 'holes': ('Drill holes', '#111111')}
EAGLE_LAYERS = {1: ('Top copper', '#c83434'), 16: ('Bottom copper', '#3465c8'), 17: ('Pads', '#c9a227'),
                18: ('Vias', '#3aa37a'), 20: ('Board outline', '#d9b23a'), 21: ('Top silkscreen', '#e8e8e8'),
                22: ('Bottom silkscreen', '#b0b0b0'), 25: ('Top names', '#dddddd'), 26: ('Bottom names', '#aaaaaa'),
                27: ('Top values', '#cfcfcf'), 28: ('Bottom values', '#9a9a9a'), 51: ('Top documentation', '#9fb6cf'),
                52: ('Bottom documentation', '#7f93a8'), 'holes': ('Drill holes', '#111111')}
EAGLE_MIRROR = {1: 16, 16: 1, 21: 22, 22: 21, 25: 26, 26: 25, 27: 28, 28: 27, 51: 52, 52: 51, 29: 30, 30: 29, 31: 32, 32: 31}
OTHER_COLORS = ['#8e7cc3', '#6aa84f', '#e69138', '#45818e', '#a64d79', '#7f6000', '#3d85c6', '#999999']


class Canvas:
    def __init__(self, layer_table, minw=0.5):
        self.table = layer_table
        self.minw = minw
        self.groups = {}
        self.minx = self.miny = math.inf
        self.maxx = self.maxy = -math.inf

    def grow(self, x, y, pad=0):
        self.minx, self.maxx = min(self.minx, x - pad), max(self.maxx, x + pad)
        self.miny, self.maxy = min(self.miny, y - pad), max(self.maxy, y + pad)

    def add(self, layer, svg):
        self.groups.setdefault(layer, []).append(svg)

    def line(self, layer, x1, y1, x2, y2, w):
        self.grow(x1, y1, w / 2), self.grow(x2, y2, w / 2)
        self.add(layer, f'<line x1="{x1:g}" y1="{-y1:g}" x2="{x2:g}" y2="{-y2:g}" stroke-width="{max(w, self.minw):g}"/>')

    def arc_center(self, layer, cx, cy, r, a0, a1, w):
        """Arc around a centre, angles in degrees counter-clockwise from +x."""
        if (a1 - a0) % 360 == 0:
            self.grow(cx, cy, r + w)
            self.add(layer, f'<circle cx="{cx:g}" cy="{-cy:g}" r="{r:g}" fill="none" stroke-width="{max(w, self.minw):g}"/>')
            return
        sweep = (a1 - a0) % 360
        x1, y1 = cx + r * math.cos(math.radians(a0)), cy + r * math.sin(math.radians(a0))
        x2, y2 = cx + r * math.cos(math.radians(a0 + sweep)), cy + r * math.sin(math.radians(a0 + sweep))
        self.grow(cx, cy, r + w)
        self.add(layer, f'<path d="M{x1:.2f},{-y1:.2f} A{r:g},{r:g} 0 {int(sweep > 180)} 0 {x2:.2f},{-y2:.2f}" '
                        f'fill="none" stroke-width="{max(w, self.minw):g}"/>')

    def arc_chord(self, layer, x1, y1, x2, y2, curve, w):
        """Eagle-style curved wire: endpoints plus included angle (degrees, + = counter-clockwise)."""
        chord = math.hypot(x2 - x1, y2 - y1)
        if not chord or not curve:
            return self.line(layer, x1, y1, x2, y2, w)
        r = chord / (2 * math.sin(math.radians(abs(curve)) / 2))
        self.grow(x1, y1, w), self.grow(x2, y2, w)
        self.add(layer, f'<path d="M{x1:g},{-y1:g} A{r:.3f},{r:.3f} 0 {int(abs(curve) > 180)} {int(curve < 0)} {x2:g},{-y2:g}" '
                        f'fill="none" stroke-width="{max(w, self.minw):g}"/>')

    def pad(self, layer, x, y, w, h, shape, rot=0, drill=0, title='', roundness=0):
        self.grow(x, y, max(w, h) / 2)
        t = f'<title>{html.escape(title)}</title>' if title else ''
        tr = f' transform="rotate({-rot:g} {x:g} {-y:g})"' if rot else ''
        if shape in ('round', 'circle') or (shape == 'ellipse' and abs(w - h) < 1e-6):
            body = f'<circle cx="{x:g}" cy="{-y:g}" r="{w / 2:g}">{t}</circle>'
        elif shape in ('ellipse', 'oval', 'long'):
            rr = min(w, h) / 2
            body = f'<rect x="{x - w / 2:g}" y="{-y - h / 2:g}" width="{w:g}" height="{h:g}" rx="{rr:g}"{tr}>{t}</rect>'
        else:
            rr = min(w, h) / 2 * roundness / 100 if roundness else 0
            body = f'<rect x="{x - w / 2:g}" y="{-y - h / 2:g}" width="{w:g}" height="{h:g}" rx="{rr:g}"{tr}>{t}</rect>'
        self.add(layer, body)
        if drill:
            self.add('holes', f'<circle cx="{x:g}" cy="{-y:g}" r="{drill / 2:g}"/>')

    def text(self, layer, x, y, s, size, rot=0, mirror=False):
        self.grow(x, y, size)
        tr = f'rotate({-rot:g} {x:g} {-y:g})' + (f' translate({2 * x:g},0) scale(-1,1)' if mirror else '')
        self.add(layer, f'<text x="{x:g}" y="{-y:g}" font-size="{size:g}" transform="{tr}">{html.escape(s)}</text>')

    def poly(self, layer, pts, fill=True):
        for x, y in pts:
            self.grow(x, y)
        d = ' '.join(f'{x:g},{-y:g}' for x, y in pts)
        self.add(layer, f'<polygon points="{d}" fill-opacity="0.3" stroke-width="{self.minw:g}"/>' if fill
                 else f'<polygon points="{d}" fill="none" stroke-width="{self.minw:g}"/>')

    def render(self, title, units):
        if self.minx == math.inf:
            self.minx = self.miny = 0
            self.maxx = self.maxy = 1
        pad = (self.maxx - self.minx) * 0.03 + 1
        vb = f'{self.minx - pad:g} {-self.maxy - pad:g} {self.maxx - self.minx + 2 * pad:g} {self.maxy - self.miny + 2 * pad:g}'
        # bottom first, top last, holes on top of everything
        order = sorted(self.groups, key=lambda k: ('holes' == k, 'vias' == k or 'pads' == k,
                                                  {1: -2, 16: -2, 0: -1}.get(k, 0) if isinstance(k, int) else 0))
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" data-units="{units}" '
               f'style="background:#0b1a10" stroke-linecap="round" stroke-linejoin="round">',
               f'<title>{html.escape(title)}</title>',
               f'<rect x="{self.minx - pad:g}" y="{-self.maxy - pad:g}" width="{self.maxx - self.minx + 2 * pad:g}" '
               f'height="{self.maxy - self.miny + 2 * pad:g}" fill="#0b1a10"/>']
        extra = iter(OTHER_COLORS * 10)
        for k in order:
            name, color = self.table.get(k, (f'Layer {k}', next(extra)))
            fill = color if k not in ('holes',) else '#0b1a10'
            main = k in self.table   # unnamed / keep-out / restrict layers start hidden in the viewer
            out.append(f'<g class="layer" id="L-{k}" data-name="{html.escape(name)}" data-color="{color}" '
                       f'data-default="{"on" if main else "off"}"{"" if main else " display=\"none\""} '
                       f'stroke="{color}" fill="{fill}" font-family="monospace">')
            out += self.groups[k]
            out.append('</g>')
        out.append('</svg>')
        return '\n'.join(out)


# ------------------------------------------------------------------ Tango-PCB PLUS
def tango(path):
    c = Canvas(TANGO_LAYERS)
    comps, lines = {}, open(path, encoding='latin-1').read().splitlines()
    rows = []
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith(';'):
            continue
        try:
            rows.append(shlex.split(ln))
        except ValueError:
            rows.append(ln.split())
    for r in rows:   # components first: .REFDES / .TYPE placeholders need them
        if r[0] == 'COMP' and len(r) >= 13:
            comps[r[12]] = (r[1], r[4])
    i = 0
    while i < len(rows):
        r = rows[i]
        k = r[0]
        try:
            if k == 'LINE':
                c.line(int(r[2]), *map(float, r[3:7]), float(r[1]))
            elif k == 'ARC':
                rad, a0, a1, w, layer, cx, cy = float(r[1]), float(r[2]), float(r[3]), float(r[4]), int(r[5]), float(r[6]), float(r[7])
                c.arc_center(layer, cx, cy, rad, a0, a1, w)
            elif k == 'PAD':
                shape = {'EL': 'ellipse', 'OV': 'oval', 'SQ': 'square', 'RR': 'rect', 'MH': 'circle'}.get(r[1], 'square')
                w, h, drill = float(r[2]), float(r[3]), float(r[4])
                layer = 'pads' if r[5] == 'AL' else (0 if r[5] == 'TL' else 1)
                x, y = float(r[8]), float(r[9])
                ref = comps.get(r[11], ('', ''))[0] if len(r) > 11 else ''
                c.pad(layer, x, y, w, h, shape, float(r[10]) if len(r) > 10 else 0, drill, f'{ref} pin {r[7]}'.strip())
            elif k == 'VIA':
                d, drill, x, y = float(r[2]), float(r[3]), float(r[5]), float(r[6])
                c.pad('vias', x, y, d, d, 'circle', 0, drill, 'via')
            elif k == 'TEXT':
                s, size, rot, layer, x, y = r[1], float(r[2]), float(r[3]) * 90, int(r[5]), float(r[6]), float(r[7])
                comp = comps.get(r[12], ('', '')) if len(r) > 12 else ('', '')
                s = {'.REFDES': comp[0], '.TYPE': comp[1]}.get(s, s)
                if s:
                    c.text(layer, x, y, s, size, rot)
            elif k == 'POLY':
                layer, n = int(r[1]), int(r[2])
                pts = [(float(p[1]), float(p[2])) for p in rows[i + 1:i + 1 + n] if p[0] == 'PNT']
                c.poly(layer, pts, fill=layer in (0, 1))
                i += n
        except (ValueError, IndexError):
            pass
        i += 1
    return c.render(rows[0][0] if rows else 'Tango PCB', 'mil')


# ------------------------------------------------------------------ Eagle XML
def eagle_rot(spec):
    spec = spec or 'R0'
    return 'M' in spec, float(re.sub(r'[^0-9.]', '', spec) or 0)


def eagle(path):
    c = Canvas(EAGLE_LAYERS, minw=0.05)
    root = ET.parse(path).getroot()
    board = root.find('drawing/board')
    f = float

    def draw(el, xf, mirror):
        """Draw one primitive; xf maps local (x, y) to board coordinates."""
        tag = el.tag
        layer = int(el.get('layer', 0))
        if mirror:
            layer = EAGLE_MIRROR.get(layer, layer)
        if tag == 'wire':
            x1, y1 = xf(f(el.get('x1')), f(el.get('y1')))
            x2, y2 = xf(f(el.get('x2')), f(el.get('y2')))
            curve = f(el.get('curve', 0)) * (-1 if mirror else 1)
            c.arc_chord(layer, x1, y1, x2, y2, curve, f(el.get('width', 0.15)))
        elif tag == 'circle':
            x, y = xf(f(el.get('x')), f(el.get('y')))
            c.arc_center(layer, x, y, f(el.get('radius')), 0, 360, f(el.get('width', 0.15)))
        elif tag == 'rectangle':
            pts = [xf(f(el.get('x1')), f(el.get('y1'))), xf(f(el.get('x2')), f(el.get('y1'))),
                   xf(f(el.get('x2')), f(el.get('y2'))), xf(f(el.get('x1')), f(el.get('y2')))]
            c.poly(layer, pts)
        elif tag == 'polygon':
            pts = [xf(f(v.get('x')), f(v.get('y'))) for v in el.findall('vertex')]
            c.poly(layer, pts, fill=False)   # copper pours: outline only, the fill would hide the tracks

    def place(e):
        lib = board.find(f"libraries/library[@name='{e.get('library')}']")
        pkg = lib.find(f"packages/package[@name='{e.get('package')}']") if lib is not None else None
        if pkg is None:
            return
        mirror, rot = eagle_rot(e.get('rot'))
        ex, ey, a = f(e.get('x')), f(e.get('y')), math.radians(rot)

        def xf(x, y):
            if mirror:
                x = -x
            return ex + x * math.cos(a) - y * math.sin(a), ey + x * math.sin(a) + y * math.cos(a)
        ref = e.get('name', '')
        for el in pkg:
            if el.tag == 'pad':
                x, y = xf(f(el.get('x')), f(el.get('y')))
                drill = f(el.get('drill', 0))
                d = f(el.get('diameter', 0)) or drill * 1.8
                shape = el.get('shape', 'round')
                w, h = (d * 2, d) if shape == 'long' else (d, d)
                prot = eagle_rot(el.get('rot'))[1] + rot
                c.pad(17, x, y, w, h, {'square': 'square', 'octagon': 'circle', 'long': 'long'}.get(shape, 'round'),
                      prot, drill, f'{ref} pin {el.get("name")}')
            elif el.tag == 'smd':
                x, y = xf(f(el.get('x')), f(el.get('y')))
                layer = int(el.get('layer', 1))
                layer = EAGLE_MIRROR.get(layer, layer) if mirror else layer
                c.pad(layer, x, y, f(el.get('dx')), f(el.get('dy')), 'square', eagle_rot(el.get('rot'))[1] + rot,
                      0, f'{ref} pin {el.get("name")}', f(el.get('roundness', 0)))
            elif el.tag == 'hole':
                x, y = xf(f(el.get('x')), f(el.get('y')))
                c.pad('holes', x, y, f(el.get('drill')), f(el.get('drill')), 'circle')
            elif el.tag == 'text':
                continue   # >NAME / >VALUE come from element attributes below
            else:
                draw(el, xf, mirror)
        for attr in e.findall('attribute'):
            if attr.get('name') in ('NAME', 'VALUE') and attr.get('x') and attr.get('display') != 'off':
                val = ref if attr.get('name') == 'NAME' else e.get('value', '')
                layer = int(attr.get('layer', 25))
                m2, r2 = eagle_rot(attr.get('rot'))
                c.text(layer, f(attr.get('x')), f(attr.get('y')), val, f(attr.get('size', 1.27)), r2, m2)

    ident = lambda x, y: (x, y)
    for el in board.find('plain') if board.find('plain') is not None else []:
        if el.tag == 'text':
            m2, r2 = eagle_rot(el.get('rot'))
            c.text(int(el.get('layer', 21)), f(el.get('x')), f(el.get('y')), el.text or '', f(el.get('size', 1.27)), r2, m2)
        elif el.tag == 'hole':
            c.pad('holes', f(el.get('x')), f(el.get('y')), f(el.get('drill')), f(el.get('drill')), 'circle')
        else:
            draw(el, ident, False)
    for e in board.findall('elements/element'):
        place(e)
    for sig in board.findall('signals/signal'):
        name = sig.get('name', '')
        for el in sig:
            if el.tag == 'via':
                drill = f(el.get('drill'))
                d = f(el.get('diameter', 0)) or drill * 1.8
                c.pad(18, f(el.get('x')), f(el.get('y')), d, d, 'circle', 0, drill, f'via {name}')
            elif el.tag in ('wire', 'polygon'):
                draw(el, ident, False)
    return c.render(f'Eagle {root.get("version", "")} board', 'mm')


def render(path):
    head = open(path, 'rb').read(200)
    if head.lstrip().startswith(b';Tango-PCB'):
        return tango(path)
    if b'<eagle' in head or b'eagle.dtd' in head:
        return eagle(path)
    raise ValueError('not a Tango-PCB or Eagle XML board')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('board', help='a Tango-PCB .pcb or Eagle .brd file')
    ap.add_argument('out', nargs='?', help='the SVG to write')
    ap.add_argument('--dry-run', action='store_true', help='render in memory and count the layers; write nothing')
    a = ap.parse_args()
    if not a.out and not a.dry_run:
        ap.error('give OUT_SVG, or --dry-run')
    svg = render(a.board)
    if a.dry_run:
        print(f'{a.board}: {svg.count("<g class")} layers (not written)')
        return
    with open(a.out, 'w', encoding='utf-8') as fh:
        fh.write(svg)
    print(f'{a.out}: {svg.count("<g class")} layers')


if __name__ == '__main__':
    main()
