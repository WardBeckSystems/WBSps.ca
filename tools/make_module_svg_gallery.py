#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""svg.html: every module and its SVGs on one page, with the PODs and R2K modules from their simulator art.

Each module shows its front panel (MECHANICAL/<M> - front panel.svg, from 2026/_catalog/panels via module_extras.py)
or, when it has none, its best traced drawing as a stand-in; folded under it, every traced drawing ("<scan>
(EXTRACTED).svg" beside its scan in SCHEMATICS / MECHANICAL / PINOUTS) and the scans with no traced SVG yet (linked
to viewer.html). Below the modules: every POD (front and rear) and every R2K module, drawn from the simulator art in
each device repo's SIMULATION/assets (siumulation-plugins/_manifest.json "dir"). A search box and a filter (with a
panel / no panel / drawings not traced) work in the page. Every link is relative to where the page is written.

Reads:   the module folders (2026/Modules/<CAT>/<M> links to the clones, tools/modules_home.py) and their kind
         folders; siumulation-plugins/_manifest.json and each SIMULATION/assets/; the PRODUCTS.PODS and
         CONSOLE.MODEL.R2K clones (tools/wbs_home.py)
Writes:  the page, by default Products/Modules/svg.html (or --out PATH)
Status:  broken (its home Products/Modules/ was removed 2026-12-04 with the rest of Products/ and the page with it; it
         refuses the default until the user chooses a new home: pass --out). Fixed 2026-12-06: the POD and R2K
         sections crashed on the many simulator asset folders and read the gone 2026/Products/PODS and Consoles/.
Rerun:   safe: the page is written whole each time
Needs:   standard library

Usage:
    python3 tools/make_module_svg_gallery.py --help
    python3 tools/make_module_svg_gallery.py --dry-run                    # the counts the page would show; nothing written
    python3 tools/make_module_svg_gallery.py --out PAGES/Module-SVGs.html # write the page there (links made relative to it)

Tutorial:
    1. Decide where the page lives on the site (Products/ is gone); pass that path with --out every time.
    2. Run after new panels or traces (tools/make_panels.py, tools/module_extras.py), then the site skin
       (tools/pipeline/page_chrome.py) if the page should wear it.
    3. Open the page: modules with no front panel show "no front panel yet"; use the filter to list them.
    4. Commit the page with an explicit path.

