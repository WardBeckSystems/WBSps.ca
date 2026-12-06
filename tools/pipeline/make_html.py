"""Render the wiki (2026/Home.md, 2026/PAGES/*.md) to browsable HTML next to each .md, styled as typed binder sheets.

Inside the HTML pages, links to other wiki pages go to their .html, links to files open in viewer.html, and links to
folders go to the matching model / job / project page instead of a raw file:// folder listing. Image files listed on a
model page get thumbnails (from the original, or the _previews/ copy for non-web formats).

usage: python3 make_html.py ROOT_2026
"""
import html, json, os, re, sys
from urllib.parse import quote, unquote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import KINDS, module_dir_of   # module files: note in <M>/OCR/, files in kind folders; elsewhere beside the file

import markdown

ROOT = os.path.abspath(sys.argv[1])
PAGES = os.path.join(ROOT, 'PAGES')
WEB_IMG = ('.jpg', '.jpeg', '.png', '.gif', '.svg', '.webp')
try:
    PREVIEWS = json.load(open(os.path.join(ROOT, '_previews', 'manifest.json'), encoding='utf-8'))
except (OSError, ValueError):
    PREVIEWS = {}

CSS = '''
:root { --desk:#2b2a27; --paper:#fbfaf4; --ink:#1f1e1c; --faint:#6d6a63; --rule:#cfcabc; --link:#1f3f6b; --hl:#efe9d2; }
* { box-sizing:border-box }
html { background:var(--desk) }
body { margin:0; padding:28px 16px 60px; color:var(--ink); font:15px/1.55 "Courier Prime","Courier New",Courier,monospace }
.sheet { position:relative; max-width:8.5in; margin:0 auto; background:var(--paper);
  padding:clamp(24px,6vw,64px) clamp(18px,7vw,72px) 56px clamp(30px,9vw,92px);
  box-shadow:0 1px 0 #d8d4c6, 0 18px 40px rgba(0,0,0,.5) }
.sheet { min-height:11in }
/* letter 3-hole punch: holes 4.25in apart (1.25, 5.5, 9.75in down), again on every 11in page of a long sheet */
.sheet::before { content:""; position:absolute; left:clamp(10px,2.6vw,28px); top:0; bottom:0; width:16px;
  background:radial-gradient(circle at 8px 1.25in, var(--desk) 7px, rgba(0,0,0,.18) 8px, transparent 9px), radial-gradient(circle at 8px 5.5in, var(--desk) 7px, rgba(0,0,0,.18) 8px, transparent 9px), radial-gradient(circle at 8px 9.75in, var(--desk) 7px, rgba(0,0,0,.18) 8px, transparent 9px);
  background-size:16px 11in; background-repeat:repeat-y }
.top { display:flex; flex-wrap:wrap; gap:4px 16px; margin-bottom:18px; color:var(--faint) }
a { color:var(--link); text-underline-offset:3px; text-decoration-thickness:1px } a:hover { background:var(--hl) }
h1 { font-size:20px; margin:0 0 14px; text-transform:uppercase; letter-spacing:.04em; text-decoration:underline; text-underline-offset:5px }
h2 { font-size:16px; margin:26px 0 8px; text-transform:uppercase; text-decoration:underline; text-underline-offset:4px }
h3 { font-size:15px; margin:18px 0 6px }
table { border-collapse:collapse; width:100%; margin:6px 0 12px; font-size:14px }
th, td { text-align:left; vertical-align:top; padding:3px 10px 3px 0; border-bottom:1px dotted var(--rule) }
th { color:var(--faint); font-weight:400; text-decoration:underline }
code { font:inherit; background:#f1ede0; padding:0 3px }
blockquote { margin:6px 0; padding-left:12px; border-left:2px solid var(--rule); color:var(--faint) }
.thumbs { display:grid; grid-template-columns:repeat(auto-fill,minmax(130px,1fr)); gap:12px; margin:10px 0 18px }
.thumbs a { display:block; text-decoration:none; color:var(--ink); font-size:11px; line-height:1.3; word-break:break-word }
.sheet .offline { display:inline-block; border:1px dashed var(--rule); color:var(--faint); font-size:12px; padding:30px 18px; margin:4px 8px 4px 0 }
.thumbs .offline { display:grid; place-items:center; height:110px; border:1px dashed var(--rule); color:var(--faint); font-size:12px; text-align:center; padding:6px }
.thumbs canvas { max-width:100%; max-height:110px; width:auto; height:auto; margin:0 auto; background:#fff; border:1px solid var(--rule); display:block }
.sheet p canvas { max-width:100%; max-height:320px; border:1px solid var(--rule); background:#fff; margin:4px 8px 4px 0 }
.thumbs img { width:100%; height:110px; object-fit:contain; background:#fff; border:1px solid var(--rule); display:block; margin-bottom:4px }
.sheet details.json pre { max-height:420px; overflow:auto; font-size:12px; background:#f1ede0; padding:8px; white-space:pre }
.sheet details.json pre { max-height:420px; overflow:auto; font-size:12px; background:#f1ede0; padding:8px; white-space:pre }
.wbs-conn { display:flex; gap:16px; align-items:flex-start } .wbs-conn .wbs-panel { flex:none; width:96px; height:auto; margin-top:6px }
.wbs-face { flex:none; display:flex; flex-direction:column; gap:8px; align-items:center } .wbs-face .wbs-live:not(:empty) + svg.wbs-panel { display:none }
.wbs-face .flip { font-size:12px; cursor:pointer; color:var(--link); text-decoration:underline; background:none; border:0; font-family:inherit }
.wbs-conn .wbs-main { flex:1; min-width:0 } .wbs-panel.solo { width:110px; height:auto; display:block; margin:6px 0 12px }
img.wbs-panel { background:#fff; border:1px solid var(--rule) } .wbs-panel-a:hover { background:none }
@media (max-width:600px) { .wbs-conn .wbs-panel { width:58px } .wbs-conn { gap:8px } }
.foot { margin-top:36px; text-align:center; color:var(--faint) }
.sheet details { border-left:3px solid var(--rule); padding:2px 0 2px 12px; margin:8px 0 2px } .sheet details summary { cursor:pointer; font-weight:700 }
.sheet details p { white-space:normal; font-size:13.5px; max-width:80ch } .sheet details .bp { color:var(--faint); font-size:12.5px }
.sheet p img { max-width:100%; height:auto; max-height:320px; border:1px solid var(--rule); background:#fff; margin:4px 8px 4px 0;
  vertical-align:top; box-shadow:0 2px 6px rgba(0,0,0,.12) }
@media (max-width:600px) { .sheet::before { display:none } table { font-size:12.5px } }
'''


