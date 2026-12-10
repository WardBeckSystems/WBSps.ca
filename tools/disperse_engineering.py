#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Empty the site's Engineering/ folder into the repos the files are about (user, 2026-12-06: "clean this folder
out ... move accordingly delete when done").

Engineering/ held the engineering builds of 2026-11: board conversions (PCB/<board>/: KiCad project, top/bottom SVGs,
board.json, README), CAM and plot files, OrCAD files, module IO and RTO-144 sheets, KiCad symbols, and a page for
each folder. Most of it was already copied into the repos. For each file:
  copy        the same bytes are in a public repo                     -> removed here
  older/newer a file of the same name sits where its folder's copies are (its home: the repo folder that holds
              the same bytes as its siblings; in IO/ and KICAD/ the siblings are the files of the same module)
              -> the newer one is kept (here newer: it replaces the repo's)
  moved       no counterpart, its folder has a home                   -> into that folder
  routed      no home: by the sub-assembly (SA14-nnn / 14-nnn), module (Mnnn) or product folder its path names
              -> SUBASSEMBLY / MODULES repo (KICAD/ for boards and symbols, PINOUTS/ for IO and RTO-144, SCHEMATICS/
              for CAM, plots, OrCAD) or the product's folder in its PRODUCTS repo
  page        index.html (the folder pages)                           -> Trash (the repo's README is its page)
Whatever has no home and no route is listed and left: nothing is guessed.

Reads:   git ls-files Engineering, every public clone (tools/wbs_home.py), tools/disperse_documents.copies_index
Writes:  the clones (files moved / replaced), committed with explicit paths and pushed; the Trash + tools/trash_log.csv;
         _catalog/engineering_dispersed.tsv (old path -> repo, path, how); the site's links to Engineering/ pages
Status:  one-off (2026-12-06)
Rerun:   yes; what has left Engineering/ is not seen again. --dry-run writes the plan only
Needs:   git, gh, gio; tools/wbs_home.py, tools/disperse_documents.py
Usage:
    python3 tools/disperse_engineering.py --dry-run     # counts and $TMPDIR/engineering_plan.tsv
    python3 tools/disperse_engineering.py               # move, commit, push, trash, relink
Related: tools/disperse_documents.py, tools/relink_media.py, tools/engineering/link_subassemblies.py
"""
import argparse
import collections
import csv
import datetime
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import wbs_home  # noqa: E402
import disperse_documents as DD  # noqa: E402

SRC = 'Engineering'
OUT = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'engineering_dispersed.tsv')
FLAT = {'IO', 'KICAD'}
KIND = {'PCB': 'KICAD', 'KICAD': 'KICAD', 'IO': 'PINOUTS', 'RTO-144': 'PINOUTS', 'CAM': 'SCHEMATICS',
        'Plots': 'SCHEMATICS', 'ORCAD': 'SCHEMATICS', 'M441M': 'SCHEMATICS'}


def unit_of(f):
    parts = f.split('/')
    if len(parts) > 2 and parts[1] in FLAT:
        return (parts[1], parts[2].split('.')[0])
    return tuple(parts[1:-1]) or ('',)


GENERIC = {'OLD', 'NEW', 'ORIGINAL', 'BACKUP', 'TEMP', 'TMP', 'WORK', 'ACAD', 'ORCAD', 'TANGO', 'GERBER', 'GERBERS',
           'DOC', 'DOCS', 'PCB', 'PLOTS', 'MASTER', 'MASTERS', 'MECHANIC', 'FILES', 'MISC', 'HELP', 'SOURCE'}


def routes(R):
    """name -> (repo, folder inside it) for sub-assemblies, modules and products."""
    out = {}
    for n, d in R.all.items():
        p = n.split('.')
        if p[0] == 'SUBASSEMBLY':
            m = re.match(r'SA14-(\d{3}[A-Z]?)', p[1])
            if m:
                out.setdefault('SA14-' + m.group(1), (n, ''))
        if p[0] == 'MODULES' and len(p) > 2:
            m = re.match(r'((?:R?M|RM)\d{3,4}[A-Z0-9]*)', p[2])
            if m:
                out.setdefault(m.group(1), (n, ''))
        if p[0] == 'CONSOLE' and len(p) > 2 and p[1] == 'MODEL':
            out.setdefault(p[2].upper(), (n, ''))
        if p[0] == 'SUBASSEMBLY':   # its name's words: IKR-10A -> IKR10A too
            for w in re.findall(r'[A-Z]{2,}-?\d+[A-Z]?', '.'.join(p[1:])[8:]):
                out.setdefault(w.replace('-', ''), (n, ''))
        if p[0] == 'PRODUCTS':
            for top, dirs, _ in os.walk(d):
                dirs[:] = [x for x in dirs if not x.startswith('.') and x.upper() not in
                           ('SIMULATION', 'MECHANICAL', 'KICAD', 'PINOUTS', 'SCHEMATICS', 'MANUALS', 'PHOTOS', 'OCR')]
                if top != d and os.path.basename(top).upper() not in GENERIC:
                    out.setdefault(os.path.basename(top).upper(), (n, os.path.relpath(top, d)))
                if top.count(os.sep) - d.count(os.sep) >= 2:
                    dirs[:] = []
    return out


LIBRARY = 'KiCad-Symbols'   # the libraries of every symbol (new repo, 2026-12-06)
CATALOG = {'boards.json', 'cam_index.json', 'orcad_index.json'}   # data about the old folder -> _catalog/engineering/


def route(f, table):
    parts = f.split('/')
    b = parts[-1]
    if b.endswith('.kicad_sym') and (b.startswith('WBS_') or b == 'RTO-144.kicad_sym'):
        return (LIBRARY, ''), ''
    if parts[1] == 'PCB' and len(parts) > 3:
        bj = os.path.join(*parts[:-1], 'board.json')
        if os.path.exists(bj):
            m = re.search(r'SA14-(\d{3})', open(bj, encoding='utf-8').read())
            if m and 'SA14-' + m.group(1) in table:
                return table['SA14-' + m.group(1)], 'KICAD'
    kind = KIND.get(parts[1], 'SCHEMATICS')
    names = parts[2:-1] if parts[1] not in FLAT else [parts[2].split('.')[0]]
    for comp in names + [os.path.basename(f)]:
        for m in re.finditer(r'\bSA ?14-(\d{3}[A-Z]?)|(?<![\d-])14-?(\d{3}[A-Z]?)(?![\d])', comp):
            k = 'SA14-' + (m.group(1) or m.group(2))
            for key in (k, k.rstrip('ABCDEFGHIJKLMNOPQRSTUVWXYZ')):
                if key in table:
                    return table[key], kind
        for m in re.finditer(r'\b(R?M\d{3,4}[A-Z0-9]*)', comp):
            for key in (m.group(1), re.sub(r'[A-Z]+\d*$', '', m.group(1))):
                if key in table:
                    return table[key], kind
            pre = [k for k in table if k.startswith(m.group(1))]
            if len({table[k] for k in pre}) == 1:
                return table[pre[0]], kind
        if comp.upper() in table:
            return table[comp.upper()], kind
        if comp.lower().startswith('premo'):
            return ('Premote.WBSps.ca', ''), kind
        if comp.replace('-', '').upper() in table:
            return table[comp.replace('-', '').upper()], kind
        for w in re.findall(r'[A-Za-z][A-Za-z0-9-]+', comp):
            if w.upper() in table and not re.match(r'(SA14|M\d)', w.upper()):
                return table[w.upper()], kind
    return None, kind


def in_repo(clone, b, names):
    """A file called b anywhere in the clone (its .git left out), or None."""
    if clone not in names:
        names[clone] = collections.defaultdict(list)
        for top, dirs, fs in os.walk(clone):
            dirs[:] = [x for x in dirs if x != '.git']
            for x in fs:
                names[clone][x].append(os.path.join(top, x))
    hits = names[clone].get(b)
    return hits[0] if hits else None


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--relink', action='store_true', help='after the move: point the site\'s links at the repos')
    ap.add_argument('--plan', default=os.path.join(os.environ.get('TMPDIR', '/tmp'), 'engineering_plan.tsv'))
    a = ap.parse_args()
    os.chdir(ROOT)
    if a.relink:
        return relink()
    R = DD.Repos()
    files = [f for f in DD.sh('git', 'ls-files', SRC).splitlines() if os.path.isfile(f)]
    print('indexing the public clones ...', flush=True)
    bysize, _ = DD.copies_index(R)
    copy = {}
    for f in files:
        if os.path.basename(f) != 'index.html' and os.path.getsize(f) > 200:
            copy[f] = next((x for x in bysize.get(os.path.getsize(f), []) if DD.same_bytes(f, x)), None)
    homes = collections.defaultdict(collections.Counter)
    for f, x in copy.items():
        if x:
            u = unit_of(f)
            code = re.sub(r"['-]+$", '', u[-1]) if u[0] in FLAT or f.split('/')[1] == 'RTO-144' else ''
            if code and code not in DD.repo_name(x):
                continue   # a shared blank (template, empty sheet) says nothing about where a module's files live
            homes[u][os.path.dirname(x)] += 1
    table = routes(R)
    plan = []   # (f, how, dest abs path or '')
    names = {}
    for f in files:
        b = os.path.basename(f)
        if b == 'index.html':
            plan.append((f, 'page', ''))
            continue
        if copy.get(f):
            plan.append((f, 'copy', copy[f]))
            continue
        if b in CATALOG:
            plan.append((f, 'catalog', os.path.join(ROOT, 'WBSps.ca', '_catalog', 'engineering', b)))
            continue
        h = homes.get(unit_of(f))
        twin = None
        if h:
            twin = next((os.path.join(d, b) for d in h if os.path.exists(os.path.join(d, b))), None) or \
                in_repo(DD._clone_of(h.most_common(1)[0][0]), b, names)
            dest, how = os.path.join(h.most_common(1)[0][0], b), 'moved'
        else:
            (hit, kind) = route(f, table)
            if not hit:
                plan.append((f, 'left', ''))
                continue
            repo, sub = hit
            clone = R.all.get(repo) or os.path.join(wbs_home.HOME, wbs_home.nest(repo))
            parts = f.split('/')
            rest = parts[2:-1] if parts[1] not in FLAT else []
            dest, how = os.path.join(clone, sub, kind if not sub else '', *rest, b), 'routed'
            twin = (dest if os.path.exists(dest) else None) or (in_repo(clone, b, names) if R.all.get(repo) else None)
        if twin:
            newer = not b.endswith('.html') and os.path.getmtime(f) > os.path.getmtime(twin) + 60
            plan.append((f, 'newer' if newer else 'older', twin))
        else:
            plan.append((f, how, dest))
    with open(a.plan, 'w', encoding='utf-8') as fh:
        for r in plan:
            fh.write('\t'.join(r) + '\n')
    c = collections.Counter((r[0].split('/')[1] if r[0].count('/') > 1 else '(root)', r[1]) for r in plan)
    hows = ['copy', 'older', 'newer', 'moved', 'routed', 'catalog', 'page', 'left']
    print(f'{"":10}' + ''.join(f'{h:>8}' for h in hows))
    for t in sorted({t for t, _ in c}):
        print(f'{t:10}' + ''.join(f'{c[(t, h)]:8}' for h in hows))
    left = [r[0] for r in plan if r[1] == 'left']
    for f in left[:40]:
        print('  left:', f)
    clash = [r for r in plan if r[1] == 'routed' and os.path.exists(r[2])]
    print(f'{len(clash)} routed onto an existing file')
    if a.dry_run or left or clash:
        return
    # act
    import shutil
    touched = collections.defaultdict(list)
    wbs_home.repos(refresh=True)   # a repo made for this run (KiCad-Symbols) too

    def repo_rel(p):
        d = DD._clone_of(p)
        return d, os.path.relpath(p, d)
    log = open(os.path.join(HERE, 'trash_log.csv'), 'a', encoding='utf-8', newline='')
    w = csv.writer(log)
    for f, how, dst in plan:
        if how in ('newer', 'moved', 'routed', 'catalog'):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.move(f, dst)
            if how != 'catalog':
                d, rel = repo_rel(dst)
                touched[d].append(rel)
        elif how == 'page':
            DD.sh('gio', 'trash', f)
            w.writerow([datetime.date.today().isoformat(), f, 'Engineering folder page; its files moved to their repos', ''])
        else:
            os.remove(f)
    log.close()
    with open(OUT, 'w', encoding='utf-8') as fh:
        fh.write('# Engineering/ (emptied 2026-12-06 by tools/disperse_engineering.py): old path -> repo, path, how\n')
        for f, how, dst in plan:
            if dst and how == 'catalog':
                fh.write(f'{f}\tWBSps.ca\t{os.path.relpath(dst, ROOT)}\t{how}\n')
            elif dst:
                d, rel = repo_rel(dst)
                fh.write(f'{f}\t{DD.repo_name(dst)}\t{rel}\t{how}\n')
            else:
                fh.write(f'{f}\t\t\t{how}\n')
    for d, paths in sorted(touched.items()):
        print(f'commit {os.path.relpath(d, wbs_home.HOME)}: {len(paths)}', flush=True)
        DD.commit_push(d, sorted(set(paths)), f'From the site\'s Engineering/ folder: {len(paths)} files that belong here '
                       '(newer board notes, boards, plots, CAM and OrCAD files)')
    for top, dirs, fs in os.walk(SRC, topdown=False):
        if not os.listdir(top):
            os.rmdir(top)
    print('done; Engineering/ left:', sum(len(fs) for _, _, fs in os.walk(SRC)) if os.path.isdir(SRC) else 0)




# ---- relink: the site's links into Engineering/ (run with --relink after the move) ----
GH = 'https://github.com/WardBeckSystems/'
RAW = 'https://raw.githubusercontent.com/WardBeckSystems/'
PAGES_URL = 'https://wardbecksystems.github.io/WBSps.ca/'
GH_LIB = 'https://github.com/WardBeckSystems/KiCad-Symbols'
LINK = re.compile(r'''((?:href|src)=["']|\]\()([^"'#?)]*?Engineering/[^"'#?)]*|[^"'#?)]*?Engineering/?)([^"')]*)(["')])''')
SHEETS = {'Engineering': 'PAGES/Engineering.html', 'Engineering/PCB': 'PAGES/Boards-in-KiCad.html',
          'Engineering/CAM': 'PAGES/Gerbers-and-Plots.html', 'Engineering/Plots': 'PAGES/Gerbers-and-Plots.html',
          'Engineering/ORCAD': 'PAGES/OrCAD-Schematics.html', 'Engineering/RTO-144': 'PAGES/RTO-144-Connections.html',
          'Engineering/IO': 'PAGES/RTO-144-Connections.html', 'Engineering/KICAD': GH_LIB}
IMG = ('.svg', '.png', '.jpg', '.jpeg', '.gif')


def relink():
    from urllib.parse import quote, unquote
    import json
    from relink_media import fnv, MOVED
    new = {}
    for ln in open(OUT, encoding='utf-8'):
        if ln.startswith('#'):
            continue
        f, repo, path, how = ln.rstrip('\n').split('\t')
        if repo and repo != 'WBSps.ca':
            new[f] = (repo, path)
    dirs = collections.defaultdict(collections.Counter)
    for f, (repo, path) in new.items():
        parts = f.split('/')
        for i in range(1, len(parts)):
            dirs['/'.join(parts[:i])][(repo, os.path.dirname(path))] += 1
    def target(old, in_src):
        old = old.rstrip('/')
        if old.endswith('/index.html'):
            old = old[:-11]
        b = os.path.basename(old)
        if old in new:
            repo, path = new[old]
            if b.endswith(' - RTO-144 Connections.html'):
                md = os.path.join(os.path.dirname(path), b[:-len(' - RTO-144 Connections.html')] + '.rto144.md')
                if os.path.exists(os.path.join(R_ALL()[repo], md)):
                    path = md
            if in_src and path.lower().endswith(IMG):
                return f'{RAW}{repo}/main/{quote(path)}'
            return f'{GH}{repo}/blob/main/{quote(path)}'
        if old in dirs or old == SRC:
            if old == SRC or len(dirs[old]) > 3 and old.count('/') == 1:
                return f'{GH}KiCad-Symbols' if old.endswith('KICAD') else None
            (repo, d), _ = dirs[old].most_common(1)[0]
            return f'{GH}{repo}/tree/main/{quote(d)}' if d else f'{GH}{repo}'
        return None
    changed, left = 0, collections.Counter()
    files = DD.sh('git', 'ls-files', '*.html', '*.md', '*.js', cwd=ROOT).splitlines()
    for page in files:
        p = os.path.join(ROOT, page)
        if page.startswith((SRC + '/', 'WBSps.ca/')) or not os.path.isfile(p):
            continue
        s = open(p, encoding='utf-8', errors='replace').read()
        if 'Engineering/' not in s:
            continue
        def sub(m):
            url = m.group(2)
            if url.startswith(PAGES_URL):
                old = unquote(url[len(PAGES_URL):])
            elif url.startswith(('http', '//', '$')) or 'viewer.html' in url:
                return m.group(0)
            else:
                old = os.path.normpath(os.path.join(os.path.dirname(page), unquote(url))).replace(os.sep, '/')
            if not old.startswith(SRC + '/') and old != SRC:
                return m.group(0)
            key = old[:-11] if old.endswith('/index.html') else old.rstrip('/')
            if key in SHEETS:
                t = SHEETS[key] if SHEETS[key].startswith('http') else \
                    os.path.relpath(os.path.join(ROOT, SHEETS[key]), os.path.dirname(p)).replace(os.sep, '/')
                if page.endswith('.md') and t.endswith('.html') and not t.startswith('http'):
                    t = t[:-5] + '.md'
                return m.group(1) + t + m.group(4)
            t = target(old, m.group(1).startswith('src'))
            if not t:
                left[old.split('/')[1] if '/' in old else old] += 1
                return m.group(0)
            return m.group(1) + t + m.group(4)
        t = LINK.sub(sub, s)
        if t != s:
            open(p, 'w', encoding='utf-8').write(t)
            changed += 1
    # viewer links keep their path: Engineering/<old> -> the clone path
    shards = collections.defaultdict(dict)
    for fn in os.listdir(MOVED):
        if fn.endswith('.json'):
            shards[fn[:-5]] = json.load(open(os.path.join(MOVED, fn), encoding='utf-8'))
    for f, (repo, path) in new.items():
        shards[fnv(f)[0]][f] = os.path.relpath(os.path.join(R_ALL()[repo], path), ROOT)
    for k, v in shards.items():
        json.dump(dict(sorted(v.items())), open(os.path.join(MOVED, k + '.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, separators=(',', ':'))
    print(f'relinked {changed} pages; links left (no home): {dict(left)}')


_R = None


def R_ALL():
    global _R
    if _R is None:
        _R = wbs_home.repos(refresh=True)
    return _R


if __name__ == '__main__':
    main()
