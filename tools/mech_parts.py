#!/usr/bin/env python3
"""Mechanical (Metal Shop) parts → each product's repo.

Data:   <repo>/MECHANICAL/parts.json  — one entry per WBS-CUSTOM / Metal Shop part the product uses
Output: <repo>/MECHANICAL/README.md   — the parts table, by product, synthesized from parts.json
        and a <!-- mechanical --> block in the repo README pointing at it.

  python3 tools/mech_parts.py --import LIST   file a Metal Shop catalogue list (path / part / catalogue name / description,
                                             columns 3+ spaces apart) into the owning repos' parts.json, then synthesize
  python3 tools/mech_parts.py                 synthesize every repo that has MECHANICAL/parts.json
Parts whose owner can't be told from the part number are reported, not filed.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home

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
    out = []
    for line in open(path, encoding='utf-8'):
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
    for pat, repo, prod in RULES:
        if re.search(pat, pn):
            return repo, prod or product_of(pn, repo)
    return None, None

def kind(p):
    s = (p['shop'] + ' ' + p['name']).upper()
    if 'FRONT' in s and 'REAR' in s: return 'Front / rear panels'
    if 'FRONT' in s: return 'Front panels'
    if 'REAR' in s: return 'Rear panels'
    return 'Parts'

def synth(repo_dir, name):
    d = os.path.join(repo_dir, 'MECHANICAL')
    data = json.load(open(os.path.join(d, 'parts.json'), encoding='utf-8'))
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
    open(os.path.join(d, 'README.md'), 'w', encoding='utf-8').write('\n'.join(L))
    rd = os.path.join(repo_dir, 'README.md')
    blk = (f'<!-- mechanical: tools/mech_parts.py -->\n## Mechanical parts\n\n'
           f'{len(parts)} custom Metal Shop parts (panels, covers, brackets, lenses, standoffs): '
           f'[MECHANICAL/README.md](MECHANICAL/README.md).\n<!-- /mechanical -->')
    t = open(rd, encoding='utf-8').read() if os.path.exists(rd) else f'# {name}\n'
    if '<!-- mechanical' in t:
        t = re.sub(r'<!-- mechanical.*?<!-- /mechanical -->', blk, t, flags=re.S)
    else:
        m = re.search(r'\n(Part of the Ward-Beck|---\n)', t)
        t = t[:m.start()] + '\n' + blk + '\n' + t[m.start():] if m else t.rstrip() + '\n\n' + blk + '\n'
    open(rd, 'w', encoding='utf-8').write(t)
    return ['MECHANICAL/parts.json', 'MECHANICAL/README.md', 'README.md']

def main():
    repos = wbs_home.repos()
    if '--import' in sys.argv:
        src = sys.argv[sys.argv.index('--import') + 1]
        filed, lost = {}, []
        for p in parse(src):
            repo, prod = owner(p['part'])
            if not repo:
                lost.append(p); continue
            filed.setdefault(repo, []).append({**p, 'product': prod})
        for repo, ps in filed.items():
            d = os.path.join(repos[repo], 'MECHANICAL'); os.makedirs(d, exist_ok=True)
            f = os.path.join(d, 'parts.json')
            old = json.load(open(f, encoding='utf-8'))['parts'] if os.path.exists(f) else []
            byp = {p['part']: p for p in old}; byp.update({p['part']: p for p in ps})
            json.dump({'source': SOURCE, 'parts': sorted(byp.values(), key=lambda p: p['part'])},
                      open(f, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
        print('filed', sum(map(len, filed.values())), 'parts in', len(filed), 'repos')
        for p in lost: print('NO OWNER', p['part'], '—', p['name'])
    for name, d in sorted(repos.items()):
        if os.path.exists(os.path.join(d, 'MECHANICAL', 'parts.json')):
            synth(d, name); print('synth', name)

if __name__ == '__main__':
    main()
