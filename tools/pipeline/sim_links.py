#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Connect the device simulations with the wiki's device pages, both ways, so each can link to the other.

A simulation plugin (siumulation-plugins/_manifest.json) matches a device page (PAGES/<code>.md) by its product
name, its id, or any model code in either (AMS82 also tries AMS8-2, DEMUX1 also tries DEMUX-1); ALIASES adds the
ones the names do not give. Variants with no simulation of their own open their base product's (AMS8-1AAEM ->
ams81, by base_codes()), and whole families (FAMILIES: R2xx consoles, the serial box line) open their line's.

Reads:   ROOT/siumulation-plugins/_manifest.json; the names of ROOT/PAGES/*.md
Writes:  tools/pipeline/data/sim_links.json ({"plugins": {id: [page]}, "pages": {page: [id]}}; data/ is 2026/timelines/data),
         read by make_wiki.py, make_sim.py and sim_pages.py; ROOT/siumulation-plugins/wiki_links.js
         (window.SIM_WIKI = {id: [page]}), read by the simulator and its index
Status:  active (run_all.sh, after sim_pages.py)
Rerun:   safe and idempotent: both files are rewritten whole from the manifest and the pages.
Needs:   standard library only

Usage:
    python3 tools/pipeline/sim_links.py --help
    python3 tools/pipeline/sim_links.py 2026 --dry-run    # what it would link, nothing written
    python3 tools/pipeline/sim_links.py 2026              # write data/sim_links.json and 2026/siumulation-plugins/wiki_links.js

Tutorial:
    1. Run after simulations were added or renamed, and after sim_pages.py (run_all.sh keeps that order).
    2. Pick ROOT: run_all.sh passes 2026/. The published simulator and pages now live at the WBSps.ca root
       (siumulation-plugins/, PAGES/), and those copies are newer than 2026/'s: to link the live site, pass the
       repo root (`.`), and check git diff on siumulation-plugins/wiki_links.js afterwards.
    3. Read the "not matched" list it prints: a plugin there has no device page; add an ALIASES entry if it should.
    4. make_wiki.py and make_sim.py read data/sim_links.json on their next run.

Related: tools/pipeline/sim_pages.py, tools/pipeline/make_wiki.py, tools/pipeline/make_sim.py, tools/pipeline/run_all.sh
"""
import argparse
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '2026'))   # the default archive tree; main() sets the one given
ALIASES = {'demux4': ['DEMUX-4'], 'avm': ['AVM4', 'AVM4E'], 'avb-vid-buddy': ['AVB1'], 'dms': ['DMS-1', 'DMS1'],
           'opengear': ['D6203A'], 'qsp': ['QSP2', 'QSP6'], 'rlm': ['RLM2', 'RLM12', 'RLM16', 'RLM24', 'RLM216'],
           'sms': ['SMS4', 'SMS4A'], 'vms': ['VMS44', 'VMS33'], 'ama': ['AMA4'], 'serialbox': ['MF100'],
           'premo': ['PREmo', 'RD88'], 'bigvu': ['Big-VU', 'BigVU', 'RD87'], 'ppm-driver': ['PPM', '14-060'],
           'mp8100': ['MP1', 'MP2', 'MP3', 'MP4'], 'qubeamp': ['QubeAmp'], 'ams8e': ['AMS8E', 'AMS8E-1'],
           'm6205-3g': ['M6205A-3G'], 'pod3a': ['POD3'], 'd8210-d8212': ['MF8210']}
# whole families: a device page whose code fits the pattern opens that product line's simulation
FAMILIES = [(r'R2\d\d[A-Z]?', 'consoles-r2k'), (r'(SD40\d|DA30\d|AV20\d|AA10\d|MF100)[A-Z]?', 'serialbox')]


def base_codes(code):
    """A variant's base models, nearest first: AMS8-1AAEM -> AMS8-1, AMS8; M6205A-3G -> M6205A, M6205; POD6B -> POD6.
    Trailing letters and "-…" suffixes come off one at a time; digits inside the model number never do."""
    out, c = [], code
    while True:
        m = re.match(r'^(.*\d)[A-Za-z]+$', c) or re.match(r'^(.+)[ _-][A-Za-z0-9]+$', c)   # letters after the number, else the last "-…"
        if not m:
            return out
        c = m.group(1)
        out.append(c)


def norm(s):
    return re.sub(r'[^A-Z0-9]', '', s.upper())


def main():
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root', nargs='?', default=ROOT, help='the tree with PAGES/ and siumulation-plugins/ (default 2026)')
    ap.add_argument('--dry-run', action='store_true', help='print what it would link; write nothing')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    pages = sorted(f[:-3] for f in os.listdir(os.path.join(ROOT, 'PAGES')) if f.endswith('.md'))
    by_norm = {}
    for p in pages:
        by_norm.setdefault(norm(p), []).append(p)
    with open(os.path.join(ROOT, 'siumulation-plugins', '_manifest.json'), encoding='utf-8') as f:
        man = json.load(f)
    out = {}
    for e in man:
        prod = re.sub(r'#.*', '', e.get('product', '') or '')
        tries = [prod, e['id']] + re.findall(r'[A-Za-z]+-?\d[\w-]*', prod + ' ' + e['id'].replace('-', ' ')) + ALIASES.get(e['id'], [])
        hit = []
        for t in tries:
            for p in by_norm.get(norm(t), []):
                if p not in hit:
                    hit.append(p)
        if hit:
            out[e['id']] = hit
    rev = {}
    for k, v in out.items():
        for p in v:
            rev.setdefault(p, []).append(k)
    # variants and family members with no simulation of their own open their base product's (AMS8-1AAEM -> ams81)
    idx = {}
    for k, v in out.items():
        for p in v:
            idx.setdefault(norm(p), []).append(k)
    for e in man:   # ids and model codes in the product names, even when the base model has no page of its own
        for t in [re.sub(r'#.*', '', e.get('product', '') or ''), e['id']] + ALIASES.get(e['id'], []):
            if e['id'] not in idx.setdefault(norm(t), []):
                idx[norm(t)].append(e['id'])
    for p in pages:
        if p in rev:
            continue
        for b in base_codes(p):
            if idx.get(norm(b)):
                rev[p] = list(idx[norm(b)])
                break
        else:
            for pat, sid in FAMILIES:
                if re.fullmatch(pat, p, re.I) and any(e['id'] == sid for e in man):
                    rev[p] = [sid]
    out = {}
    for p, ks in rev.items():
        for k in ks:
            out.setdefault(k, []).append(p)
    if not a.dry_run:
        os.makedirs(os.path.join(HERE, 'data'), exist_ok=True)
        with open(os.path.join(HERE, 'data', 'sim_links.json'), 'w', encoding='utf-8') as f:
            json.dump({'plugins': out, 'pages': rev}, f, ensure_ascii=False, indent=0)
    else:
        print('dry run: nothing written')
    with open(os.devnull if a.dry_run else os.path.join(ROOT, 'siumulation-plugins', 'wiki_links.js'), 'w',
              encoding='utf-8') as f:
        f.write('/* GENERATED by tools/pipeline/sim_links.py: each simulated product\'s wiki device page(s) in PAGES/. */\n'
                'window.SIM_WIKI = ' + json.dumps(out, ensure_ascii=False, separators=(',', ':')) + ';\n')
    print(f'sim_links: {len(out)} of {len(man)} simulations linked to {len(rev)} device pages;',
          'not matched:', ', '.join(e['id'] for e in man if e['id'] not in out))


if __name__ == '__main__':
    main()
