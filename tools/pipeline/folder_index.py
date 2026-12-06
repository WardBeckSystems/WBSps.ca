"""An index.html for every archive folder that has none, so a folder link works on the website too (GitHub Pages does
not list folders the way a browser lists them on disk).

Each page: the way down to it (breadcrumbs), its sub-folders with how many files each holds, and its files, each
opening in the viewer, with its year where it has one. Folders that already have a page (a model's or a job's page
from make_html.py, the advertisements timeline) are left as they are; a page this script wrote before is written
again. Files on the website's ban list (data/banned.json) are not listed.

usage: python3 -I folder_index.py ROOT_2026
"""
import html, json, os, re, sys
from urllib.parse import quote

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'tools'))
from module_layout import KINDS, module_dir_of   # module files: note in <M>/OCR/, files in kind folders; elsewhere beside the file

ROOT = os.path.abspath(sys.argv[1])
HERE = os.path.dirname(os.path.abspath(__file__))
TREES = ('Consoles', 'Modules', 'Products', 'DOCUMENTS', 'PHOTOS', 'ADVERTISEMENTS', 'YOU_TUBE', 'PARTS', 'Engineering', 'PAGES',
         'WEBSITE HISTORY', '_inbox')
MARK = '<meta name="generator" content="folder_index.py">'
SKIP = re.compile(r'\.(md|json)$|^index\.html$| \(traced\)\.dxf$|^\.')
e = html.escape


def _names():   # tools/module_names.tsv: module → its function
    try:
        rows = open(os.path.join(HERE, '..', '..', 'tools', 'module_names.tsv'), encoding='utf-8').read().splitlines()
    except OSError:
        return {}
    return dict(r.split('\t', 1) for r in rows if '\t' in r and not r.startswith('#'))


NAMES = _names()


def panel_of(d):
    """A module folder's front panel as vectors (tools/make_panels.py), or None."""
    f = os.path.join(d, 'MECHANICAL', f'{os.path.basename(d)} - front panel.svg')
    return f if os.path.exists(f) else None


def panel_cards(root, dirs, href=''):
    """The module folders among dirs as cards: each module's own front panel, its code and function."""
    out = []
    for d, n in dirs:
        if not panel_of(os.path.join(root, d)):
            continue
        u = href + quote(d) + '/'
        out.append(f'<a class="pc" href="{u}"><img loading="lazy" src="{u}MECHANICAL/{quote(d + " - front panel.svg")}" alt="{e(d)} front panel">'
                   f'<b>{e(d)}</b>' + (f'<small>{e(NAMES[d])}</small>' if NAMES.get(d) else '') + '</a>')
    return f'<div class="pcs">{"".join(out)}</div>' if out else ''


def banned():
    try:
        b = json.load(open(os.path.join(HERE, 'data', 'banned.json'), encoding='utf-8')).get('files', [])
    except (OSError, ValueError):
        return set()
    return {f.get('path') for f in b if f.get('path')}


def is_ocr(d):
    """A module's OCR/ folder (tools/module_layout.py): it holds only the notes, so its notes are its files."""
    return os.path.basename(d) == 'OCR' and module_dir_of(os.path.join(d, 'x')) == os.path.dirname(d).replace(os.sep, '/')


def listed(d, f):
    return f.endswith('.md') and f != 'index.html' and not f.startswith('.') if is_ocr(d) else not SKIP.search(f)


def count(d):   # the archive's files; notes count only as the OCR folder's own files
    return sum(1 for r, _, fs in os.walk(d) for f in fs if (listed(r, f) if is_ocr(d) else not SKIP.search(f)))


