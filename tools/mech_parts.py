#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Mechanical (Metal Shop) parts filed into each product's repo, and its parts table synthesized from them.

The data is <repo>/MECHANICAL/parts.json: one entry per WBS-CUSTOM / Metal Shop part the product uses (part number,
name, catalogue name, RoHS, shop group, product). --import reads a Metal Shop catalogue list (path / part / catalogue
name / description, columns 3+ spaces or a tab apart), finds the owning repo and product of each part from its part
number (RULES, first match wins) and merges it into that repo's parts.json. Then, for every repo holding a parts.json,
it writes MECHANICAL/README.md (the parts table, by product) and a <!-- mechanical --> block in the repo README
pointing at it. Parts whose owner can't be told from the part number are reported, not filed.

Reads:   every clone under Github.WardBeckSystems (tools/wbs_home.py) and its MECHANICAL/parts.json; with --import, a
         Metal Shop catalogue list (text)
Writes:  <repo>/MECHANICAL/parts.json (--import only), <repo>/MECHANICAL/README.md, the <!-- mechanical --> block of
         <repo>/README.md (added before "Part of the Ward-Beck..." or the closing ---, else at the end)
Status:  active (first run 2026-12-05: the Metal Shop catalogue filed into the PRODUCTS.*, CONSOLE.MODEL.R2K and
         M7000 repos)
Rerun:   safe: the READMEs are rewritten from parts.json each time; --import merges by part number (a part already
         filed is replaced by the new line, nothing else is lost)
Needs:   standard library

Usage:
    python3 tools/mech_parts.py --help
    python3 tools/mech_parts.py --dry-run                     # repos it would rewrite; nothing written
    python3 tools/mech_parts.py --import LIST --dry-run       # where each listed part would be filed; nothing written
    python3 tools/mech_parts.py --import LIST                 # file the list into the repos' parts.json, then synthesize
    python3 tools/mech_parts.py                               # synthesize every repo that has MECHANICAL/parts.json

Tutorial:
    1. Export the Metal Shop catalogue list as text (one part a line, columns 3+ spaces or a tab apart).
    2. Run --import LIST --dry-run and read the "NO OWNER" lines: add a rule to RULES (and product_of when the product
       comes from the number) for each family that should have a home.
    3. Run --import LIST; then look at one repo's MECHANICAL/README.md and the "Mechanical parts" section of its README.
    4. To correct a part, edit its repo's MECHANICAL/parts.json and run without --import: never edit the README.
    5. Commit inside each changed repo (MECHANICAL/parts.json, MECHANICAL/README.md, README.md).

Related: tools/wbs_home.py, tools/make_subassemblies.py
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

SOURCE = 'WBS-CUSTOM / Metal Shop catalogue'
# part number → (repo, product); first match wins. Products are the repo's own folder names where it has them.
RULES = [
    (r'^7000-', 'MODULES.COMMUNICATION.M7000-7000-Series-Intercom', '7000 Series'),
    (r'^8100MP-|^8100-', 'PRODUCTS.MP-8100', 'MP series chassis'),
    (r'^82-0(0[2-9]|1)|^8212-|^MF8212', 'PRODUCTS.MF8200', 'MF8210 / MF8212 frame'),
    (r'^82-0[78]', 'PRODUCTS.MF8200', 'MF8200 terminations and power supply'),
    (r'^8205-', 'PRODUCTS.MF8200', '8200 series DA cards'),
    (r'^ABB-', 'PRODUCTS.BITBUDDY', 'ABB1'),
    (r'^ABS-', 'PRODUCTS.BITBUDDY', 'ABS1'),
    (r'^AMS16A2-', 'PRODUCTS.AMS', 'AMS16-2A'),
    (r'^AMS2-', 'PRODUCTS.AMS', 'AMS2'),
    (r'^AMS4-', 'PRODUCTS.AMS', 'AMS4'),
    (r'^AMS82-', 'PRODUCTS.AMS', 'AMS8-2'),
    (r'^AMS8-M19$', 'PRODUCTS.MLC', 'MLC8B'),
    (r'^AMS8-M21$', 'PRODUCTS.AMS', 'AMS8-1AAEM'),
    (r'^AMS8-M22$', 'PRODUCTS.AMS', 'AMS8-1BA'),
    (r'^AMS8-M23$', 'PRODUCTS.AMS', 'AMS8-1CA'),
    (r'^AMS8-M24$', 'PRODUCTS.AMS', 'AMS8-1A'),
    (r'^AMS8-', 'PRODUCTS.AMS', 'AMS8-1'),
    (r'^AMX9A-', 'PRODUCTS.AMX', 'AMX9A'),
    (r'^DEMUX4-', 'PRODUCTS.DEMUX4', 'DEMUX-4'),
    (r'^DMS1-', 'PRODUCTS.DMS', 'DMS1'),
    (r'^DME64N-', 'PRODUCTS.CUSTOM-SYSTEMS', 'DME64N custom panels'),
    (r'^GR200|^R201|^R250|^MF250', 'CONSOLE.MODEL.R2K', None),
    (r'^IMP', 'PRODUCTS.IMP', None),
    (r'^MF6220-', 'PRODUCTS.OPENGEAR', 'MF6220 frame'),
    (r'^micro', 'PRODUCTS.MICRO', None),
    (r'^MLC8-M11$', 'PRODUCTS.MLC', 'MLC8B'),
    (r'^MLC8-M1$', 'PRODUCTS.MLC', 'MLC8A'),
    (r'^MLC8-M6$', 'PRODUCTS.MLC', 'MLC8R'),
    (r'^MLC8-', 'PRODUCTS.MLC', 'MLC8'),
    (r'^POD-0', 'PRODUCTS.PODS', 'POD series (shared)'),
    (r'^POD', 'PRODUCTS.PODS', None),
    (r'^QSP-', 'PRODUCTS.OBSOLETE', 'QSP-2'),
    (r'^R257', 'PRODUCTS.OBSOLETE', 'R257'),
    (r'^RAV24-', 'PRODUCTS.AV', 'RA24'),
    (r'^RLM', 'PRODUCTS.RLM', None),
    (r'^SLM', 'PRODUCTS.SLM', None),
    (r'^XTM4-', 'PRODUCTS.XTM4', 'XTM4'),
    (r'^32ME-', 'PRODUCTS.32ME', '32ME'),
]