def page_for_folder(folder):
    """2026-relative folder -> wiki page name (model, job or project), or None."""
    parts = folder.strip('/').split('/')
    if parts[0] in ('Modules', 'Products') and len(parts) >= 3:
        return re.sub(r'[^A-Za-z0-9]+', '-', parts[2]).strip('-')
    if parts[0] == 'Consoles' and len(parts) >= 3:
        if parts[1] == 'Models':
            return re.sub(r'[^A-Za-z0-9]+', '-', parts[2]).strip('-')
        m = re.match(r'(\d{5,6})\b', parts[2])
        if m:
            return f'Job-{m.group(1)}'
    return None


def rewrite(href, src_dir, here_dir):
    """Rewrite one link of a page written from src_dir (where the .md lives) into here_dir (where the .html goes)."""
    if re.match(r'[a-z]+:', href) or href.startswith('#'):
        return href
    path, _, frag = href.partition('#')
    path, _, query = path.partition('?')
    target = os.path.normpath(os.path.join(src_dir, unquote(path)))
    rel = os.path.relpath(target, ROOT).replace(os.sep, '/')
    back = os.path.relpath(ROOT, here_dir).replace(os.sep, '/')
    back = '' if back == '.' else back + '/'
    if rel.endswith('.md') and (rel.startswith('PAGES/') or rel in ('Home.md', 'PARTS.md', 'STATUS.md', 'FILE-TYPES.md')):
        return quote(os.path.relpath(target[:-3] + '.html', here_dir).replace(os.sep, '/')) + (f'#{frag}' if frag else '')
    if href.endswith('/') or os.path.isdir(target):
        if os.path.exists(os.path.join(target, 'index.html')) or page_for_folder(rel):
            return quote(os.path.relpath(os.path.join(target, 'index.html'), here_dir).replace(os.sep, '/'))
        return href
    if os.path.splitext(rel)[1] in ('.html',) or rel.startswith('_packages/'):   # pages and downloads: keep, re-rooted
        return quote(os.path.relpath(target, here_dir).replace(os.sep, '/')) + (f'?{query}' if query else '') + (f'#{frag}' if frag else '')
    return back + 'viewer.html?f=' + quote(rel)