Related: tools/make_panels.py, tools/module_extras.py, tools/modules_home.py, tools/make_symbol_showcase.py
"""
import argparse
import html
import json
import os
import re
import sys
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modules_home  # noqa: E402  the module folders (2026/Modules/<CAT>/<M> -> clones)
import wbs_home  # noqa: E402  where each repo's clone is

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODS = os.path.join(ROOT, 'Products', 'Modules')   # the page's old home (removed 2026-12-04): main() sets both from --out
OUT = os.path.join(MODS, 'svg.html')
SCAN = re.compile(r'\.(jpe?g|png|tiff?|pdf)$', re.I)
DRAWING_KINDS = ('MECHANICAL', 'SCHEMATICS', 'PINOUTS')
e = html.escape


def u(path):
    return quote(path, safe='/()')


def panel_source(svg):
    try:
        with open(svg, encoding='utf-8', errors='replace') as fh:
            head = fh.read(4000)
    except OSError:
        return ''
    m = re.search(r'data-from="([^"]*)"', head)
    return html.unescape(m.group(1)) if m else ''


def module(moddir):
    cat, code = moddir.split(os.sep)[-2:]
    panel = os.path.join(moddir, 'MECHANICAL', f'{code} - front panel.svg')
    traced, untraced = [], []
    for k in DRAWING_KINDS:
        d = os.path.join(moddir, k)
        if not os.path.isdir(d):
            continue
        names = sorted(os.listdir(d))
        svgs = [n for n in names if n.endswith(' (EXTRACTED).svg')]
        for n in svgs:
            traced.append((k, n))
        for n in names:
            if not SCAN.search(n) or '(EXTRACTED)' in n or '(traced)' in n:
                continue
            stem = os.path.splitext(n)[0]
            if not any(s == f'{stem} (EXTRACTED).svg' or re.fullmatch(re.escape(stem) + r' p\d+ \(EXTRACTED\)\.svg', s)
                       for s in svgs):
                untraced.append((k, n))
    src = panel_source(panel) if os.path.exists(panel) else None
    return {'cat': cat, 'code': code, 'real': os.path.realpath(moddir), 'panel': os.path.exists(panel), 'blank': src == 'none',
            'src': src or '', 'traced': traced, 'untraced': untraced}


FRONT = re.compile(r'front ?panel|escutcheon|face ?plate|silk', re.I)


def best_drawing(traced):
    """The traced drawing that best stands in for a missing panel: a front-panel drawing, a mechanical one, then any."""
    return sorted(traced, key=lambda t: (not FRONT.search(t[1]), t[0] != 'MECHANICAL', t[1]))[0]


def card(m):
    """One module's card: its front panel (or a stand-in), the source line, and its drawings folded under it."""
    base = os.path.relpath(m['real'], MODS).replace(os.sep, '/')          # the clone, from this page
    froot = os.path.relpath(m['real'], ROOT).replace(os.sep, '/')         # the clone, from the root viewer
    state = 'blank' if m['blank'] else 'panel' if m['panel'] else 'nopanel'
    if m['panel']:
        fig = (f'<a href="{u(base)}/MECHANICAL/{u(m["code"])}%20-%20front%20panel.svg"><img decoding="async" alt="{e(m["code"])} '
               f'front panel" src="{u(base)}/MECHANICAL/{u(m["code"])}%20-%20front%20panel.svg"></a>')
    elif m['traced']:
        k, n = best_drawing(m['traced'])
        href = f'{u(base)}/{k}/{u(n)}'
        fig = (f'<a href="{href}" class="stand-in" title="{e(n)}"><img loading="lazy" alt="" src="{href}">'
               f'<span>no front panel yet: {"front-panel drawing" if FRONT.search(n) else "a traced drawing"}</span></a>')
    else:
        fig = '<div class="none">no front panel SVG yet</div>'
    src = ''
    if m['src'] and m['src'] != 'none':
        src = f'<small class="src" title="{e(m["src"])}">from {e(os.path.basename(m["src"]))}</small>'
    elif m['blank']:
        src = '<small class="src">no front-panel art in the archive: outline only</small>'
    items = []
    for k, n in m['traced']:
        href = f'{u(base)}/{k}/{u(n)}'
        label = n[:-len(' (EXTRACTED).svg')]
        items.append(f'<li><a href="{href}"><img loading="lazy" alt="" src="{href}"></a><span><small>{k}</small> {e(label)}</span></li>')
    for k, n in m['untraced']:
        items.append(f'<li class="todo"><a href="{u(up(ROOT))}viewer.html?f={u(froot)}/{k}/{u(n)}"><div class="none">not traced yet</div>'
                     f'</a><span><small>{k}</small> {e(n)}</span></li>')
    total = len(m['traced']) + len(m['untraced'])
    drawings = ''
    if total:
        drawings = (f'<details><summary>{len(m["traced"])} of {total} drawings traced</summary>'
                    f'<ul class="dw">{"".join(items)}</ul></details>')
    else:
        drawings = '<small class="src">no drawings</small>'
    untr = ' untraced' if m['untraced'] else ''
    return (f'<section class="mod {state}{untr}" data-name="{e(m["code"].lower())} {e(m["cat"].lower())}">'
            f'<h3><a href="{u(base)}/">{e(m["code"])}</a></h3>'
            f'<figure>{fig}</figure>{src}{drawings}</section>')


def up(d):
    """The folder d as a relative prefix from the page ('../../', '' when it is the page's own folder)."""
    r = os.path.relpath(d, MODS).replace(os.sep, '/')
    return '' if r == '.' else r + '/'


_assets = None