def page(rel, dirs, files, back, groups=()):
    crumbs, acc = [f'<a href="{back}index.html">Index</a>'], ''
    for part in rel.split('/'):
        acc = f'{acc}/{part}' if acc else part
        crumbs.append(f'<a href="{back}{quote(acc)}/">{e(part)}</a>')
    root = os.path.join(ROOT, rel)
    cards = panel_cards(root, dirs)
    if panel_of(root):   # a module folder: its own front panel first
        cards = (f'<a class="pc one" href="{back}viewer.html?f={quote(rel + "/MECHANICAL/" + os.path.basename(root) + " - front panel.svg")}">'
                 f'<img src="MECHANICAL/{quote(os.path.basename(root) + " - front panel.svg")}" alt="{e(os.path.basename(root))} front panel">'
                 + (f'<small>{e(NAMES[os.path.basename(root)])}</small>' if NAMES.get(os.path.basename(root)) else '') + '</a>')
    if cards:   # a category: its modules by their front panels, other folders listed
        dirs = [(d, n) for d, n in dirs if not panel_of(os.path.join(root, d))]
    elif rel == 'Modules':   # every category with its modules' front panels
        cards = ''.join(f'<h2><a href="{quote(d)}/">{e(d)}</a> <small>{n} files</small></h2>'
                        + panel_cards(os.path.join(root, d), [(m, 0) for m in sorted(os.listdir(os.path.join(root, d)))], quote(d) + '/')
                        for d, n in dirs)
        dirs = []
    sub = ''.join(f'<li><a href="{quote(d)}/">{e(d)}/</a> <small>{n} file{"s" * (n != 1)}</small></li>' for d, n in dirs)
    fl = ''.join(f'<li><a href="{back}viewer.html?f={quote(rel + "/" + f)}">{e(f)}</a>'
                 + (f' <small>{y}|{int(y) - 1967}</small>' if (y := (re.match(r'((?:19|20)\d\d) - ', f) or [None, None])[1]) else '') + '</li>'
                 for f in files)
    sa = ''   # a converted board: its sub-assembly's repo (tools/engineering/link_subassemblies.py → board.json)
    try:
        s = json.load(open(os.path.join(root, 'board.json'), encoding='utf-8')).get('subassembly')
        if s:
            sa = f'<p>Sub-assembly <a href="{e(s["url"])}">{e(s["sa"] + (" · " + s["title"] if s["title"] else ""))}</a></p>'
    except (OSError, ValueError):
        pass
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">{MARK}
<title>{e(rel.split('/')[-1])} · WBSps.ca Archive</title><link rel="icon" href="{back}WBS_Logo.svg">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">
<style>:root{{--desk:#2b2a27;--paper:#fbfaf4;--ink:#1f1e1c;--faint:#6d6a63;--rule:#cfcabc;--link:#1f3f6b;--hl:#efe9d2}}*{{box-sizing:border-box}}
html{{background:var(--desk)}}body{{margin:0;padding:28px 16px 60px;color:var(--ink);font:15px/1.55 "Courier Prime","Courier New",Courier,monospace}}
.sheet{{position:relative;max-width:8.5in;margin:0 auto;background:var(--paper);padding:clamp(20px,6vw,64px) clamp(16px,6vw,72px) 48px;box-shadow:0 1px 0 #d8d4c6,0 18px 40px rgba(0,0,0,.5)}}
a{{color:var(--link);text-underline-offset:3px}}a:hover{{background:var(--hl)}}.crumbs{{display:flex;flex-wrap:wrap;gap:4px 10px;margin-bottom:18px}}
.crumbs a+a::before{{content:"/ ";color:var(--faint)}}h1{{font-size:20px;margin:0 0 14px;text-transform:uppercase;text-decoration:underline;text-underline-offset:5px}}
h2{{font-size:15px;margin:22px 0 6px;text-transform:uppercase;text-decoration:underline}}ul{{list-style:none;margin:0;padding:0}}li{{padding:2px 0;border-bottom:1px dotted var(--rule);word-break:break-word}}
small{{color:var(--faint)}}.pcs{{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:14px 10px;margin:8px 0 18px}}
.pc{{display:flex;flex-direction:column;align-items:center;text-decoration:none;color:var(--ink);font-size:12px;line-height:1.25;text-align:center}}
.pc img{{width:100%;height:230px;object-fit:contain;background:#fff;border:1px solid var(--rule);margin-bottom:4px}}.pc:hover{{background:var(--hl)}}
.pc small{{font-size:10.5px}}.pc.one{{width:130px;margin:4px 0 14px}}.pc.one img{{height:auto;max-height:420px}}.foot{{margin-top:30px;text-align:center;color:var(--faint);font-size:13px}}</style></head><body><article class="sheet">
<div class="crumbs">{"".join(crumbs)}</div><h1>{e(rel.split('/')[-1])}</h1>{sa}
{cards}{f'<h2>Folders ({len(dirs)})</h2><ul>{sub}</ul>' if dirs else ''}{f'<h2>Files ({len(files)})</h2><ul>{fl}</ul>' if files else ''}{''.join(groups)}
<div class="foot">An archive by Anthony Peter Kuzub · <a href="https://wbsps.ca">WBSps.ca</a></div>
</article></body></html>
'''


def page_group(rel, k, files, back):
    """One kind folder of a module, its files listed as the folder's own page lists them."""
    fl = ''.join(f'<li><a href="{back}viewer.html?f={quote(rel + "/" + k + "/" + f)}">{e(f)}</a></li>' for f in files)
    return f'<h2><a href="{quote(k)}/">{k}</a> ({len(files)})</h2><ul>{fl}</ul>'


def main():
    ban, n = banned(), 0
    for tree in TREES:
        top = os.path.join(ROOT, tree)
        if not os.path.isdir(top):
            continue
        for root, dirs, files in os.walk(top):
            # code trees (a module's SOFTWARE/plugin crate, its build output) keep no archive pages
            dirs[:] = sorted(d for d in dirs if not d.startswith(('.', '_old_')) and d not in ('plugin', 'target', 'node_modules'))
            idx = os.path.join(root, 'index.html')
            if os.path.exists(idx) and MARK not in open(idx, encoding='utf-8', errors='replace').read(600):
                continue   # a real page (a model's, a job's, the ads timeline)
            rel = os.path.relpath(root, ROOT).replace(os.sep, '/')
            back = '../' * (rel.count('/') + 1)
            fs = sorted(f for f in files if listed(root, f) and f'{rel}/{f}' not in ban)
            # a module folder in kind folders: its files listed under each kind folder (KINDS: SCHEMATICS … OCR)
            kinds = [d for d in KINDS if d in dirs] if module_dir_of(os.path.join(root, 'x', 'x')) == root.replace(os.sep, '/') else []
            groups = []
            for k in kinds:
                kf = sorted(f for f in os.listdir(os.path.join(root, k)) if listed(os.path.join(root, k), f) and f'{rel}/{k}/{f}' not in ban)
                groups.append(page_group(rel, k, kf, back))
            open(idx, 'w', encoding='utf-8').write(page(rel, [(d, count(os.path.join(root, d))) for d in dirs if d not in kinds], fs, back,
                                                        groups))
            n += 1
    print(f'folder index pages: {n}')


if __name__ == '__main__':
    main()