def _shas():
    """2026 path → sha256 (wbs_timeline.db), so one scan filed twice shows once."""
    import sqlite3
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wbs_timeline.db')
    try:
        return dict(sqlite3.connect(f'file:{db}?mode=ro', uri=True).execute('SELECT dest, sha256 FROM files'))
    except sqlite3.Error:
        return {}


SHA = _shas()


def thumbs_for(md_text, src_dir, here_dir):
    """Thumbnail grid for the image files a model / job / project page lists (each picture once, in the page's order)."""
    items, seen, seen_sha = [], set(), set()
    for m in re.finditer(r'\[([^\]]+)\]\((\.\./[^)]+)\)', md_text):
        rel = os.path.relpath(os.path.normpath(os.path.join(src_dir, unquote(m.group(2)))), ROOT).replace(os.sep, '/')
        if rel in seen or rel.endswith('.md'):
            continue
        ext = os.path.splitext(rel)[1].lower()
        src = rel if ext in WEB_IMG else PREVIEWS.get(rel) if PREVIEWS.get(rel, '').endswith(('.png', '.svg')) else None
        if src and SHA.get(rel) not in seen_sha:
            seen.add(rel)
            if SHA.get(rel):
                seen_sha.add(SHA[rel])
            items.append((rel, src))
        if len(items) >= 120:
            break
    if not items:
        return ''
    back = os.path.relpath(ROOT, here_dir).replace(os.sep, '/') + '/'
    # a scan that is not online (the GitHub site) shows a typed card instead of a broken picture
    cells = ''.join(f'<a href="{back}viewer.html?f={quote(r)}"><img loading="lazy" src="{back}{quote(s)}" alt="" '
                    f'data-f="{html.escape(r, quote=True)}" data-size="320" onerror="wbsOff(this)">'
                    f'{html.escape(os.path.basename(r))}</a>' for r, s in items)
    return f'<h2>Pictures</h2><div class="thumbs">{cells}</div>'   # not online: wbsOff (drive_lookup.js) finds the Drive copy


def _rotations():
    """make_rotation.py: which pictures are shown turned, by how many degrees counter-clockwise."""
    p = os.path.join(ROOT, '_catalog', 'rotation.js')
    try:
        return json.loads(open(p, encoding='utf-8').read().split('=', 1)[1].strip().rstrip(';'))
    except (OSError, ValueError, IndexError):
        return {}


ROTATE = _rotations()

# each module's front panel as vectors (tools/make_panels.py → <module>/MECHANICAL/<Mxxx> - front panel.svg): code → 2026 path
PANELS = {os.path.basename(os.path.dirname(os.path.dirname(f))): os.path.relpath(f, ROOT).replace(os.sep, '/')
          for f in __import__('glob').glob(os.path.join(ROOT, 'Modules', '*', '*', 'MECHANICAL', '* - front panel.svg'))
          if os.path.basename(f) == os.path.basename(os.path.dirname(os.path.dirname(f))) + ' - front panel.svg'}


