#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Sub-assemblies: every SA14-nnn board assembly its own repo, SUBASSEMBLY.SA14-nnn-<Title>, with a README.

gather() puts together everything known of each SA14-nnn (issues A, B ... are the same board and go in one repo):
    PAGES/Register-Circuit-boards-SA14-nnn.md   the drawings' title blocks: title, year, drawings, "Used in" modules
    Engineering/PCB/14-nnn*/board.json          the Tango / Eagle boards converted to KiCad; the folder the original
                                                file was found in names the module or product it was made for
    Engineering/ORCAD/*SA14-nnn*                OrCAD schematics, netlists and BOMs (orcad.json title)
(Engineering/ is the Engineering repo's clone.) scan_variants() walks every repo clone for drawings numbered
14-nnn-tt-sss (in the name, or read off the drawing: tools/dwg_number_audit.tsv) or named SA14-nnnX: sss is the
variant (001 = SA14-nnn, 002 = A, 003 = B ...). Each repo gets a README: title, years, Used in, the kind folders that
hold something, Boards (each linked to its page on the site, tools/engineering/link_subassemblies.py), OrCAD sets,
and the Variants table with every drawing linked on GitHub (RECOVERY.* named, not linked). A repo whose title got
better since the last run is renamed (its clone folder moved). --copy-drawings also duplicates each sub-assembly's
drawings (with their traced/EXTRACTED/OCR/KiCad companions), OrCAD sets and AutoCAD drawings into its repo from the
repos they come from: one copy of each file per repo; the originals stay (the user asked for copies in two places).

Reads:   PAGES/Register-Circuit-boards-SA14-nnn.md; the Engineering clone (PCB/, ORCAD/); every repo clone
         (tools/wbs_home.py); tools/dwg_number_audit.tsv; tools/module.gitignore
Writes:  each SUBASSEMBLY.SA14-nnn-<Title> clone: README.md, .gitignore (when missing), the clone folder renamed when
         the title changed; tools/subassemblies.json (repo -> sa, title, used, boards, orcad: read by
         tools/engineering/link_subassemblies.py); with --copy-drawings the copied files and tools/subassembly_copies.tsv
Status:  active (built 2026-11-27; boards linked to their pages 2026-12-06)
Rerun:   rewrites every SA README whole, renames clone folders, rewrites tools/subassemblies.json. Do not run it
         unasked: on 2026-12-06 a full rerun would have cut the "Used in" lists from 126 entries to 41 (45 repos
         shorter), because the register's Used in links now point at the module clones instead of <M>.md pages and
         gather() only took .md links. That parsing is fixed (every link on the line counts: a read-only gather()
         now rebuilds tools/subassemblies.json exactly), but the READMEs' variant scan has not been rerun since:
         run --dry-run and compare with tools/subassemblies.json first. The README footer it writes links WBSps.Kuzub.com.
Needs:   standard library

Usage:
    python3 tools/make_subassemblies.py --help
    python3 tools/make_subassemblies.py --dry-run                   # one line per SA (used, boards, orcad, drawings); nothing written
    python3 tools/make_subassemblies.py                             # every SA repo's README, tools/subassemblies.json
    python3 tools/make_subassemblies.py --copy-drawings --dry-run   # also list the drawings it would copy in
    python3 tools/make_subassemblies.py --copy-drawings             # also copy the drawings into each SA repo

Tutorial:
    1. Run --dry-run and compare its "used" column with tools/subassemblies.json: a list that got shorter means a
       source lost a link (the register, a board.json "source"); fix the source, not the README.
    2. Run it, then tools/engineering/link_subassemblies.py (it reads subassemblies.json to link boards and repos).
    3. Look at two or three SA READMEs (git -C <clone> diff), then commit inside each changed clone.
    4. --copy-drawings walks every clone and hashes files: slow. Read the dry-run list before copying; RULEBOOK 1.7
       allows these copies (sub-assembly drawings in two places), so never dedupe them afterwards.

Related: tools/engineering/link_subassemblies.py, tools/audit_dwg_numbers.py, tools/apply_dwg_names.py,
         tools/wbs_home.py, tools/make_transformers.py
"""
import argparse
import csv
import json
import os
import re
import shutil
import sys
from collections import defaultdict
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
G = wbs_home.HOME   # the official local copy of every repo
REG = os.path.join(TOP, 'WBSps.ca', 'PAGES', 'Register-Circuit-boards-SA14-nnn.md')
ENG = wbs_home.repo_dir('Engineering')   # the Engineering repo clone (the site's Engineering/ is its published copy)
PCB = os.path.join(ENG, 'PCB')
ORCAD = os.path.join(ENG, 'ORCAD')
SITE_PCB = os.path.join(TOP, 'Engineering', 'PCB')   # a board's page on the site
KINDS = ['SCHEMATICS', 'MECHANICAL', 'KICAD', 'MANUALS', 'PHOTOS', 'OCR']
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
OWNER = 'WardBeckSystems'
JUNK = re.compile(r'(?i)^(schematic$|all resistors are|ase noleh|last component|unless all|parts list|iii\)|\d+ p1 connector)')
PARENT = re.compile(r'\b(R?M\d{3,4}[A-Z]{0,3}|POD\s?\d+[A-Z]?|AP\d{5}|D\d{4}[A-Z]?|IKR-?\d+[A-Z]?|microCOM(?: II)?)\b')


def clean(s):
    s = re.sub(r'^B\s+14-\d+-\d+-\d+(?:-\d+)?\s*-\s*', '', s)
    s = re.sub(r'^(?:PARTS LIST\s+)?(SA)?14-\d+[A-Z]*\s*(?:/|-)?\s*', '', s, flags=re.I)
    s = re.sub(r'\s*(?:/\s*)?(SCHEMATIC|COMPONENT LAYOUT|FUNCTIONAL|LAYOUT)\s*-?\s*$', '', s, flags=re.I)
    s = re.sub(r'\s*-\s*ASSEMBLY\s*-?\s*$', ' ASSEMBLY', s, flags=re.I).strip(' -/;')
    s = re.sub(r'^(?:POD\s?\d+[A-Z]?|R?M\d{3,4}[A-Z]*)\s*-\s*', '', s).strip()   # the parent's name in front
    s = re.sub(r'(?i)\(orcad\)|^\d{2}-\d{3}(?:\s|$)|\b14-\d+[-_\d]*\b', '', s).strip(' -/;')
    return '' if JUNK.match(s) or re.fullmatch(r'(AP\d+|M\d+[A-Z]*|POD\s*\d+|\(ORCAD\).*)', s) else s


def title_case(s):
    small = {'and', 'or', 'of', 'to', 'the', 'a'}
    s = re.sub(r'(?i)\bpramplifier\b', 'Preamplifier', s)
    w = re.sub(r'\s+', ' ', s).strip().split(' ')
    return ' '.join(x if re.search(r'\d|^(VU|DC|AC|SR|PA|IKR|LED|PCB|CPU|SA|II|III)$', x) else
                    (x.lower() if x.lower() in small and i else x.capitalize()) for i, x in enumerate(w))


def gather():
    """{nnn: {title, titles, used, drawings, boards, orcad, years}} from the register, Engineering/PCB and ORCAD."""
    sa = defaultdict(lambda: dict(titles=[], used=set(), drawings=[], boards=[], orcad=[], years=set()))
    with open(REG, encoding='utf-8') as fh:
        t = fh.read()
    for blk in re.split(r'(?m)^<a id="[^"]+"></a>\s*$', t)[1:]:
        m = re.search(r'^### SA14-(\d+)[A-Z]* — (.*)$', blk, re.M)
        if not m:
            continue
        e = sa[m.group(1)]
        e['titles'].append(clean(m.group(2)))
        u = re.search(r'^Used in: (.*)$', blk, re.M)
        if u:
            # every link on the line: the register links each module to its clone now, not to <M>.md
            e['used'] |= set(re.findall(r'\[([^\]]+)\]\([^)]+\)', u.group(1)))
        y = re.search(r'\[(\d{4})\\?\|', blk)
        if y:
            e['years'].add(y.group(1))
        for name, href in re.findall(r'\[([^\]]+\.(?:jpg|png|pdf|tif|svg))\]\(([^)]+)\)', blk, re.I):
            e['drawings'].append((name, href))
    for d in sorted(os.listdir(PCB)):
        m = re.match(r'14-(\d+)([A-Z]*)\b(?:\s*-\s*(.*))?$', d)
        if not m or not os.path.isdir(os.path.join(PCB, d)):
            continue
        e = sa[m.group(1)]
        e['boards'].append(d)
        rest = re.sub(r'^SA14-\d+[A-Z]*\s*', '', m.group(3) or '')
        if rest:
            e['titles'].append(clean(rest))
            e['used'] |= set(PARENT.findall(rest))
        try:
            src = json.load(open(os.path.join(PCB, d, 'board.json'))).get('source', '')
        except (OSError, ValueError):
            src = ''
        e['used'] |= {p.replace(' ', '') for p in PARENT.findall(src.replace('_', ' '))}
    for d in sorted(os.listdir(ORCAD)):
        m = re.search(r'SA14-(\d+)', d)
        if m and os.path.isdir(os.path.join(ORCAD, d)):
            e = sa[m.group(1)]
            e['orcad'].append(d)
            try:
                e['titles'].append(clean(json.load(open(os.path.join(ORCAD, d, 'orcad.json'))).get('title', '')))
            except (OSError, ValueError):
                pass
    for n, e in sa.items():
        norm = {}
        for u in e['used']:
            k = re.sub(r'[\s-]', '', u).upper()
            norm.setdefault(k, u.replace(' ', ''))
        e['used'] = set(norm.values())   # "POD 7" and "POD7" are one
    for n, e in sa.items():   # M405P is matched into almost every register entry (a database mix-up): kept only alone
        if len(e['used']) > 1:
            e['used'].discard('M405P')
        e['titles'] = [x for x in e['titles'] if x]
        e['title'] = title_case(max(e['titles'], key=lambda x: (e['titles'].count(x), len(x)))) if e['titles'] else ''
    return dict(sorted(sa.items(), key=lambda x: int(x[0])))


# Drawing numbers 14-nnn-tt-sss: nnn the sub-assembly, tt the kind of drawing, sss the variant
# (001 = SA14-nnn, 002 = SA14-nnnA, 003 = SA14-nnnB ...): 109 = M527, 109A = M462C/M562C, 109B = M528.
DWG = re.compile(r'(?<![\d-])B?\s?14-(\d{3})-(\d{2})-(\d{3})(?![\d])')
SAN = re.compile(r'\bSA ?14-(\d{3})([A-Z]?)\b')
DTYPE = {'01': 'functional', '02': 'schematic', '03': 'assembly', '04': 'mechanical', '06': 'component layout'}
SKIP_TOP = {'Intercom', 'Console', 'CONSOLES', 'WBSps.ca', '_audit', '_stage', 'PHOTOS', 'DOCUMENTS'}
DERIVED = re.compile(r'\((traced|EXTRACTED)\)|\.(md|json|html|bak|kicad_sch|svg|dxf)$', re.I)
DRAWN = re.compile(r'\.(jpe?g|png|gif|tiff?|bmp|pdf|dwg)$', re.I)   # drawings; OrCAD sets go separately
AUDIT = os.path.join(TOP, 'tools', 'dwg_number_audit.tsv')


def variant(sss):
    """The variant letter of a drawing's sss: 001 -> '', 002 -> 'A', 003 -> 'B' ..."""
    k = int(sss) - 1
    return '' if k <= 0 else chr(ord('A') + k - 1) if k <= 26 else f'/{sss}'


def repo_of(path):
    """The clone (a folder holding .git) a path under Github.WardBeckSystems is in, or None."""
    p = os.path.dirname(path)
    while p.startswith(G) and p != G:
        if os.path.exists(os.path.join(p, '.git')):
            return p
        p = os.path.dirname(p)
    return None


def scan_variants():
    """{nnn: {variant letter: [(drawing number or '', repo, path in repo)]}} from the repo clones: the number in
    the file name, the number read off the drawing (tools/dwg_number_audit.tsv), or SA14-nnnX in the name."""
    inside = {}
    if os.path.exists(AUDIT):
        with open(AUDIT, encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh, delimiter='\t'))
        for r in rows:
            nums = [n for n in r['numbers'].split() if n.startswith('14-')]
            if len(nums) == 1:
                inside[os.path.join(G, r['path'])] = nums[0]
    out = defaultdict(lambda: defaultdict(list))
    seen = set()
    for top, tdir in sorted(wbs_home.repos().items()):   # every clone, wherever its folder is
        if top in SKIP_TOP or top.startswith(('SUBASSEMBLY.', 'ENGINEERING.')) or not os.path.isdir(tdir):
            continue
        for dp, dns, fns in os.walk(tdir):
            dns[:] = [d for d in dns if d not in ('.git', 'OCR', '_traces')]
            for fn in fns:
                if DERIVED.search(fn) or not DRAWN.search(fn):
                    continue
                path = os.path.join(dp, fn)
                m, s = DWG.search(fn), SAN.search(fn)
                num = '-'.join(('14',) + m.groups()) if m else inside.get(path, '')
                if num:
                    nnn, letter = num.split('-')[1], variant(num.split('-')[3])
                elif s:
                    nnn, letter = s.group(1), s.group(2)
                else:
                    continue
                repo = repo_of(path)
                if not repo:
                    continue
                key = (os.path.basename(repo), os.path.relpath(path, repo))
                if key in seen:
                    continue
                seen.add(key)
                out[nnn].setdefault(letter, []).append((num,) + key)
    return out


ORCAD_EXT = re.compile(r'\.(DSN|SCH|PLT|BOM|NET|LIB|OLB|DBK|INF|INX|CFG|BCF|LST|TXT|LOG|DAT)$', re.I)
SANUM = re.compile(r'(?<![\dA-Z])(?:SA)?\s?14-?(\d{3})(?!\d)', re.I)


def sha(path):
    import hashlib
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def companions(path):
    """The drawing and what was made from it: (traced)/(EXTRACTED) siblings, the OCR note, the KiCad sheet."""
    dp, fn = os.path.split(path)
    stem = os.path.splitext(fn)[0]
    repo = repo_of(path)
    out = [(path, None)]
    for x in os.listdir(dp):
        if x != fn and (x.startswith(stem + ' (traced)') or x.startswith(stem + ' (EXTRACTED)') or x == fn + '.md'):
            out.append((os.path.join(dp, x), None))
    for kind, name in (('OCR', fn + '.md'), ('KICAD', stem + '.kicad_sch')):
        q = os.path.join(repo, kind, name)
        if os.path.isfile(q):
            out.append((q, kind))
    return out


def copy_in(src, dest_dir, have, log):
    """Copy src into dest_dir unless the same bytes are already anywhere in that sub-assembly repo (one copy of each
    file per repo); a different file of the same name gets (2)."""
    m = wbs_home.path_re().search('Github.WardBeckSystems/' + os.path.relpath(dest_dir, G).replace(os.sep, '/') + '/')
    repo = wbs_home.repo_dir(m.group(1))
    if repo not in have:
        have[repo] = set()
        for dp, dns, fns in os.walk(repo):
            dns[:] = [d for d in dns if d != '.git']
            have[repo] |= {sha(os.path.join(dp, f)) for f in fns if f not in ('README.md', '.gitignore')}
    h = sha(src)
    if h in have[repo]:
        return
    os.makedirs(dest_dir, exist_ok=True)
    fn = os.path.basename(src)
    dst = os.path.join(dest_dir, fn)
    k = 2
    while os.path.exists(dst):
        b, e = os.path.splitext(fn)
        dst = os.path.join(dest_dir, f'{b} ({k}){e}')
        k += 1
    shutil.copy2(src, dst)
    have[repo].add(h)
    log.append((os.path.relpath(src, G), os.path.relpath(dst, G)))


def copy_drawings(sa, names, dry):
    """Every sub-assembly's drawings duplicated into its own repo from the repo they come from (originals stay):
    the variant drawings and their companions, and the OrCAD sets (SA14nnn / 14-nnn .DSN .SCH .PLT ...)."""
    log, have = [], {}
    vs = scan_variants()
    for nnn, byv in vs.items():
        name = names.get(nnn)
        if not name:
            continue
        for v, ds in byv.items():
            for num, repo, rel in ds:
                if repo.startswith('RECOVERY.'):
                    continue
                src = os.path.join(wbs_home.repo_dir(repo), rel)
                kind = rel.split(os.sep)[0] if os.sep in rel and rel.split(os.sep)[0] in KINDS else 'SCHEMATICS'
                for p, k in companions(src):
                    if not dry:
                        copy_in(p, os.path.join(wbs_home.repo_dir(name), k or kind), have, log)
                    else:
                        log.append((os.path.relpath(p, G), os.path.join(name, k or kind)))
    inside = {}
    if os.path.exists(AUDIT):
        with open(AUDIT, encoding='utf-8') as fh:
            rows = list(csv.DictReader(fh, delimiter='\t'))
        for r in rows:
            nums = {n.split('-')[1] for n in r['numbers'].split() if n.startswith('14-')}
            if len(nums) == 1:
                inside[os.path.join(G, r['path'])] = nums.pop()
    done = {os.path.join(G, f) for f, _ in log}
    generic = {'ORCAD', 'ORCADWIN', 'ACAD', 'TANGO', 'SCHEMATICS', 'MECHANICAL', 'MECHANIC', 'ISS1', 'ISS2', 'OLD', 'OBSOLETE', 'PCB'}
    for top, tdir in sorted(wbs_home.repos().items()):   # OrCAD sets and AutoCAD drawings: Engineering and the module repos
        if top in SKIP_TOP or top.startswith(('SUBASSEMBLY.', 'RECOVERY.', 'ENGINEERING.')) or not os.path.isdir(tdir):
            continue
        for dp, dns, fns in os.walk(tdir):
            dns[:] = [d for d in dns if d not in ('.git', 'OCR', '_traces')]
            anc = []   # the SA14-nnn folder this is in (up to three levels up)
            q = dp
            for _ in range(3):
                m = SANUM.match(os.path.basename(q))
                if m:
                    anc = [m.group(1), os.path.basename(q)]
                    break
                q = os.path.dirname(q)
            for f in fns:
                cad = re.search(r'\.(dwg|dxf)$', f, re.I)
                if not (ORCAD_EXT.search(f) or cad) or DERIVED.search(f.replace('.dxf', '')) or '(traced)' in f:
                    continue
                path = os.path.join(dp, f)
                if path in done:
                    continue
                m = SANUM.search(f)
                nnn = m.group(1) if m else inside.get(path) or (anc[0] if anc else None)
                name = names.get(nnn)
                if not name:
                    continue
                label = anc[1] if anc and anc[0] == nnn else next(
                    (x for x in (os.path.basename(dp), os.path.basename(os.path.dirname(dp)))
                     if x.upper() not in generic), os.path.basename(dp))
                dest = os.path.join(wbs_home.repo_dir(name), 'MECHANICAL' if cad else 'SCHEMATICS', 'ACAD' if cad else 'ORCAD', label)
                if dry:
                    log.append((os.path.relpath(path, G), os.path.relpath(dest, G)))
                else:
                    copy_in(path, dest, have, log)
    if dry:   # the list on screen: tools/subassembly_copies.tsv keeps the record of the real copies
        for src, dst in log:
            print(f'  {src}  ->  {dst}')
        print(f'{len(log)} files would be duplicated into the sub-assembly repos (dry run: nothing written)')
        return
    with open(os.path.join(TOP, 'tools', 'subassembly_copies.tsv'), 'w', newline='', encoding='utf-8') as fh:
        w = csv.writer(fh, delimiter='\t')
        w.writerow(['from', 'to'])
        w.writerows(log)
    print(f'{len(log)} files duplicated into the sub-assembly repos (tools/subassembly_copies.tsv)')


def gh(repo, rel):
    """A file's page on GitHub."""
    return f'https://github.com/{OWNER}/{repo}/blob/HEAD/{quote(rel)}'


def variants_md(n, vs):
    """The variants table and, per variant, its drawings (drawing-numbered first)."""
    if not vs:
        return []
    nnn = f'{int(n):03d}'
    lines = ['## Variants', '',
             f'Drawing numbers read `14-{nnn}-tt-sss`: tt the kind of drawing (02 schematic, 06 component layout …), '
             'sss the variant (001 this board, 002 A, 003 B …).', '',
             '| Variant | Drawing numbers | Used in |', '|---|---|---|']
    order = sorted(vs, key=lambda v: (len(v), v))
    for v in order:
        nums = sorted({d[0] for d in vs[v] if d[0]})
        used = sorted({re.sub(r'^(MODULES\.[A-Z-]+\.|CONSOLE\.(MODEL\.)?|INTERCOM\.|PRODUCTS\.|RECOVERY\.)', '', d[1]).split('-')[0]
                       for d in vs[v] if not d[1].startswith('RECOVERY.')})
        lines.append(f'| SA14-{nnn}{v} | ' + (' · '.join(f'{x} ({DTYPE.get(x.split("-")[2], "type " + x.split("-")[2])})'
                                                        for x in nums) or '—') + f' | {" · ".join(used)} |')
    lines.append('')
    for v in order:
        lines += [f'### SA14-{nnn}{v}', '']
        for num, repo, rel in sorted(vs[v], key=lambda d: (not d[0], d[0], d[1], d[2])):
            name = os.path.basename(rel)   # RECOVERY.* is private: named, not linked
            lines.append((f'- {name}' if repo.startswith('RECOVERY.') else f'- [{name}]({gh(repo, rel)})') + (f' — {num}' if num and num not in rel else '')
                         + f' · `{repo}`')
        lines.append('')
    return lines


def repo_name(n, e):
    """SUBASSEMBLY.SA14-<n>-<Title-Words> (bare SUBASSEMBLY.SA14-<n> with no title)."""
    slug = re.sub(r'[^A-Za-z0-9]+', '-', e['title']).strip('-')
    return f'SUBASSEMBLY.SA14-{n}' + (f'-{slug}' if slug else '')


def readme(n, e, name):
    """The SA repo's README.md text."""
    lines = [f'# SA14-{n}' + (f' · {e["title"]}' if e['title'] else ''), '',
             f'Ward-Beck Systems sub-assembly SA14-{n}' + (f', {", ".join(sorted(e["years"]))}' if e['years'] else '') +
             '. A circuit-board assembly used inside modules and products; issues A, B … are kept here together.', '']
    if e['used']:
        lines += ['## Used in', '', ' · '.join(f'[{u}]({SITE}PAGES/{u.replace(" ", "%20")}.html)' for u in sorted(e['used'])), '']
    what = {'SCHEMATICS': 'schematics, component layouts, OrCAD projects (SCHEMATICS/ORCAD)',
            'MECHANICAL': 'board outlines, brackets, assemblies',
            'KICAD': 'the board files converted to KiCad (one folder per board issue), top and bottom renders',
            'MANUALS': 'parts lists, manual pages', 'PHOTOS': 'photographs of the board', 'OCR': 'the note of every file'}
    here = wbs_home.repo_dir(name)
    full = [k for k in KINDS if os.path.isdir(os.path.join(here, k)) and any(os.scandir(os.path.join(here, k)))]
    if full:   # only the folders that hold something
        lines += ['| Folder | What is in it |', '|---|---|'] + [f'| [{k}/]({k}/) | {what[k]} |' for k in full] + ['']
    if e['boards']:
        # each board to its page on the site (tools/engineering/link_subassemblies.py)
        lines += ['## Boards', ''] + [f'- [{b}]({SITE}Engineering/PCB/{quote(b)}/)'
                                      if os.path.isdir(os.path.join(SITE_PCB, b)) else f'- `{b}`' for b in e['boards']] + ['']
    if e['orcad']:
        lines += ['## OrCAD', ''] + [f'- `{o}`' for o in e['orcad']] + ['']
    if e.get('variants'):   # the drawings found in the repo clones, by variant (replaces the old site links)
        lines += variants_md(n, e['variants'])
    elif e['drawings']:
        lines += ['## Drawings (in the module and console repos)', '']
        for name, href in e['drawings']:
            h = href if href.startswith('http') else SITE + os.path.normpath(os.path.join('PAGES', href)).replace(os.sep, '/')
            lines.append(f'- [{name}]({h})')
        lines.append('')
    lines += ['---', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca) · archive by Anthony Peter Kuzub · '
              '[WBSps.ca](https://WBSps.ca) · [WBSps.Kuzub.com](https://WBSps.Kuzub.com)', '']
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description='Every SA14-nnn sub-assembly its own repo (README, subassemblies.json).')
    ap.add_argument('--dry-run', action='store_true', help='print what it finds, write nothing')
    ap.add_argument('--copy-drawings', action='store_true', help='also copy each SA\'s drawings into its repo (slow)')
    a = ap.parse_args()
    dry = a.dry_run
    sa = gather()
    vs = scan_variants()
    for n, e in sa.items():
        e['variants'] = vs.get(f'{int(n):03d}', {})
    gi_f = os.path.join(TOP, 'tools', 'module.gitignore')
    gi = ''
    if os.path.exists(gi_f):
        with open(gi_f, encoding='utf-8') as fh:
            gi = fh.read()
    index = {}
    for n, e in sa.items():
        name = repo_name(n, e)
        index[name] = dict(sa=f'SA14-{n}', title=e['title'], used=sorted(e['used']), boards=e['boards'], orcad=e['orcad'])
        print(f'{name:60} used {",".join(sorted(e["used"]))[:40]:40} boards {len(e["boards"])} orcad {len(e["orcad"])} drawings {len(e["drawings"])}')
        if dry:
            continue
        d = wbs_home.repo_dir(name)
        old = [x for x in wbs_home.repos() if x.startswith(f'SUBASSEMBLY.SA14-{n}') and x != name and
               re.match(rf'SUBASSEMBLY\.SA14-{n}(?:-|$)', x)]
        for o in old:   # renamed since the last run (a better title): move the clone folder
            if not os.path.exists(d):
                os.rename(wbs_home.repo_dir(o), d)
        os.makedirs(d, exist_ok=True)   # kind folders only when something goes in them (no empty folders)
        with open(os.path.join(d, 'README.md'), 'w', encoding='utf-8') as fh:
            fh.write(readme(n, e, name))
        if gi and not os.path.exists(os.path.join(d, '.gitignore')):
            with open(os.path.join(d, '.gitignore'), 'w', encoding='utf-8') as fh:
                fh.write(gi)
    if a.copy_drawings:
        copy_drawings(sa, {f'{int(n):03d}': repo_name(n, e) for n, e in sa.items()}, dry)
    if not dry:
        with open(os.path.join(TOP, 'tools', 'subassemblies.json'), 'w', encoding='utf-8') as fh:
            json.dump(index, fh, indent=1)
    print(f'{len(sa)} sub-assemblies' + (' (dry run: nothing written)' if dry else f' in {G}'))


if __name__ == '__main__':
    main()
