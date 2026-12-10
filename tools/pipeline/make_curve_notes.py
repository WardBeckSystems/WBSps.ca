#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Explain each traced drawing's vectors in a machine-readable sidecar beside the drawing, and in brief in its note.

For every trace listed in _catalog/traces/xx.json (the SVG _traces/<sha16>.svg, from trace_drawings.py), beside each
filed copy of the drawing it writes "<name> (traced).json" (a PDF page: "<name> p3 (traced).json"):
  sheet        number, title, type, size letter A-D (B when unknown, as the CAD files), mm per pixel, sheet in mm
  bbox         the ink's extent
  outlines     the traced ink outlines per layer (line, text, tb): rings, straight vs curved (Q) segments, lengths
  centre_lines the centre-line paths per layer, straight vs curved segments, horizontal / vertical / diagonal runs
  circles      fitted circles and arcs (symbols, holes, pins): centre, radius, span; from centre lines and outlines
  boxes        closed boxes (a functional diagram's blocks, rectangles ringed by ink) with the words inside
  dots         filled dots (an electrical drawing's junctions) and the wires that meet there
  text         OCR word lines (<text class="ocr">) with their boxes; title_block its region and words; scale
  nets         electrical drawings (01 functional, 02 schematic, 09 wiring): a first pass at connectivity: the
               straight horizontal / vertical wire runs joined where they meet (crossings without a dot are kept
               apart), each group's length, ends and the words its ends touch
and the section "## Vectors (traced)" of the drawing's note (<file>.md; in a module folder <M>/OCR/<file>.md), put
before "## Full text" (refresh_notes.py rewrites from there) or "## Contents (JSON)"; the rest of the note is left
alone. Positions are millimetres in the CAD files' frame (x right, y up from the sheet's lower-left corner), to
0.1 mm. Drawings and PDF pages in the training set (extractors/training/drawings.json, pages.json) with no trace are
traced first by running trace_drawings.py (--only per file when ten or fewer, else one run over everything); drawings
in the tree that are not in the training set are only counted (make_training.py takes them in). Sidecars are written
in parallel (TRACE_JOBS processes, default 6).

Reads:   ROOT/_catalog/traces/*.json, ROOT/_traces/*.svg, ROOT/extractors/training/drawings.json and pages.json;
         DB tables traces, trace_pages, files
Writes:  "<name> (traced).json" beside each traced drawing under ROOT; the drawings' notes (their Vectors section);
         through trace_drawings.py: new traces
Status:  active (run_all.sh, with the OCR venv's python)
Rerun:   incremental: a sidecar newer than its trace and of this VERSION is kept (--force writes all again); notes are
         rewritten only when their section changes
Needs:   numpy; trace_drawings.py's own needs when something is left to trace (use the OCR venv:
         2026/extractors/ocr_tool/venv-gpu/bin/python, as run_all.sh does)

DB is the timeline database (tools/pipeline/wbs_timeline.db). ROOT is the archive working tree, WBSps.ca/2026
(run_all.sh: tools/pipeline/../../2026): the trace keys and dest paths are relative to it.

Usage:
    python3 tools/pipeline/make_curve_notes.py --help
    2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/make_curve_notes.py tools/pipeline/wbs_timeline.db 2026
    ... make_curve_notes.py DB 2026 --only "M751"     # only drawings whose path holds M751
    ... make_curve_notes.py DB 2026 --no-trace        # do not start trace_drawings.py, only count what is untraced
    ... make_curve_notes.py DB 2026 --force           # write every sidecar again

Tutorial:
    1. Run trace_drawings.py first (run_all.sh does); this then traces only what is still missing.
    2. Try one drawing with --only <part of its path> and look at its "(traced).json" and its note's Vectors section.
    3. After changing what a sidecar holds, bump VERSION in this file so every sidecar is written again.
    4. Read the last line: traces explained, failures, sidecars, notes updated, seconds.

Related: tools/pipeline/trace_drawings.py, tools/pipeline/make_training.py, tools/pipeline/refresh_notes.py,
         tools/pipeline/make_contents.py, tools/module_layout.py, tools/pipeline/run_all.sh
"""
import argparse
import glob
import json
import math
import os
import re
import sqlite3
import subprocess
import sys
import time
from multiprocessing import Pool
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import note_for   # module files: note in <M>/OCR/, files in kind folders; elsewhere beside the file

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = TRACES = ''   # set by setup(): the archive working tree and its _traces/
VERSION = 1            # bump to write every sidecar again
HEAD = '## Vectors (traced)'
SECTION = re.compile(r'\n## Vectors \(traced\)\n.*?(?=\n## |\Z)', re.S)
SHEET_MM = {'A': 279.4, 'B': 431.8, 'C': 558.8, 'D': 863.6}   # long side, as traceCad.ts
TYPES = {'01': 'functional', '02': 'schematic', '03': 'mechanical', '04': 'layout', '05': 'assembly', '06': 'component layout',
         '07': 'artwork', '08': 'parts list', '09': 'wiring'}
ELECTRICAL = {'01', '02', '09'}
DRAW = re.compile(r'(?<![\dA-Z])([A-D] ?)?((?:\d{1,2}-)?\d{2,6})[-_ .](0[1-9])[-_ .](\d{3})(?!\d)')   # make_training.py
SHEETS = ('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.bmp', '.pdf')
PAGE = re.compile(r'#p(\d+)$')


def setup(root):
    """Point the module at the archive working tree (also run in each worker process)."""
    global ROOT, TRACES
    ROOT = root
    TRACES = os.path.join(ROOT, '_traces')


def split_key(key):
    """'<path>#p3' → ('<path>', 3); a single sheet → ('<path>', None)."""
    m = PAGE.search(key)
    return (key[:m.start()], int(m.group(1))) if m else (key, None)


def sidecar(key):
    path, page = split_key(key)
    return os.path.join(ROOT, os.path.splitext(path)[0] + (f' p{page}' if page else '') + ' (traced).json')


# ---- reading the trace ------------------------------------------------------------------------------------------

def attr(tag, k):
    m = re.search(r'\s' + k + r'="([^"]*)"', tag)
    return m.group(1) if m else ''


def outline_rings(d):
    """Outline path data (M L Q Z) → rings: (points incl. each curve's midpoint, straight [n, px], curved [n, px])."""
    import numpy as np
    out, ring, sl, cl, cmd, cur = [], [], [0, 0.], [0, 0.], '', None
    tok = re.findall(r'[MLQZ]|-?\d*\.?\d+', d)
    i = 0

    def close():
        if len(ring) > 2:
            out.append((np.array(ring), sl[:], cl[:]))
    while i < len(tok):
        t = tok[i]
        if t in 'MLQZ':
            cmd = t
            i += 1
            if cmd == 'Z':
                if ring and cur is not None and ring[0] != cur:
                    sl[0] += 1; sl[1] += math.dist(cur, ring[0])
                close(); ring, sl, cl, cur = [], [0, 0.], [0, 0.], None
            continue
        if cmd == 'M':
            close(); ring, sl, cl = [], [0, 0.], [0, 0.]
            cur = (float(tok[i]), float(tok[i + 1])); ring.append(cur); i += 2; cmd = 'L'
        elif cmd == 'L':
            p = (float(tok[i]), float(tok[i + 1])); sl[0] += 1; sl[1] += math.dist(cur, p); ring.append(p); cur = p; i += 2
        elif cmd == 'Q':
            c, p = (float(tok[i]), float(tok[i + 1])), (float(tok[i + 2]), float(tok[i + 3]))
            m = (.25 * cur[0] + .5 * c[0] + .25 * p[0], .25 * cur[1] + .5 * c[1] + .25 * p[1])
            cl[0] += 1; cl[1] += math.dist(cur, m) + math.dist(m, p); ring += [m, p]; cur = p; i += 4
        else:
            i += 1
    close()
    return out


def read_trace(svg):
    s = open(svg, encoding='utf-8').read()
    root = re.search(r'<svg\b[^>]*>', s).group(0)
    vb = [float(v) for v in attr(root, 'viewBox').split()]
    facts = {k: attr(root, 'data-' + k) for k in re.findall(r'\sdata-([\w-]+)=', root)}
    rings = {c: [] for c in ('line', 'text', 'tb')}
    for c, d in re.findall(r'<path class="(line|text|tb)" d="([^"]*)"', s):
        rings[c] += outline_rings(d)
    lines = {c: [] for c in ('line', 'text', 'tb')}
    for c, d in re.findall(r'<path class="cl-(line|text|tb)" d="([^"]*)"', s):
        for part in d.split('M')[1:]:
            pts = [tuple(map(float, p.split())) for p in part.split('L') if p.strip()]
            if len(pts) >= 2:
                lines[c].append(pts)
    blocks = []
    for tag in re.findall(r'<rect class="block"[^>]*>', s):
        x, y = float(attr(tag, 'x')), float(attr(tag, 'y'))
        blocks.append([x, y, x + float(attr(tag, 'width')), y + float(attr(tag, 'height'))])
    from xml.sax.saxutils import unescape
    words = []
    for tag, t in re.findall(r'<text class="ocr"([^>]*)>([^<]*)</text>', s):
        x, y, fs, w = (float(attr(tag, k) or 0) for k in ('x', 'y', 'font-size', 'textLength'))
        words.append([x, y - fs / .9, x + w, y, unescape(t, {'&quot;': '"', '&apos;': "'"})])
    return vb[2], vb[3], facts, rings, lines, blocks, words


# ---- geometry ---------------------------------------------------------------------------------------------------

def fit_circle(p):
    """Least-squares circle (Kåsa) through points → (cx, cy, r, rms) or None."""
    import numpy as np
    x, y = p[:, 0], p[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(p))]
    try:
        (cx, cy, c), *_ = np.linalg.lstsq(A, x * x + y * y, rcond=None)
    except np.linalg.LinAlgError:
        return None
    r2 = c + cx * cx + cy * cy
    if r2 <= 0:
        return None
    r = math.sqrt(r2)
    return cx, cy, r, float(np.sqrt(np.mean((np.hypot(x - cx, y - cy) - r) ** 2)))


def span_of(p, cx, cy):
    """Degrees of the circle the points cover (by the largest gap between their angles)."""
    import numpy as np
    a = np.sort(np.arctan2(p[:, 1] - cy, p[:, 0] - cx))
    gaps = np.diff(np.r_[a, a[0] + 2 * math.pi])
    return math.degrees(2 * math.pi - gaps.max()), math.degrees(a[(np.argmax(gaps) + 1) % len(a)])


def on_circle(p, f):
    """Every vertex and every chord's middle on the circle (a polygon's corners alone can sit on one)."""
    import numpy as np
    cx, cy, r, rms = f
    if rms > max(.9, .05 * r):
        return False
    mid = (p[1:] + p[:-1]) / 2
    return float(np.abs(np.hypot(mid[:, 0] - cx, mid[:, 1] - cy) - r).max()) <= max(2., .04 * r)


def arcs_in(pts, big):
    """A centre line's curved runs: consecutive vertices turning the same way, 4°–75° each, fitting a circle.
    → [(cx, cy, r, span°, start°, segment indices)]."""
    import numpy as np
    p = np.array(pts)
    if len(p) < 4:
        return []
    closed = math.dist(pts[0], pts[-1]) <= 2.5
    if closed and len(p) >= 6:   # a whole loop: a circle?
        f = fit_circle(p)
        if f and 3 <= f[2] <= big and on_circle(p, f):
            sp, st = span_of(p, f[0], f[1])
            if sp >= 300:
                return [(f[0], f[1], f[2], 360., 0., list(range(len(p) - 1)))]
    v = np.diff(p, axis=0)
    ang = np.arctan2(v[:, 1], v[:, 0])
    turn = (np.diff(ang) + math.pi) % (2 * math.pi) - math.pi
    ok = (np.abs(turn) >= math.radians(4)) & (np.abs(turn) <= math.radians(75))
    out, i, n = [], 0, len(turn)
    while i < n:
        if not ok[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and ok[j + 1] and np.sign(turn[j + 1]) == np.sign(turn[i]):
            j += 1
        # turns i..j: vertices i+1..j+1 bend, segments i..j+1, points i..j+2
        if j - i + 1 >= 2 and abs(turn[i:j + 1].sum()) >= math.radians(60):
            q = p[i:j + 3]
            f = fit_circle(q)
            if f and 3 <= f[2] <= big and on_circle(q, f):
                sp, st = span_of(q, f[0], f[1])
                out.append((f[0], f[1], f[2], sp, st, list(range(i, j + 2))))
        i = j + 1
    return out


def merge_circles(cands):
    """Candidates (cx, cy, r, span, start, source) on the same centre and radius → one each, spans added."""
    out = []
    for c in sorted(cands, key=lambda c: (-c[3], c[2], c[0], c[1])):
        for o in out:
            if math.dist(c[:2], o['c']) <= max(3, .25 * o['r']) and abs(c[2] - o['r']) <= max(1.5, .12 * o['r']):
                o['span'] = min(360., o['span'] + c[3])
                o['from'].add(c[5])
                break
        else:
            out.append({'c': (c[0], c[1]), 'r': c[2], 'span': c[3], 'start': c[4], 'from': {c[5]}, 'stroke': c[6] if len(c) > 6 else None})
    return out


def boxed(p, x0, y0, x1, y1):
    """A ring that runs the whole of its box's four sides (letters or leads touching it from inside may add more)."""
    import numpy as np
    tol = max(3, .02 * max(x1 - x0, y1 - y0))   # a scan a little askew
    q = np.vstack([p, p[:1]])
    a, b = q[:-1], q[1:]
    for axis, v, lo, hi in ((1, y0, x0, x1), (1, y1, x0, x1), (0, x0, y0, y1), (0, x1, y0, y1)):
        on = (np.abs(a[:, axis] - v) <= tol) & (np.abs(b[:, axis] - v) <= tol)
        iv = np.sort(np.c_[a[on, 1 - axis], b[on, 1 - axis]], axis=1)
        if not len(iv):
            return False
        iv = iv[np.argsort(iv[:, 0])]
        cov, end = 0., lo
        for s0, s1 in iv:
            s0 = max(s0, end)
            if s1 > s0:
                cov += s1 - s0
                end = s1
        if cov < .9 * (hi - lo):
            return False
    return True


def rect_dist(px, py, b):
    return math.hypot(max(b[0] - px, 0, px - b[2]), max(b[1] - py, 0, py - b[3]))


def word_lines(words):
    """OCR words → lines of text: same baseline, close together; [x0, y0, x1, y1, text] in reading order."""
    rows = []
    for w in sorted(words, key=lambda w: (w[1], w[0])):
        h = w[3] - w[1]
        for r in rows:
            rh = r[3] - r[1]
            if abs((r[1] + r[3]) / 2 - (w[1] + w[3]) / 2) <= .5 * max(h, rh) and -h <= w[0] - r[2] <= 1.8 * max(h, rh):
                r[0], r[1], r[2], r[3] = min(r[0], w[0]), min(r[1], w[1]), max(r[2], w[2]), max(r[3], w[3])
                r[4] += ' ' + w[4]
                break
        else:
            rows.append(list(w))
    return sorted(rows, key=lambda r: (round(r[1] / 20), r[0]))


# ---- one trace --------------------------------------------------------------------------------------------------

def explain(svg, rec):
    import numpy as np
    W, H, facts, rings, lines, blocks, words = read_trace(svg)
    size = (facts.get('size') or '').upper()
    k = SHEET_MM.get(size, SHEET_MM['B']) / max(W, H)
    X = lambda x: round(x * k, 1)
    Y = lambda y: round((H - y) * k, 1)
    L = lambda px: round(px * k, 1)
    box = lambda b: [X(b[0]), Y(b[3]), X(b[2]), Y(b[1])]   # [x0, y0, x1, y1], y up
    dtype = facts.get('dtype') or (rec or {}).get('dtype') or ''
    big = .3 * max(W, H)
    data = {'version': VERSION, 'trace': '_traces/' + os.path.basename(svg),
            'sheet': {'number': facts.get('number', ''), 'title': facts.get('title', ''), 'dtype': dtype, 'type': TYPES.get(dtype, ''),
                      'size': size or 'B', 'size_assumed': size not in SHEET_MM, 'rotate': int(float(facts.get('rotate') or 0)),
                      'px': [round(W), round(H)], 'mm': [L(W), L(H)], 'mm_per_px': round(k, 5)},
            'units': 'mm; x right, y up from the sheet\'s lower-left corner (as in the (traced).dxf)'}
    extra = {f: v for f, v in facts.items() if f not in ('number', 'title', 'dtype', 'size', 'rotate', 'traced')}
    if extra:
        data['sheet']['facts'] = extra
    # extent of the ink
    allp = [r[0] for c in rings for r in rings[c]]
    if allp:
        a = np.concatenate(allp)
        data['bbox'] = box([a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()])
    # outlines
    data['outlines'] = {c: {'rings': len(rs), 'straight': {'n': sum(r[1][0] for r in rs), 'mm': L(sum(r[1][1] for r in rs))},
                            'curved': {'n': sum(r[2][0] for r in rs), 'mm': L(sum(r[2][1] for r in rs))}} for c, rs in rings.items() if rs}
    # centre lines: straight vs curved, orientation
    cands, cl = [], {}
    orient = {o: [0, 0.] for o in ('horizontal', 'vertical', 'diagonal')}
    segs = []   # (x0, y0, x1, y1, layer, orientation, curved)
    closed = 0
    for c, pls in lines.items():
        st, cu = [0, 0.], [0, 0.]
        for pts in pls:
            arcs = arcs_in(pts, big) if c == 'line' and len(pts) >= 4 else []   # symbols, holes, pins: not lettering
            bent = set(i for a in arcs for i in a[5])
            cands += [a[:5] + ('centre line',) for a in arcs]
            closed += len(pts) > 2 and math.dist(pts[0], pts[-1]) <= 2.5
            for i in range(len(pts) - 1):
                (x0, y0), (x1, y1) = pts[i], pts[i + 1]
                d = math.hypot(x1 - x0, y1 - y0)
                if i in bent:
                    cu[0] += 1; cu[1] += d
                    segs.append((x0, y0, x1, y1, c, 'curve', True))
                    continue
                st[0] += 1; st[1] += d
                a = abs(math.degrees(math.atan2(y1 - y0, x1 - x0))) % 180
                o = 'horizontal' if min(a, 180 - a) <= 5 else 'vertical' if abs(a - 90) <= 5 else 'diagonal'
                orient[o][0] += 1; orient[o][1] += d
                segs.append((x0, y0, x1, y1, c, o, False))
        if pls:
            cl[c] = {'paths': len(pls), 'straight': {'n': st[0], 'mm': L(st[1])}, 'curved': {'n': cu[0], 'mm': L(cu[1])}}
    if cl:
        data['centre_lines'] = {'layers': cl, 'closed_paths': int(closed),
                                'orientation': {o: {'n': v[0], 'mm': L(v[1])} for o, v in orient.items()},
                                'note': 'straight runs by direction (within 5°); curved = runs that fit a circle'}
    # outline rings: circles (a stroked circle is two concentric rings), filled dots, boxes
    oc, dots, boxes = [], [], []
    lr = rings['line']
    rb = np.array([[r[0][:, 0].min(), r[0][:, 1].min(), r[0][:, 0].max(), r[0][:, 1].max()] for r in lr]) if lr else np.zeros((0, 4))
    for idx, (p, _, _) in enumerate(lr):
        x0, y0, x1, y1 = rb[idx]
        w, h = x1 - x0, y1 - y0
        if len(p) < 6 or max(w, h) < 3 or max(w, h) > 2 * big:
            continue
        if min(w, h) >= 2 / k and max(w, h) / max(min(w, h), 1) < 30 and boxed(p, x0, y0, x1, y1):   # a rectangle
            boxes.append([x0, y0, x1, y1])
            continue
        if min(w, h) / max(w, h) < .8:
            continue
        f = fit_circle(p)
        if not f or f[3] > max(.8, .07 * f[2]) or span_of(p, f[0], f[1])[0] < 300:
            continue
        inner = ((rb[:, 0] > x0) & (rb[:, 1] > y0) & (rb[:, 2] < x1) & (rb[:, 3] < y1)).any()
        oc.append((f[0], f[1], f[2], idx, inner))
    used = set()
    for i, a in enumerate(oc):   # concentric pairs: one stroked circle at the stroke's middle
        if i in used:
            continue
        for j in range(i + 1, len(oc)):
            b = oc[j]
            if j not in used and math.dist(a[:2], b[:2]) <= max(1.5, .1 * max(a[2], b[2])) and abs(a[2] - b[2]) <= max(4, .4 * max(a[2], b[2])):
                used |= {i, j}
                cands.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2, 360., 0., 'outline', abs(a[2] - b[2])))
                break
    for i, a in enumerate(oc):
        if i in used:
            continue
        if not a[4] and .3 / k <= a[2] <= 1.6 / k:   # small, nothing inside: a filled dot, unless its centre line rings it
            if any(math.dist(a[:2], c[:2]) <= max(2, .6 * a[2]) and c[2] >= .5 * a[2] for c in cands if c[5] == 'centre line'):
                cands.append((a[0], a[1], a[2], 360., 0., 'outline (one edge)'))
            else:
                dots.append(a[:3])
        elif a[2] > 1.6 / k or a[4]:
            cands.append((a[0], a[1], a[2], 360., 0., 'outline (one edge)'))
    circles = merge_circles(cands)
    circles.sort(key=lambda o: (-o['r'], o['c'][1], o['c'][0]))
    data['circles'] = [dict({'c': [X(o['c'][0]), Y(o['c'][1])], 'r': L(o['r']), 'kind': 'circle' if o['span'] >= 270 else 'arc',
                             'span': round(o['span']), 'from': sorted(o['from'])},
                            **({'start': round(-o['start']) % 360} if o['span'] < 270 else {}),
                            **({'stroke': L(o['stroke'])} if o.get('stroke') else {})) for o in circles]
    # the title block: around its words (the training set), or the tb layer
    tb = None
    if rec and rec.get('title_block'):
        t = rec['title_block']
        tb = [t[0] * W, t[1] * H, t[2] * W, t[3] * H]
    elif rings['tb']:
        a = np.concatenate([r[0] for r in rings['tb']])
        tb = [a[:, 0].min(), a[:, 1].min(), a[:, 0].max(), a[:, 1].max()]
    # boxes: the blocks, rectangles ringed by ink (outer and inner edge of one box kept once)
    allb = [(b, 'block') for b in blocks] + [(b, 'ring') for b in sorted(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]))]
    kept = []
    for b, src in allb:
        tol = max(6, .05 * min(b[2] - b[0], b[3] - b[1]))
        if any(all(abs(b[i] - o[0][i]) <= tol for i in range(4)) for o in kept):
            continue
        kept.append((b, src))
    data['boxes'] = []
    for b, src in sorted(kept, key=lambda o: (o[0][1], o[0][0])):
        inside = [w[4] for w in sorted(words, key=lambda w: (w[1], w[0])) if b[0] <= (w[0] + w[2]) / 2 <= b[2] and b[1] <= (w[1] + w[3]) / 2 <= b[3]]
        itb = bool(tb) and b[0] >= tb[0] - 4 and b[1] >= tb[1] - 4 and b[2] <= tb[2] + 4 and b[3] <= tb[3] + 4
        data['boxes'].append(dict({'mm': box(b), 'w': L(b[2] - b[0]), 'h': L(b[3] - b[1]), 'from': src}, **({'words': inside} if inside else {}),
                                  **({'in_title_block': True} if itb else {})))
    # words, title block, scale
    rows = word_lines(words)
    data['text'] = {'words': len(words), 'lines': [{'mm': box(r), 'text': r[4]} for r in rows]}
    if not words:
        data['text']['note'] = 'no OCR words typed in (the sheet was read turned, or no words were found)'
    if tb:
        data['title_block'] = {'mm': box(tb), 'from': 'title-block words (training set)' if rec and rec.get('title_block') else 'tb layer',
                               'text': [r[4] for r in rows if tb[0] - 2 <= (r[0] + r[2]) / 2 <= tb[2] + 2 and tb[1] - 2 <= (r[1] + r[3]) / 2 <= tb[3] + 2]}
    for r in rows:
        m = re.search(r'\bSCALE\b[\s:.]*(.*)', r[4], re.I)
        if m:
            data['text']['scale'] = m.group(1).strip() or None
            break
    # junction dots and how many centre lines end there
    if dots:
        ends = np.array([p for pls in lines.values() for pts in pls for p in (pts[0], pts[-1])]) if any(lines.values()) else np.zeros((0, 2))
        data['dots'] = [{'c': [X(cx), Y(cy)], 'r': L(r), 'lines': int((np.hypot(ends[:, 0] - cx, ends[:, 1] - cy) <= r + 3).sum()) if len(ends) else 0}
                        for cx, cy, r in sorted(dots, key=lambda d: (d[1], d[0]))]
    else:
        data['dots'] = []
    if dtype in ELECTRICAL and segs:
        data['nets'] = nets(segs, dots, words, tb, W, H, k, box)
    data['summary'] = summary(data)
    return data


def nets(segs, dots, words, tb, W, H, k, box):
    """Wire groups: the straight horizontal / vertical runs of the line layer, joined at shared ends; a four-way meeting
    with no dot is a crossing (its two straight-through pairs kept apart). Not the title block, not the sheet's edges."""
    import numpy as np
    from scipy.spatial import cKDTree
    e = .03 * max(W, H)
    edge = lambda s: (min(s[0], s[2]) > W - e or max(s[0], s[2]) < e) if s[5] == 'vertical' else (min(s[1], s[3]) > H - e or max(s[1], s[3]) < e)
    in_tb = lambda s: tb and tb[0] <= (s[0] + s[2]) / 2 <= tb[2] and tb[1] <= (s[1] + s[3]) / 2 <= tb[3]
    wires = [s for s in segs if s[4] == 'line' and s[5] in ('horizontal', 'vertical') and math.hypot(s[2] - s[0], s[3] - s[1]) * k >= .8
             and not edge(s) and not in_tb(s)]
    if not wires:
        return {'groups': 0, 'list': []}
    ends = np.array([(s[0], s[1]) for s in wires] + [(s[2], s[3]) for s in wires])
    n = len(wires)
    tree = cKDTree(ends)
    node = list(range(2 * n))   # end → node (ends within 2.5 px are one node)

    def find(a, par):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    for a, b in sorted(tree.query_pairs(2.5)):
        ra, rb_ = find(a, node), find(b, node)
        if ra != rb_:
            node[max(ra, rb_)] = min(ra, rb_)
    at = {}
    for e in range(2 * n):
        at.setdefault(find(e, node), []).append(e)
    dot_xy = np.array([d[:2] for d in dots]) if dots else np.zeros((0, 2))
    dot_r = np.array([d[2] for d in dots]) if dots else np.zeros(0)
    seg = list(range(n))   # wire → group
    joined = 0
    for nd, es in at.items():
        p = ends[nd]
        dotted = bool(len(dot_xy)) and (np.hypot(dot_xy[:, 0] - p[0], dot_xy[:, 1] - p[1]) <= dot_r + 3).any()
        ws = [e % n for e in es]
        if len(ws) == 4 and not dotted:
            hz = [w for w in ws if wires[w][5] == 'horizontal']
            vt = [w for w in ws if wires[w][5] == 'vertical']
            if len(hz) == 2 and len(vt) == 2:   # a crossing
                pairs = [hz, vt]
            else:
                pairs = [ws]
        else:
            pairs = [ws]
        joined += dotted
        for grp in pairs:
            for w in grp[1:]:
                ra, rb_ = find(grp[0], seg), find(w, seg)
                if ra != rb_:
                    seg[max(ra, rb_)] = min(ra, rb_)
    groups = {}
    for w in range(n):
        groups.setdefault(find(w, seg), []).append(w)
    deg = {nd: len(es) for nd, es in at.items()}
    wb = words
    out, frames = [], 0
    for ws in groups.values():
        length = sum(math.hypot(wires[w][2] - wires[w][0], wires[w][3] - wires[w][1]) for w in ws)
        if length * k < 5:
            continue
        pts = np.array([(wires[w][0], wires[w][1]) for w in ws] + [(wires[w][2], wires[w][3]) for w in ws])
        bw, bh = np.ptp(pts[:, 0]), np.ptp(pts[:, 1])
        if min(bw, bh) * k <= 3 and (bw >= .6 * W or bh >= .6 * H):   # the sheet's frame or the scan's edge
            frames += 1
            continue
        free = [ends[find(e, node)] for w in ws for e in (w, w + n) if deg[find(e, node)] == 1]
        labels = []
        for x, y in free:
            for b in wb:
                if rect_dist(x, y, b) <= max(5 / k, 1.5 * (b[3] - b[1])) and b[4] not in labels:
                    labels.append(b[4])
        out.append({'mm': round(length * k, 1), 'runs': len(ws), 'ends': len(free),
                    'bbox': box([pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()]), 'labels': labels})
    out.sort(key=lambda g: (-g['mm'], g['bbox']))
    return {'groups': len(out), 'wire_runs': n, 'dotted_junctions': int(joined),
            'note': 'first pass: horizontal / vertical centre-line runs of 0.8 mm or more, joined end to end; groups under 5 mm left out; '
                    'components (diagonal or curved ink) separate groups; labels are OCR words within 5 mm of a free end; '
                    'long straight lines along the frame left out',
            'list': out}


def mm(v):
    v = abs(v) if abs(v) < .05 else v
    return f'{v:,.0f} mm' if v >= 100 else f'{v:.1f} mm'


def summary(d):
    """The note's lines for one trace."""
    s = d['sheet']
    out = [f"- **Sheet:** {s['type'] or 'drawing'} {s['number']}".rstrip() + f", size {s['size']}{' (assumed)' if s['size_assumed'] else ''}"
           f" {s['mm'][0]:.0f} × {s['mm'][1]:.0f} mm, {s['px'][0]} × {s['px'][1]} px traced ({s['mm_per_px']:.3f} mm/px)"
           + (f", turned {s['rotate']}°" if s['rotate'] else '') + (f"; scale {d['text']['scale']}" if d['text'].get('scale') else '')]
    if d.get('bbox'):
        b = d['bbox']
        out.append(f'- **Ink extent:** {max(0, b[0]):.0f}–{b[2]:.0f} mm across, {max(0, b[1]):.0f}–{b[3]:.0f} mm up')
    o = d['outlines']
    if o:
        out.append('- **Outlines:** ' + '; '.join(f"{c} {v['rings']:,} rings, {v['straight']['n']:,} straight ({mm(v['straight']['mm'])}) / "
                                                    f"{v['curved']['n']:,} curved ({mm(v['curved']['mm'])})" for c, v in o.items()))
    c = d.get('centre_lines')
    if c:
        st = sum(v['straight']['mm'] for v in c['layers'].values())
        cu = sum(v['curved']['mm'] for v in c['layers'].values())
        n = sum(v['paths'] for v in c['layers'].values())
        ori = c['orientation']
        out.append(f"- **Centre lines:** {n:,} paths ({c['closed_paths']:,} closed); straight {mm(st)}, curved {mm(cu)}; "
                   f"horizontal {mm(ori['horizontal']['mm'])}, vertical {mm(ori['vertical']['mm'])}, diagonal {mm(ori['diagonal']['mm'])}")
    ci = d['circles']
    if ci:
        full = [x for x in ci if x['kind'] == 'circle']
        ex = ', '.join(f"r {x['r']} @ ({x['c'][0]}, {x['c'][1]})" for x in full[:4])
        out.append(f"- **Circles and arcs:** {len(full)} circles, {len(ci) - len(full)} arcs" + (f"; largest {ex}" if ex else ''))
    if d['boxes']:
        named = [b for b in d['boxes'] if b.get('words') and not b.get('in_title_block')]
        ntb = sum(1 for b in d['boxes'] if b.get('in_title_block'))
        out.append(f"- **Closed boxes:** {len(d['boxes'])}" + (f" ({ntb} in the title block)" if ntb else '') +
                   ("; named: " + '; '.join(' '.join(b['words'])[:40] for b in named[:12]) if named else ''))
    if d['dots']:
        out.append(f"- **Dots (junctions):** {len(d['dots'])}")
    t = d['text']
    if t['words']:
        out.append(f"- **Words (OCR):** {t['words']} in {len(t['lines'])} lines: " + ' · '.join(x['text'] for x in t['lines'][:12])[:300])
    if d.get('title_block'):
        tb = d['title_block']
        out.append(f"- **Title block:** ({tb['mm'][0]:.0f}, {tb['mm'][1]:.0f})–({tb['mm'][2]:.0f}, {tb['mm'][3]:.0f}) mm" +
                   (': ' + ' · '.join(tb['text'])[:200] if tb['text'] else ''))
    nt = d.get('nets')
    if nt and nt['groups']:
        lab = [g for g in nt['list'] if g['labels']][:5]
        out.append(f"- **Wiring (first pass):** {nt['groups']} connected wire groups from {nt['wire_runs']:,} runs" +
                   (f", {nt['dotted_junctions']} dotted junctions" if nt['dotted_junctions'] else '') +
                   ('; labelled ends: ' + '; '.join(f"{g['mm']:.0f} mm → " + ', '.join(g['labels'][:4]) for g in lab) if lab else ''))
    return out


# ---- the run ----------------------------------------------------------------------------------------------------

def dumps(o, ind=''):
    """JSON a person can read: anything short on one line (a circle, a box, a word line), the rest opened up."""
    one = json.dumps(o, ensure_ascii=False, separators=(', ', ': '))
    if len(one) <= 140 or not isinstance(o, (dict, list)) or not o:
        return one
    i2 = ind + ' '
    if isinstance(o, dict):
        return '{\n' + ',\n'.join(f'{i2}{json.dumps(k, ensure_ascii=False)}: {dumps(v, i2)}' for k, v in o.items()) + '\n' + ind + '}'
    return '[\n' + ',\n'.join(i2 + dumps(v, i2) for v in o) + '\n' + ind + ']'


def job(a):
    sha16, keys, rec = a
    try:
        data = explain(os.path.join(TRACES, sha16 + '.svg'), rec)
    except Exception as e:   # one bad trace: reported and skipped, the rest go on
        return sha16, keys, None, f'{type(e).__name__}: {e}'
    for key in keys:
        path, page = split_key(key)
        d = dict({'drawing': path}, **({'page': page} if page else {}), **data)
        with open(sidecar(key), 'w', encoding='utf-8') as f:
            f.write(dumps(d) + '\n')
    return sha16, keys, True, None


def put_note(path, pages):
    """Replace (or add) the note's "Vectors (traced)" section from the sidecars of its pages."""
    note = note_for(os.path.join(ROOT, path))   # a module drawing's note is in <M>/OCR/, its sidecar beside the drawing
    try:
        text = open(note, encoding='utf-8').read()
    except OSError:
        return False
    lines = [HEAD, '']
    for page, key in sorted(pages, key=lambda p: p[0] or 0):
        try:
            d = json.load(open(sidecar(key), encoding='utf-8'))
        except (OSError, ValueError):
            continue
        if page:
            lines += [f'### Page {page}', '']
        js = os.path.basename(sidecar(key))
        rel = os.path.relpath(sidecar(key), os.path.dirname(note)).replace(os.sep, '/')   # from the note's own folder
        cad = [os.path.basename(f) for f in sorted(glob.glob(glob.escape(sidecar(key)[:-5]) + '.*')) if not f.endswith('.json')]
        lines += d['summary'] + ['', f'Every curve, box, word and wire group: [{js}]({quote(rel)})' +
                                 (' (the CAD file' + 's' * (len(cad) > 1) + ': ' + ', '.join(f'`{c}`' for c in cad) + ').' if cad else '.'), '']
    new = '\n'.join(lines).rstrip('\n') + '\n'
    body = SECTION.sub('', text)
    for mark in ('\n## Full text\n', '\n## Contents (JSON)\n'):
        i = body.find(mark)
        if i >= 0:
            out = body[:i].rstrip('\n') + '\n\n' + new + body[i:]
            break
    else:
        out = body.rstrip('\n') + '\n\n' + new
    if out != text:
        open(note, 'w', encoding='utf-8').write(out)
        return True
    return False


def load_index():
    idx = {}
    for f in sorted(glob.glob(os.path.join(ROOT, '_catalog', 'traces', '*.json'))):
        idx.update(json.load(open(f, encoding='utf-8')))
    return idx


def fresh(key, sha16):
    try:
        if os.path.getmtime(sidecar(key)) < os.path.getmtime(os.path.join(TRACES, sha16 + '.svg')):
            return False
        with open(sidecar(key), encoding='utf-8') as f:
            return f'"version": {VERSION},' in f.read(1000)
    except OSError:
        return False


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('db', help='the timeline database (tools/pipeline/wbs_timeline.db)')
    ap.add_argument('root', help='the archive working tree (WBSps.ca/2026)')
    ap.add_argument('--only', metavar='PATH-SUBSTRING', help='only drawings whose path holds this text')
    ap.add_argument('--force', action='store_true', help='write every sidecar again, fresh or not')
    ap.add_argument('--no-trace', action='store_true', help='do not run trace_drawings.py; only count what is untraced')
    a = ap.parse_args()
    DB = a.db
    setup(os.path.abspath(a.root))
    TRAIN = os.path.join(ROOT, 'extractors', 'training', 'drawings.json')
    PAGES = os.path.join(ROOT, 'extractors', 'training', 'pages.json')   # PDF pages (make_training.py)
    t0 = time.time()
    only, force = a.only, a.force
    rec_of = {}   # "<path>" or "<path>#p<N>" → its training record
    for f in (TRAIN, PAGES):
        for r in json.load(open(f, encoding='utf-8')) if os.path.exists(f) else []:
            rec_of[r['path'] + (f"#p{int(r['page'])}" if r.get('page') else '')] = r
    idx = load_index()
    # 1. drawings and PDF pages with no trace: traced first
    con = sqlite3.connect(DB, timeout=120)
    have = {t for (t,) in con.execute("SELECT name FROM sqlite_master")}
    failed = dict(con.execute("SELECT dest, info FROM traces WHERE made = ''")) if 'traces' in have else {}
    if 'trace_pages' in have:
        failed.update({f'{d}#p{p}': i for d, p, i in con.execute("SELECT dest, page, info FROM trace_pages WHERE made = ''")})
    missing = [k for k in rec_of if k not in idx and (not only or only in k) and os.path.exists(os.path.join(ROOT, split_key(k)[0]))]
    retry = [k for k in missing if k not in failed]
    if len(missing) > len(retry):
        print(f'{len(missing) - len(retry)} untraceable (trace_drawings.py failed), e.g.', next(k for k in missing if k in failed))
    if retry and a.no_trace:
        print(f'{len(retry)} drawings / PDF pages with no trace yet (--no-trace: left for trace_drawings.py)', flush=True)
    elif retry:
        files = sorted({split_key(k)[0] for k in retry})
        print(f'{len(retry)} drawings / PDF pages with no trace: tracing', flush=True)
        for extra in ([['--only', f] for f in files] if len(files) <= 10 else [[]]):   # few: one at a time; many: one run over all
            subprocess.run([sys.executable, os.path.join(HERE, 'trace_drawings.py'), DB] + extra)
        idx = load_index()
    # drawings in the tree that the training set does not have (make_training.py takes them in)
    known = {split_key(k)[0] for k in list(idx) + list(rec_of)}
    tree = [d for (d,) in con.execute('SELECT dest FROM files') if d.lower().endswith(SHEETS) and DRAW.search(os.path.basename(d))
            and d not in known]
    if tree:
        print(f'{len(tree)} drawings in the tree are not in the training set (make_training.py), so not traced; e.g. {tree[0]}')
    # 2. a sidecar for every trace
    by_sha = {}
    for key, (sha16, made) in idx.items():
        if key.endswith('#pages') or only and only not in key:   # "#pages": a PDF's page list, not a trace
            continue
        if not os.path.exists(os.path.join(TRACES, sha16 + '.svg')) or not os.path.isdir(os.path.dirname(sidecar(key))):
            continue
        by_sha.setdefault(sha16, []).append(key)
    todo = []
    for sha16, keys in sorted(by_sha.items()):
        if force or not all(fresh(k, sha16) for k in keys):
            r = next((rec_of[k] for k in keys if k in rec_of), None)
            todo.append((sha16, sorted(keys), r))
    print(f'{len(by_sha)} traces, {len(todo)} sidecars to write', flush=True)
    bad = 0
    with Pool(int(os.environ.get('TRACE_JOBS', '6')), initializer=setup, initargs=(ROOT,)) as pool:
        for i, (sha16, keys, ok, err) in enumerate(pool.imap_unordered(job, todo, chunksize=4), 1):
            if err:
                bad += 1
                print('skip', keys[0], err, flush=True)
            if i % 250 == 0:
                print(f'sidecars {i}/{len(todo)}', flush=True)
    # 3. the notes
    pages = {}
    for keys in by_sha.values():
        for key in keys:
            path, page = split_key(key)
            if os.path.exists(sidecar(key)):
                pages.setdefault(path, []).append((page, key))
    changed = sum(put_note(p, pg) for p, pg in sorted(pages.items()))
    print(f'curve notes: {len(todo) - bad} traces explained ({bad} failed), {sum(len(v) for v in pages.values())} sidecars, '
          f'{changed} notes updated, {time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