def real_panel(cls, code, here, tag=''):
    """The module's own front panel SVG, linked to the viewer (tag, when it has none: what stays)."""
    if code not in PANELS:
        return tag
    src = quote(os.path.relpath(os.path.join(ROOT, PANELS[code]), here).replace(os.sep, '/'))
    return (f'<a class="wbs-panel-a" href="{os.path.relpath(ROOT, here).replace(os.sep, "/")}/viewer.html?f={quote(PANELS[code])}">'
            f'<img class="{cls}" src="{src}" alt="{html.escape(code, quote=True)} front panel"></a>')


def _banned():   # data/banned.json, as folder_index.py: files the website never lists
    try:
        b = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'banned.json'), encoding='utf-8')).get('files', [])
    except (OSError, ValueError):
        return set()
    return {f.get('path') for f in b if f.get('path')}


BANNED = _banned()


def kind_listing(d, here_dir):
    """A module folder in kind folders (tools/module_layout.py): its files grouped by kind folder (KINDS: SCHEMATICS … OCR)."""
    back = os.path.relpath(ROOT, here_dir).replace(os.sep, '/') + '/'
    out = []
    for k in KINDS:
        kd = os.path.join(d, k)
        if not os.path.isdir(kd):
            continue
        fs = sorted(f for f in os.listdir(kd) if not f.startswith('.') and f != 'index.html' and
                    (f.endswith('.md') if k == 'OCR' else not f.endswith(('.md', '.json')) and not f.endswith(' (traced).dxf')))
        rel = os.path.relpath(kd, ROOT).replace(os.sep, '/')
        fs = [f for f in fs if f'{rel}/{f}' not in BANNED]
        if not fs:
            continue
        li = ''.join(f'<li><a href="{back}viewer.html?f={quote(rel + "/" + f)}">{html.escape(f)}</a></li>' for f in fs)
        out.append(f'<details><summary><a href="{quote(k)}/">{k}</a> ({len(fs)})</summary><ul>{li}</ul></details>')
    return f'<h2>Folders</h2>{"".join(out)}' if out else ''