def product_of(pn, repo):
    """The product inside a repo, from the part number itself."""
    if repo == 'PRODUCTS.PODS':
        m = re.match(r'POD(\d+[A-Z]?)', pn)
        n = m.group(1) if m else ''
        n = re.sub(r'^(29|30|2)[ELXR]$', r'\1', n)          # POD29E/L/X, POD30R, POD2R → their POD
        return 'POD' + n
    if repo == 'PRODUCTS.MICRO':
        return {'microamp': 'microAMP', 'microdemux': 'microDEMUX', 'micromatch': 'microMATCH'}[pn.split('-')[0].lower()]
    if repo == 'PRODUCTS.IMP':
        m = re.match(r'IMP(\d{6})', pn)
        return 'IMP' + m.group(1) if m else 'IMP series (shared)'
    if repo == 'PRODUCTS.RLM':
        return 'RLM24' if pn.startswith('RLM24') else 'RLM2'
    if repo == 'PRODUCTS.SLM':
        return 'SLM8' if pn.startswith('SLM8') else 'SLM1'
    if repo == 'CONSOLE.MODEL.R2K':
        return {'GR': 'GR200 blank panel', 'R2': None, 'MF': 'MF250 / MF251 frame'}.get(pn[:2]) or re.match(r'R\d+', pn).group(0)
    return None

def parse(path):
    """The WBS-CUSTOM lines of a Metal Shop catalogue list: [{part, name, catalogue, rohs, shop}]."""
    out = []
    with open(path, encoding='utf-8') as fh:
        lines = fh.readlines()
    for line in lines:
        f = [x.strip() for x in re.split(r'\s{3,}|\t+', line.rstrip()) if x.strip()]
        if len(f) < 3 or not f[0].startswith('WBS-CUSTOM'):
            continue
        group = [g.strip() for g in f[0].split('/')[2:] if g.strip()]
        pn, cat = f[1], f[2]
        desc = f[3] if len(f) > 3 else cat
        rohs = cat.startswith('RoHS ')
        out.append({'part': pn, 'name': desc, 'catalogue': cat[5:] if rohs else cat, 'rohs': rohs,
                    'shop': ' / '.join(['Metal Shop'] + group)})
    return out

def owner(pn):
    """(repo, product) of a part number from RULES, or (None, None)."""
    for pat, repo, prod in RULES:
        if re.search(pat, pn):
            return repo, prod or product_of(pn, repo)
    return None, None

def kind(p):
    """Front / rear panels, Front panels, Rear panels or Parts, from the shop group and name."""
    s = (p['shop'] + ' ' + p['name']).upper()
    if 'FRONT' in s and 'REAR' in s:
        return 'Front / rear panels'
    if 'FRONT' in s:
        return 'Front panels'
    if 'REAR' in s:
        return 'Rear panels'
    return 'Parts'