def asset_dirs():
    """The simulator art folders: each device repo's SIMULATION/assets/ (siumulation-plugins/_manifest.json "dir")."""
    global _assets
    if _assets is None:
        with open(os.path.join(ROOT, 'siumulation-plugins', '_manifest.json'), encoding='utf-8') as fh:
            manifest = json.load(fh)
        _assets = sorted({os.path.join(ROOT, e['dir'], 'assets') for e in manifest if e.get('dir')})
        _assets = [d for d in _assets if os.path.isdir(d)]
    return _assets


def asset_names():
    """Every simulator art file name, across all the asset folders."""
    return sorted({n for d in asset_dirs() for n in os.listdir(d)})


R2K = ['R201', 'R202', 'R203', 'R204', 'R205', 'R206', 'R206A', 'R207', 'R208', 'R209', 'R209A', 'R210', 'R221', 'R241',
       'R248', 'R251', 'R252', 'R254', 'R257', 'METERBRIDGE']


def natural(code):
    return [int(t) if t.isdigit() else t for t in re.split(r'(\d+)', code)]


def product_card(code, link, faces, note=''):
    """A POD or R2K module: its faces (front, rear …) from the simulator art in its repo's SIMULATION/assets."""
    imgs = []
    for label, name in faces:
        art = next((os.path.join(d, name) for d in asset_dirs() if os.path.exists(os.path.join(d, name))), None)
        if art:
            href = u(os.path.relpath(art, os.path.dirname(OUT)))
            imgs.append(f'<a href="{href}" title="{e(label)}"><img decoding="async" alt="{e(code)} {e(label)}" src="{href}"></a>'
                        f'<small>{e(label)}</small>')
    state = 'panel' if imgs else 'nopanel'
    fig = ''.join(imgs) or '<div class="none">no panel SVG yet</div>'
    head = f'<a href="{link}">{e(code)}</a>' if link else e(code)
    return (f'<section class="mod prod {state}" data-name="{e(code.lower())} {e(note.lower())}">'
            f'<h3>{head}</h3><figure class="faces">{fig}</figure></section>')


def products():
    """(section name, cards, count with art, total)"""
    out = []
    pod_dir = wbs_home.repo_dir('PRODUCTS.PODS')   # a folder per POD in the PODS repo
    folders = {d for d in os.listdir(pod_dir) if re.match(r'POD\d', d) and os.path.isdir(os.path.join(pod_dir, d))} \
        if os.path.isdir(pod_dir) else set()
    alias = {'POD14B': 'pod14b-unbalance-in', 'POD23A': 'pod23-a', 'POD29L': 'pod29l'}
    names = asset_names()
    art = {re.sub(r'-front.*', '', n) for n in names if re.match(r'pod[^-]*(-a|-unbalance-in)?-front', n)}
    codes = folders | {next((k for k, v in alias.items() if v == a), a.upper()) for a in art}
    cards = []
    for c in sorted(codes, key=natural):
        b = alias.get(c, c.lower())
        front = next((n for n in (f'{b}-front.svg', f'{b}-front-white.svg', f'{b}-front-green.svg') if n in names), None)
        rears = [n for n in names if re.fullmatch(re.escape(b) + r'-rear[^/]*\.svg', n) and '-ink' not in n]
        faces = ([('front', front)] if front else []) + [(n[len(b) + 1:-4].replace('-', ' '), n) for n in rears]
        link = f'{u(up(os.path.join(pod_dir, c)))}' if c in folders else ''
        cards.append(product_card(c, link, faces, 'pods'))
    out.append(('PODS', cards, sum('class="mod prod panel"' in c for c in cards), len(cards)))
    r2k = u(up(wbs_home.repo_dir('CONSOLE.MODEL.R2K')))   # the R2K console model's repo
    cards = [product_card(c, r2k, [('front', f'consoles-r2k-{c.lower()}.svg')], 'r2k') for c in R2K]
    out.append(('R2K', cards, sum('class="mod prod panel"' in c for c in cards), len(cards)))
    return out