def render(md_path, out_path=None, extra=''):
    """Write md_path as HTML to out_path (default: next to it, .html); `extra` (HTML) goes at the end of the page."""
    out_path = out_path or md_path[:-3] + '.html'
    src = os.path.dirname(md_path)
    here = os.path.dirname(out_path)
    text = open(md_path, encoding='utf-8').read()
    meta = {}
    if text.startswith('---\n'):
        head, _, text = text[4:].partition('\n---\n')
        for line in head.splitlines():
            k, _, v = line.partition(':')
            meta[k.strip()] = v.strip().strip('"')
    # the Contents (JSON) block (make_contents.py): folded away, shown as it is
    text = re.sub(r'## Contents \(JSON\)\n\n```json\n(.*?)\n```', lambda m: '<details class="json"><summary>Contents (JSON)</summary><pre>'
                  + html.escape(m.group(1)) + '</pre></details>', text, flags=re.S)
    # the Contents (JSON) block (make_contents.py): folded away, shown as it is
    text = re.sub(r'## Contents \(JSON\)\n\n```json\n(.*?)\n```', lambda m: '<details class="json"><summary>Contents (JSON)</summary><pre>'
                  + html.escape(m.group(1)) + '</pre></details>', text, flags=re.S)
    body = markdown.markdown(text, extensions=['tables'])
    # a table cell that is just a year reads as a Ward-Beck year: 1975|8, counted from 1967|0
    body = re.sub(r'<td>(19[0-9]\d|20[0-2]\d)</td>', lambda m: f'<td>{m.group(1)}|{int(m.group(1)) - 1967}</td>', body)
    body = re.sub(r'href="([^"]+)"', lambda m: f'href="{html.escape(rewrite(html.unescape(m.group(1)), src, here), quote=True)}"', body)
    if meta.get('type') in ('module', 'product', 'model', 'job', 'project'):
        grid = thumbs_for(text, src, here)
        if grid:   # pictures go right after the details table (the one with the Type / Year row)
            m = re.search(r'<td>(?:Type|Year)</td>.*?</table>', body, re.S)
            at = m.end() if m else body.find('</table>') + len('</table>')
            live = body.find('<script src="wbs_spice.js"></script>', at)   # the live circuit first, then the pictures
            if live > 0:
                at = live + len('<script src="wbs_spice.js"></script>')
            pin = body.find('<h2>Pinout &amp; connections</h2>', at)   # and the pinout, then the pictures
            if pin > 0:
                nxt = body.find('<h2', pin + 4)
                at = nxt if nxt > 0 else len(body)
            body = body[:at] + grid + body[at:]
    # the module's own front panel in place of the drawn one
    body = re.sub(r'<svg class="(wbs-panel[^"]*)" data-m="([^"]+)"[^>]*></svg>', lambda m: real_panel(m.group(1), html.unescape(m.group(2)), here, m.group(0)), body)
    code = meta.get('code', '')
    if meta.get('type') == 'module' and code in PANELS and 'wbs-panel' not in body:   # a page with no panel yet: its own, after the details
        m = re.search(r'<td>(?:Type|Year)</td>.*?</table>', body, re.S)
        at = m.end() if m else body.find('</table>') + len('</table>') if '</table>' in body else 0
        body = body[:at] + '<h2>Front panel</h2>' + real_panel('wbs-panel solo', code, here) + body[at:]
    # every picture on the page: if it is not on the website, look up its Drive copy when (and only when) it fails
    def lazy(m):
        tag, src = m.group(0), html.unescape(m.group(1))
        df = re.search(r'data-f="([^"]+)"', tag)   # a thumbnail stands for the file named in data-f
        rel0 = html.unescape(df.group(1)) if df else os.path.relpath(os.path.normpath(os.path.join(here, unquote(src))), ROOT).replace(os.sep, '/')
        deg = ROTATE.get(rel0) if df or not re.match(r'[a-z]+:|data:', src) else None
        if deg and 'data-rot=' not in tag:   # redrawn upright once loaded (wbsTurn, drive_lookup.js)
            tag = tag[:-1].rstrip('/') + f' data-rot="{deg}" onload="wbsTurn(this)">'
        if 'data-f=' in tag or re.match(r'[a-z]+:|data:', src) or '_catalog/' in src:
            return tag
        rel = os.path.relpath(os.path.normpath(os.path.join(here, unquote(src))), ROOT).replace(os.sep, '/')
        lazy_attr = '' if 'loading=' in tag else ' loading="lazy"'
        return tag[:-1].rstrip('/') + f' data-f="{html.escape(rel, quote=True)}"{lazy_attr} onerror="wbsOff(this)">'
    body = re.sub(r'<img\b[^>]*?\bsrc="([^"]+)"[^>]*>', lazy, body)
    title = re.search(r'<h1>(.*?)</h1>', body)
    back = os.path.relpath(ROOT, here).replace(os.sep, '/')
    back = '' if back == '.' else back + '/'
    nav = (f'<div class="top"><a href="{back}index.html">Index</a><a href="{back}Home.html">Wiki home</a>'
           f'<a href="{back}PAGES/Timeline.html">Timeline</a><a href="{back}search.html">Search</a>'
           f'<a href="{back}status.html">Status</a></div>')
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{html.escape(re.sub("<[^>]+>", "", title.group(1)) if title else "WBSps Archive")}</title>'
            f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">'
            f'<script src="{back}_catalog/drive_lookup.js"></script>'   # in the head: an image can fail before the body ends
            f'<style>{CSS}</style></head><body><article class="sheet">{nav}{body}{extra}'
            + (f'<script src="{back}_catalog/wbs_reels.js" defer></script>' if 'class="thumbs"' in body else '')
            + (f'<script src="{back}_catalog/trace_overlay.js" defer></script><script src="{back}_catalog/wbs_drawings.js" defer></script>'
               if 'class="wbs-dw"' in body else '')   # the drawings gallery: scans with their traces over them
            + (f'<script src="{back}_catalog/wbs_panel.js"></script>' if 'wbs-panel' in body else '')
            + (f'<link rel="stylesheet" href="{back}_catalog/libcontrol/libcontrol.css"><script src="{back}_catalog/libcontrol/react.js"></script>'
               f'<script src="{back}_catalog/libcontrol/react-dom.js"></script><script src="{back}_catalog/libcontrol/libcontrol.js"></script>'
               f'<script src="{back}_catalog/wbs_live_panel.js"></script>' if 'wbs-live' in body else '') +   # the live panel: OPEN-AIR's controls   # front panels, drawn live   # the pictures as slide shows in the margins
            f'<div class="foot">An archive by Anthony Peter Kuzub · <a href="https://wbsps.ca">WBSps.ca</a><br><small>generated from {html.escape(os.path.basename(md_path))}</small></div></article><script src="{back}_catalog/wbs_scan.js"></script></body></html>')
    with open(out_path, 'w', encoding='utf-8') as f:
        f.write(page)
    return meta, text