def synth(repo_dir, name):
    """MECHANICAL/README.md and the README's mechanical block of one repo, from its MECHANICAL/parts.json."""
    d = os.path.join(repo_dir, 'MECHANICAL')
    with open(os.path.join(d, 'parts.json'), encoding='utf-8') as fh:
        data = json.load(fh)
    parts = data['parts']
    L = [f'# {name} — mechanical parts', '',
         f'The custom metal, plastic and lens parts made for these products ({data["source"]}). '
         'RoHS = the part is made to the RoHS (lead-free) spec.', '']
    for prod in sorted({p['product'] for p in parts}, key=lambda s: (s.endswith('(shared)') is False, s)):
        ps = [p for p in parts if p['product'] == prod]
        L += [f'## {prod}', '', '| Part | Name | Kind | RoHS |', '|---|---|---|---|']
        for p in sorted(ps, key=lambda p: (kind(p), p['part'])):
            L.append(f'| `{p["part"]}` | {p["name"]} | {kind(p)} | {"yes" if p["rohs"] else ""} |')
        L.append('')
    L += ['---', f'Synthesized by `tools/mech_parts.py` from `MECHANICAL/parts.json` ({len(parts)} parts).', '']
    with open(os.path.join(d, 'README.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(L))
    rd = os.path.join(repo_dir, 'README.md')
    blk = (f'<!-- mechanical: tools/mech_parts.py -->\n## Mechanical parts\n\n'
           f'{len(parts)} custom Metal Shop parts (panels, covers, brackets, lenses, standoffs): '
           f'[MECHANICAL/README.md](MECHANICAL/README.md).\n<!-- /mechanical -->')
    if os.path.exists(rd):
        with open(rd, encoding='utf-8') as fh:
            t = fh.read()
    else:
        t = f'# {name}\n'
    if '<!-- mechanical' in t:
        t = re.sub(r'<!-- mechanical.*?<!-- /mechanical -->', blk, t, flags=re.S)
    else:
        m = re.search(r'\n(Part of the Ward-Beck|---\n)', t)
        t = t[:m.start()] + '\n' + blk + '\n' + t[m.start():] if m else t.rstrip() + '\n\n' + blk + '\n'
    with open(rd, 'w', encoding='utf-8') as fh:
        fh.write(t)
    return ['MECHANICAL/parts.json', 'MECHANICAL/README.md', 'README.md']

def main():
    ap = argparse.ArgumentParser(description='Metal Shop parts -> each repo\'s MECHANICAL/parts.json and README.')
    ap.add_argument('--import', dest='source', metavar='LIST', help='a Metal Shop catalogue list to file first')
    ap.add_argument('--dry-run', action='store_true', help='print what would be filed and synthesized, write nothing')
    a = ap.parse_args()
    repos = wbs_home.repos()
    if a.source:
        filed, lost = {}, []
        for p in parse(a.source):
            repo, prod = owner(p['part'])
            if not repo:
                lost.append(p)
                continue
            filed.setdefault(repo, []).append({**p, 'product': prod})
        for repo, ps in filed.items():
            if repo not in repos:
                print(f'NO CLONE {repo}: {len(ps)} parts not filed (clone it under Github.WardBeckSystems first)')
                continue
            if a.dry_run:
                print(f'would file {len(ps):4} parts in {repo}')
                continue
            d = os.path.join(repos[repo], 'MECHANICAL')
            os.makedirs(d, exist_ok=True)
            f = os.path.join(d, 'parts.json')
            old = []
            if os.path.exists(f):
                with open(f, encoding='utf-8') as fh:
                    old = json.load(fh)['parts']
            byp = {p['part']: p for p in old}
            byp.update({p['part']: p for p in ps})
            with open(f, 'w', encoding='utf-8') as fh:
                json.dump({'source': SOURCE, 'parts': sorted(byp.values(), key=lambda p: p['part'])},
                          fh, indent=1, ensure_ascii=False)
        print('filed' if not a.dry_run else 'would file', sum(map(len, filed.values())), 'parts in', len(filed), 'repos')
        for p in lost:
            print('NO OWNER', p['part'], '—', p['name'])
    for name, d in sorted(repos.items()):
        if os.path.exists(os.path.join(d, 'MECHANICAL', 'parts.json')):
            if a.dry_run:
                print('would synth', name)
            else:
                synth(d, name)
                print('synth', name)


if __name__ == '__main__':
    main()
