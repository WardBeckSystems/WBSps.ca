#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Make a browser-viewable preview of every archive file a browser can't show by itself.

For each filed copy in the database: Word / WordPerfect / Excel / CorelDRAW / RTF -> PDF (LibreOffice headless, 40
files per run); PSD / TIFF / EPS / BMP -> PNG (ImageMagick, at most 2400 px); DXF -> SVG (ezdxf); Tango-PCB .pcb and
Eagle .brd -> SVG plus an interactive HTML board viewer (pcb_render.py); OrCAD .dsn -> TXT (the text strings recovered
from the binary). A preview newer than its source is kept, so a re-run converts only what changed. One bad file is
reported and skipped.

Reads:   DB table files (dest); the files under ROOT_2026 (WBSps.ca/2026, the archive working tree; Modules/<CAT>/<M>
         are links to the module clones in WBSps.ca/Github.WardBeckSystems)
Writes:  ROOT_2026/_previews/<2026 path>.<pdf|png|svg|html|txt>; ROOT_2026/_previews/manifest.js
         (window.PREVIEWS = {"<path>": "<preview path>"}, works over file://) and manifest.json (both replaced)
Status:  active (run_all.sh, after refresh_notes.py)
Rerun:   safe; only previews older than their source are made again; the manifests are rewritten
Needs:   libreoffice, ImageMagick (convert), python ezdxf; pcb_render.py (here)

Usage:
    python3 tools/pipeline/make_previews.py --help
    python3 tools/pipeline/make_previews.py --dry-run               # count what would be converted, nothing written
    python3 tools/pipeline/make_previews.py [DB_PATH] [ROOT_2026]    # convert what is new or changed

Tutorial:
    1. Run after build.py has filed new files (run_all.sh does). A first run over the whole archive takes hours
       (LibreOffice); later runs only convert what changed.
    2. Read the per-extension lines: "N previews, M failed". A failed file prints "skip <path>: <reason>" above.
    3. make_html.py uses manifest.json for thumbnails; make_site.py publishes the PCB viewers, SVG and text previews
       (not the converted scans).

Related: tools/pipeline/pcb_render.py, tools/pipeline/make_html.py, tools/pipeline/make_viewer.py, tools/pipeline/make_site.py
"""
import argparse, html, json, os, re, shutil, sqlite3, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
sys.path.insert(0, HERE)
import pcb_render  # noqa: E402

DB = ROOT = PREV = None   # set by main() from the command line
OFFICE = {'.doc', '.docx', '.wpd', '.wp', '.xls', '.xlsx', '.rtf', '.cdr'}
IMAGE = {'.psd', '.tif', '.tiff', '.eps', '.bmp'}


def target(rel, ext):
    return os.path.join(PREV, rel + ext)


def fresh(src, dst):
    return os.path.exists(dst) and os.path.getmtime(dst) >= os.path.getmtime(src)


def office(batch):
    """batch: [(src_abs, dst_abs)]; one LibreOffice run per 40 files (startup is the slow part)."""
    done = 0
    for i in range(0, len(batch), 40):
        with tempfile.TemporaryDirectory() as tmp:
            names = {}
            for n, (src, dst) in enumerate(batch[i:i + 40]):
                ext = os.path.splitext(src)[1].lower()
                name = f'f{n}{".wpd" if ext == ".wp" else ext}'   # LibreOffice only recognises WordPerfect as .wpd
                shutil.copy(src, os.path.join(tmp, name))
                names[f'f{n}'] = dst
            subprocess.run(['libreoffice', '--headless', '--convert-to', 'pdf', '--outdir', os.path.join(tmp, 'out')]
                           + [os.path.join(tmp, n) for n in os.listdir(tmp) if n != 'out'],
                           capture_output=True, timeout=1800)
            for stem, dst in names.items():
                out = os.path.join(tmp, 'out', stem + '.pdf')
                if os.path.exists(out) and os.path.getsize(out) > 1000:
                    os.makedirs(os.path.dirname(dst), exist_ok=True)
                    shutil.move(out, dst)
                    done += 1
    return done


def image(src, dst):
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    r = subprocess.run(['convert', src + '[0]', '-flatten', '-resize', '2400x2400>', dst], capture_output=True, timeout=300)
    return r.returncode == 0 and os.path.exists(dst)


def dxf(src, dst):
    import ezdxf
    from ezdxf.addons.drawing import Frontend, RenderContext, svg, layout, config
    doc = ezdxf.readfile(src)
    be = svg.SVGBackend()
    cfg = config.Configuration(background_policy=config.BackgroundPolicy.WHITE, color_policy=config.ColorPolicy.BLACK)
    Frontend(RenderContext(doc), be, config=cfg).draw_layout(doc.modelspace())
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(be.get_string(layout.Page(0, 0, layout.Units.mm, margins=layout.Margins.all(2))))
    return True


PCB_PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
:root {{ --bg:#0b1a10; --panel:#132419; --ink:#e7efe9; --muted:#9db3a5; --line:#24402e; }}
* {{ box-sizing:border-box }} html,body {{ margin:0; height:100%; background:var(--bg); color:var(--ink); font:13px/1.4 system-ui,sans-serif }}
.app {{ display:grid; grid-template-columns:230px 1fr; height:100% }}
@media (max-width:700px) {{ .app {{ grid-template-columns:1fr; grid-template-rows:auto 1fr }} }}
aside {{ background:var(--panel); border-right:1px solid var(--line); padding:12px; overflow:auto }}
h1 {{ font-size:14px; margin:0 0 2px }} .sub {{ color:var(--muted); margin-bottom:10px; word-break:break-word }}
label {{ display:flex; gap:8px; align-items:center; padding:3px 0; cursor:pointer }}
.sw {{ width:12px; height:12px; border-radius:2px; flex:none }}
button {{ background:#1d3526; color:var(--ink); border:1px solid var(--line); border-radius:4px; padding:4px 8px; margin:2px 2px 0 0; cursor:pointer }}
#stage {{ position:relative; overflow:hidden; cursor:grab; touch-action:none }}
#stage svg {{ width:100%; height:100%; display:block }}
#tip {{ position:absolute; pointer-events:none; background:#000c; padding:3px 6px; border-radius:3px; display:none }}
.hint {{ color:var(--muted); margin-top:10px }}
</style></head><body><div class="app">
<aside><h1>{name}</h1><div class="sub">{fmt} · units: {units}</div>
<div><button id="all">All</button><button id="none">None</button><button id="fit">Fit</button><button id="flip">Flip board</button></div>
<div id="layers"></div>
<div class="hint">Drag to pan, wheel or pinch to zoom, hover a pad for its part and pin.</div>
<div class="hint"><a href="{src}" style="color:var(--ink)">Download original file</a></div></aside>
<div id="stage">{svg}<div id="tip"></div></div></div>
<script>
const svg = document.querySelector('#stage svg'), stage = document.getElementById('stage'), tip = document.getElementById('tip');
const home = svg.viewBox.baseVal; let vb = {{x:home.x, y:home.y, w:home.width, h:home.height}}, flipped = false;
const apply = () => svg.setAttribute('viewBox', `${{vb.x}} ${{vb.y}} ${{vb.w}} ${{vb.h}}`);
const box = document.getElementById('layers');
svg.querySelectorAll('g.layer').forEach(g => {{
  const l = document.createElement('label');
  l.innerHTML = `<input type="checkbox" ${{g.dataset.default === 'off' ? '' : 'checked'}}><span class="sw" style="background:${{g.dataset.color}}"></span>${{g.dataset.name}}`;
  l.querySelector('input').onchange = e => g.style.display = e.target.checked ? '' : 'none';
  if (g.dataset.default === 'off') g.style.display = 'none';
  g.removeAttribute('display'); box.appendChild(l);
}});
const setAll = on => box.querySelectorAll('input').forEach(i => {{ i.checked = on; i.onchange({{target:i}}); }});
document.getElementById('all').onclick = () => setAll(true);
document.getElementById('none').onclick = () => setAll(false);
document.getElementById('fit').onclick = () => {{ vb = {{x:home.x, y:home.y, w:home.width, h:home.height}}; apply(); }};
document.getElementById('flip').onclick = () => {{ flipped = !flipped; svg.style.transform = flipped ? 'scaleX(-1)' : ''; }};
let drag = null;
stage.addEventListener('pointerdown', e => {{ drag = {{x:e.clientX, y:e.clientY, vx:vb.x, vy:vb.y}}; stage.setPointerCapture(e.pointerId); }});
stage.addEventListener('pointerup', () => drag = null);
stage.addEventListener('pointermove', e => {{
  if (drag) {{ const s = vb.w / stage.clientWidth * (flipped ? -1 : 1); vb.x = drag.vx - (e.clientX - drag.x) * s; vb.y = drag.vy - (e.clientY - drag.y) * vb.h / stage.clientHeight; apply(); }}
  const t = e.target.closest('rect,circle'); const title = t && t.querySelector('title');
  if (title) {{ tip.textContent = title.textContent; tip.style.display = 'block'; tip.style.left = (e.offsetX + 14) + 'px'; tip.style.top = (e.offsetY + 10) + 'px'; }}
  else tip.style.display = 'none';
}});
stage.addEventListener('wheel', e => {{
  e.preventDefault(); const k = e.deltaY > 0 ? 1.2 : 1 / 1.2, r = stage.getBoundingClientRect();
  const fx = (e.clientX - r.left) / r.width, fy = (e.clientY - r.top) / r.height;
  vb.x += vb.w * (1 - k) * (flipped ? 1 - fx : fx); vb.y += vb.h * (1 - k) * fy; vb.w *= k; vb.h *= k; apply();
}}, {{passive:false}});
</script></body></html>
'''


def pcb(src, rel, dst_svg):
    svg = pcb_render.render(src)
    os.makedirs(os.path.dirname(dst_svg), exist_ok=True)
    with open(dst_svg, 'w', encoding='utf-8') as f:
        f.write(svg)
    depth = rel.count('/') + 1   # _previews/<rel>.html -> back up to 2026/
    fmt = 'Tango-PCB PLUS (1980s)' if open(src, 'rb').read(20).startswith(b';Tango') else 'Eagle XML'
    page = PCB_PAGE.format(title=html.escape(os.path.basename(rel)), name=html.escape(os.path.basename(rel)), fmt=fmt,
                           units=re.search(r'data-units="(\w+)"', svg).group(1),
                           src='../' * depth + '/'.join(map(lambda p: p.replace(' ', '%20'), rel.split('/'))),
                           svg=svg.split('?>')[-1])
    with open(dst_svg[:-4] + '.html', 'w', encoding='utf-8') as f:
        f.write(page)
    return True


def dsn(src, dst):
    data = open(src, 'rb').read()
    found = re.findall(rb'[\x20-\x7e]{4,}', data) + [m.decode('utf-16le').encode() for m in re.findall(rb'(?:[\x20-\x7e]\x00){4,}', data)]
    seen, lines = set(), []
    for s in found:
        t = s.decode('ascii', 'ignore').strip()
        if t and t not in seen and re.search(r'[A-Za-z]{2}', t):
            seen.add(t)
            lines.append(t)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write('OrCAD Capture schematic (.DSN). This binary format needs OrCAD Capture to view as a drawing.\n'
                'Text recovered from the file (part names, values, sheet titles, net names):\n\n' + '\n'.join(lines))
    return True


def main():
    global DB, ROOT, PREV
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='count what would be converted, write nothing')
    args = ap.parse_args()
    DB, ROOT = args.db, args.root
    PREV = os.path.join(ROOT, '_previews')
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)   # it only reads the database
    rels = [r for (r,) in con.execute('SELECT dest FROM files')]
    if args.dry_run:
        todo = {}
        for rel in rels:
            src, ext = os.path.join(ROOT, rel), os.path.splitext(rel)[1].lower()
            out = '.pdf' if ext in OFFICE else '.png' if ext in IMAGE else '.svg' if ext == '.dxf' else \
                '.html' if ext in ('.pcb', '.brd') else '.txt' if ext == '.dsn' else None
            if out and os.path.exists(src) and not fresh(src, target(rel, out)):
                todo[ext] = todo.get(ext, 0) + 1
        print('dry run: to convert ' + (', '.join(f'{n} {e}' for e, n in sorted(todo.items())) or 'nothing') + '; nothing written')
        return
    os.makedirs(PREV, exist_ok=True)
    manifest, office_batch, stats = {}, [], {}
    for rel in rels:
        src = os.path.join(ROOT, rel)
        ext = os.path.splitext(rel)[1].lower()
        if not os.path.exists(src):
            continue
        try:
            if ext in OFFICE:
                dst = target(rel, '.pdf')
                if not fresh(src, dst):
                    office_batch.append((src, dst))
                manifest[rel] = dst
                continue
            if ext in IMAGE:
                dst = target(rel, '.png')
                ok = fresh(src, dst) or image(src, dst)
            elif ext == '.dxf':
                dst = target(rel, '.svg')
                ok = fresh(src, dst) or dxf(src, dst)
            elif ext in ('.pcb', '.brd'):
                dst = target(rel, '.html')
                ok = fresh(src, dst) or pcb(src, rel, target(rel, '.svg'))
            elif ext == '.dsn':
                dst = target(rel, '.txt')
                ok = fresh(src, dst) or dsn(src, dst)
            else:
                continue
        except Exception as e:   # one bad file must not stop the run
            print(f'  skip {rel}: {e}')
            ok = False
        stats.setdefault(ext, [0, 0])[0 if ok else 1] += 1
        if ok:
            manifest[rel] = dst
    if office_batch:
        print(f'LibreOffice: converting {len(office_batch)} documents …', flush=True)
        office(office_batch)
    for rel in [r for r, d in manifest.items() if os.path.splitext(r)[1].lower() in OFFICE]:
        ok = os.path.exists(manifest[rel])
        stats.setdefault(os.path.splitext(rel)[1].lower(), [0, 0])[0 if ok else 1] += 1
        if not ok:
            del manifest[rel]
    rel_manifest = {k: os.path.relpath(v, ROOT).replace(os.sep, '/') for k, v in manifest.items()}
    with open(os.path.join(PREV, 'manifest.js'), 'w', encoding='utf-8') as f:
        f.write('window.PREVIEWS = ' + json.dumps(rel_manifest, ensure_ascii=False) + ';\n')
    with open(os.path.join(PREV, 'manifest.json'), 'w', encoding='utf-8') as f:
        json.dump(rel_manifest, f, ensure_ascii=False, indent=0)
    for ext, (ok, bad) in sorted(stats.items()):
        print(f'  {ext:6} {ok:5} previews' + (f', {bad} failed' if bad else ''))
    print(f'{len(rel_manifest)} previews listed in _previews/manifest.js')


if __name__ == '__main__':
    main()