def main():
    import shutil
    here = os.path.dirname(os.path.abspath(__file__))
    for js in ('wbs_reels.js', 'wbs_scan.js', 'wbs_live_panel.js', 'wbs_drawings.js'):   # margin slide shows, the scanner bar, the live panel, the drawings gallery
        shutil.copy(os.path.join(here, js), os.path.join(ROOT, '_catalog', js))
    # the front-panel drawer, with the simulator's panel layouts copied in (one source for both)
    sim = open(os.path.join(here, 'simulator_template.html'), encoding='utf-8').read()
    tpl = sim[sim.index('const TPL ='):sim.index('function freqFromSlider')].strip()
    open(os.path.join(ROOT, '_catalog', 'wbs_panel.js'), 'w', encoding='utf-8').write(
        open(os.path.join(here, 'wbs_panel.js'), encoding='utf-8').read().replace('/*TPL*/', tpl))
    files = [os.path.join(ROOT, n) for n in ('Home.md', 'PARTS.md', 'STATUS.md', 'FILE-TYPES.md') if os.path.exists(os.path.join(ROOT, n))]
    files += sorted(os.path.join(PAGES, f) for f in os.listdir(PAGES) if f.endswith('.md'))
    folders, owned = 0, set()   # owned: folders a module's own page went into (a project page of the same name does not replace it)
    for p in files:
        meta, text = render(p)
        if meta.get('type') in ('module', 'product', 'model', 'job', 'project'):
            # the same page as index.html inside the device / job folder, so a folder link opens a real page
            # its folder, linked as itself or as the folder of a file it links (M466's page links only its files)
            linked = {h if h.endswith('/') else h.rsplit('/', 1)[0] + '/'
                      for h in re.findall(r'\]\((\.\./(?:Modules|Products|Consoles)/[^)#?]+)\)', text)}
            # a file in a module's kind folder (SCHEMATICS/, OCR/ …) stands for the module folder itself
            linked = {(os.path.dirname(h.rstrip('/')) + '/' if os.path.basename(h.rstrip('/')) in KINDS and
                       module_dir_of(h + 'x') == os.path.dirname(h.rstrip('/')) else h) for h in linked}
            for h in sorted(linked):
                d = os.path.normpath(os.path.join(PAGES, unquote(h)))
                own = meta.get('code') or meta.get('title') or os.path.basename(p)[:-3].removeprefix('Job-')
                key = re.sub(r'^Job-', '', os.path.basename(p)[:-3])
                name = os.path.basename(d.rstrip('/'))
                # only into its own folder: M466's folder keeps M466's page even when M146's page links there
                if os.path.isdir(d) and os.path.commonpath([d, ROOT]) == ROOT and \
                        (name == key or name == str(own) or name.startswith(key + ' ') or name.startswith(key + ' - ')) and \
                        not (d in owned and meta.get('type') != 'module'):
                    render(p, os.path.join(d, 'index.html'), kind_listing(d, d))
                    if meta.get('type') == 'module':
                        owned.add(d)
                    folders += 1
    print(f'{len(files)} HTML pages written, {folders} folder index.html pages')


if __name__ == '__main__':
    main()