def main():
    global OUT, MODS
    ap = argparse.ArgumentParser(description='svg.html: every module and its SVGs on one page.')
    ap.add_argument('--out', help='where to write the page (default Products/Modules/svg.html, whose folder is gone)')
    ap.add_argument('--dry-run', action='store_true', help='print the counts, write nothing')
    a = ap.parse_args()
    if a.out:
        OUT = os.path.abspath(a.out)
        MODS = os.path.dirname(OUT)
    if not a.dry_run and not os.path.isdir(MODS):
        raise SystemExit(f'{os.path.relpath(MODS, ROOT)}/ does not exist (Products/ was removed 2026-12-04): '
                         'choose where the page lives and pass --out PATH')
    dirs = (sorted(os.path.join(modules_home.FARM, c, m) for c, m, _ in modules_home.modules()) if a.dry_run
            else modules_home.module_dirs())
    mods = [module(d.rstrip(os.sep)) for d in dirs if os.path.isdir(d)]
    n_panel = sum(m['panel'] and not m['blank'] for m in mods)
    n_blank = sum(m['blank'] for m in mods)
    n_tr = sum(len(m['traced']) for m in mods)
    n_un = sum(len(m['untraced']) for m in mods)
    cats = {}
    for m in mods:
        cats.setdefault(m['cat'], []).append(m)
    body = ''.join(f'<h2 id="{e(c)}">{e(c)} <small>{len(ms)}</small></h2><div class="grid">{"".join(card(m) for m in ms)}</div>'
                   for c, ms in sorted(cats.items()))
    extra = products()
    body += ''.join(f'<h2 id="{e(n)}">{e(n)} <small>{len(cs)}</small></h2><div class="grid wide">{"".join(cs)}</div>'
                    for n, cs, _, _ in extra)
    nav = ' '.join(f'<a href="#{e(c)}">{e(c)}</a>' for c in sorted(cats)) + ' ' + ' '.join(
        f'<a href="#{e(n)}">{e(n)}</a>' for n, *_ in extra)
    prod_line = ' · '.join(f'{n}: {k} of {t} drawn' for n, _, k, t in extra)
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Module SVGs · WBSps.ca Archive</title><link rel="icon" href="{u(up(ROOT))}WBS_Logo.svg">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">
<style>:root{{--desk:#2b2a27;--paper:#fbfaf4;--ink:#1f1e1c;--faint:#6d6a63;--rule:#cfcabc;--link:#1f3f6b;--hl:#efe9d2}}*{{box-sizing:border-box}}
html{{background:var(--desk)}}body{{margin:0;padding:28px 16px 60px;color:var(--ink);font:15px/1.55 "Courier Prime","Courier New",Courier,monospace}}
.sheet{{position:relative;max-width:1500px;margin:0 auto;background:var(--paper);padding:clamp(16px,4vw,48px);box-shadow:0 1px 0 #d8d4c6,0 18px 40px rgba(0,0,0,.5)}}
a{{color:var(--link);text-underline-offset:3px}}.crumbs{{display:flex;flex-wrap:wrap;gap:4px 10px;margin-bottom:18px}}.crumbs a+a::before{{content:"/ ";color:var(--faint)}}
h1{{font-size:20px;margin:0 0 6px;text-transform:uppercase;text-decoration:underline;text-underline-offset:5px}}
h2{{font-size:15px;margin:28px 0 8px;text-transform:uppercase;text-decoration:underline}}small{{color:var(--faint)}}
.bar{{display:flex;flex-wrap:wrap;gap:8px 14px;align-items:center;margin:10px 0 4px}}.bar input,.bar select{{font:inherit;padding:3px 6px;border:1px solid var(--rule);background:#fff}}
.nav{{display:flex;flex-wrap:wrap;gap:4px 12px;font-size:13px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px}}
.mod{{border:1px solid var(--rule);background:#fbfaf4;color:#1f1e1c;padding:8px;display:flex;flex-direction:column;gap:4px;min-width:0}}
.mod h3{{margin:0;font-size:15px}}.mod a{{color:#1f3f6b!important}}.mod small,.mod summary{{color:#6d6a63}}.mod figure{{margin:0;height:300px;display:flex;align-items:center;justify-content:center;background:#f3f1ea}}
.mod figure img{{height:296px;width:auto;max-width:100%;object-fit:contain;display:block}}
.stand-in{{position:relative;display:flex;align-items:center;justify-content:center;width:100%;height:100%;text-decoration:none}}
.stand-in img{{opacity:.45}}.stand-in span{{position:absolute;left:0;right:0;bottom:0;font-size:11px;color:var(--faint);background:rgba(251,250,244,.9);padding:2px 4px;text-align:center}}.mod.blank figure{{opacity:.55}}
.none{{color:var(--faint);font-size:12px;text-align:center;padding:12px;border:1px dashed var(--rule)}}
.src{{display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:12px}}
details summary{{cursor:pointer;font-size:13px}}.dw{{list-style:none;margin:6px 0 0;padding:0;display:grid;gap:6px}}
.dw li{{display:flex;flex-direction:column;gap:2px;font-size:11px;word-break:break-word;border-top:1px dotted var(--rule);padding-top:4px}}
.dw img{{width:100%;max-height:160px;object-fit:contain;background:#f3f1ea}}.dw .none{{padding:6px}}
details[open]{{grid-column:1/-1}}.mod:has(details[open]){{grid-column:1/-1}}.mod:has(details[open]) .dw{{grid-template-columns:repeat(auto-fill,minmax(200px,1fr))}}
.grid.wide{{grid-template-columns:repeat(auto-fill,minmax(340px,1fr))}}
.mod figure.faces{{height:auto;min-height:120px;flex-direction:column;gap:4px;padding:6px}}.mod figure.faces img{{height:auto;max-height:240px;width:100%}}
.hide{{display:none}}.foot{{margin-top:30px;text-align:center;color:var(--faint);font-size:13px}}</style></head><body><article class="sheet">
<div class="crumbs"><a href="{u(up(ROOT))}index.html">Index</a><a href="{e(os.path.basename(OUT))}">SVGs</a></div>
<h1>Module SVGs</h1>
<p><small>{len(mods)} modules · {n_panel} front panels drawn{f" · {n_blank} outline only (no panel art in the archive)" if n_blank else ""} · {n_tr} drawings traced, {n_un} not traced yet · {prod_line}</small></p>
<div class="bar"><input id="q" type="search" placeholder="M460, FILTERS …" aria-label="Find a module">
<select id="f" aria-label="Show"><option value="">every module</option><option value="panel">with a front panel</option>
<option value="nopanel">no front panel yet</option><option value="untraced">drawings not traced yet</option></select></div>
<div class="nav">{nav}</div>
{body}
<div class="foot">An archive by Anthony Peter Kuzub · <a href="https://wbsps.ca">WBSps.ca</a></div>
</article><script>
(function(){{var q=document.getElementById('q'),f=document.getElementById('f'),mods=[].slice.call(document.querySelectorAll('.mod'));
function go(){{var t=q.value.trim().toLowerCase(),k=f.value;mods.forEach(function(m){{var ok=(!t||m.dataset.name.indexOf(t)>=0)&&
(!k||(k==='panel'&&m.classList.contains('panel'))||(k==='nopanel'&&!m.classList.contains('panel'))||(k==='untraced'&&m.classList.contains('untraced')));
m.classList.toggle('hide',!ok);}});}}q.addEventListener('input',go);f.addEventListener('change',go);}})();
</script></body></html>
'''
    if a.dry_run:
        print(f'{os.path.relpath(OUT, ROOT)}: {len(mods)} modules, {n_panel} panels, {n_blank} outlines, {n_tr} traced, '
              f'{n_un} untraced, {prod_line} (dry run: nothing written)')
        return
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write(page)
    print(f'{OUT}: {len(mods)} modules, {n_panel} panels, {n_blank} outlines, {n_tr} traced, {n_un} untraced, '
          f'{os.path.getsize(OUT) // 1024} KB')


if __name__ == '__main__':
    main()
