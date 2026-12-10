#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Build Ward-Beck's part-number registers and where each item is used, so the wiki can list a module's sub-items.

Finds part numbers of six families in file names and drawing title blocks: 60-n input, 70-n output and 80-n power
transformers, A 9xxx mechanical parts, SA14-nnn / 14-nnn circuit boards and n-nnn sub-assemblies (4-126, 8-109 …).
Each item gets a title (the most common clean title-block or file-name title), its earliest year, who drew it and
its files. Where it is used (module <- item), strongest first: board (the item is a board in the module's parts
list, bom table, weight 3), folder (its drawing is filed in the module's folder, 2), manual (the module's own
documents name it; transformers only next to TRANS / XFMR / T<n> / TYPE, 1).

Reads:   DB tables files, title_blocks, bom, pages, documents
Writes:  DB tables reg_items(item, family, title, year, drawn, files) and reg_used(item, code, evidence, weight),
         both dropped and rebuilt
Status:  active (run_all.sh, after make_bom.py)
Rerun:   safe; both tables are rebuilt from scratch
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_registers.py --help
    python3 tools/pipeline/make_registers.py --dry-run     # count items per family, nothing written
    python3 tools/pipeline/make_registers.py [DB_PATH]     # rebuild the registers

Tutorial:
    1. Run after make_bom.py (the board evidence comes from the bom table) and title_blocks.py parse.
    2. Read the per-family lines: items found, and how many have a known parent module.
    3. Then make_wiki.py writes the Register-* pages and each module's sub-items.

Related: tools/pipeline/make_bom.py, tools/pipeline/title_blocks.py, tools/pipeline/make_wiki.py
"""
import argparse, json, os, re, sqlite3
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
FAMILY = {'60': 'Input transformers (60-n)', '70': 'Output transformers (70-n)', '80': 'Power transformers (80-n)',
          'A': 'Mechanical parts (A 9xxx)', 'SA14': 'Circuit boards (SA14-nnn)', 'SUB': 'Sub-assemblies (n-nnn)'}
XF = re.compile(r'(?<![\d-])(60|70|80)-(\d{1,2})(?![\d-])')
MECH = re.compile(r'\bA\s?(9\d{3})(?:-\d{3})?\b')
BOARD = re.compile(r'(?<![\d-])(?:SA\s?)?14-(\d{3})[A-Z]?(?![\d])')
SUB = re.compile(r'(?<![\d-])B?\s?([2-9]|1[0-3])-(\d{3})(?:[-_ ]0\d[-_ ]\d{3})?(?!\d)')


def items_in(text, transformer_context=False):
    out = set()
    T = text.upper()
    for m in XF.finditer(T):
        ctx = T[max(0, m.start() - 40): m.end() + 40]
        if not transformer_context or re.search(r'TRANS|XFMR|\bT\d{1,2}\b|TYPE', ctx):
            out.add((m.group(1), f'{m.group(1)}-{int(m.group(2))}'))
    out |= {('A', f'A {m.group(1)}') for m in MECH.finditer(T)}
    out |= {('SA14', f'SA14-{m.group(1)}') for m in BOARD.finditer(T)}
    out |= {('SUB', f'{m.group(1)}-{m.group(2)}') for m in SUB.finditer(T)}
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--dry-run', action='store_true', help='count the items per family, write nothing')
    args = ap.parse_args()
    con = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True) if args.dry_run else sqlite3.connect(args.db, timeout=60)
    files = con.execute('SELECT dest, sha256 FROM files').fetchall()
    tb = defaultdict(list)
    for src, number, title, year, drawn in con.execute('SELECT source, number, title, year, drawn FROM title_blocks'):
        tb[src].append((number, title, year, drawn))
    reg = defaultdict(lambda: {'family': '', 'titles': Counter(), 'years': [], 'drawn': Counter(), 'files': []})
    used = defaultdict(lambda: defaultdict(set))   # item -> code -> evidence set
    for dest, h in files:
        name = dest.split('/')[-1]
        heads = [name] + [n or '' for n, *_ in tb.get(dest, [])]
        found = set()
        for txt in heads:
            found |= items_in(txt, transformer_context='TRANS' in txt.upper() or 'XFMR' in txt.upper() or 'TYPE' in txt.upper())
        parts = dest.split('/')
        owner = parts[2] if len(parts) > 3 and (parts[0] in ('Modules', 'Products') or parts[:2] == ['Consoles', 'Models']) else ''
        for fam, item in found:
            r = reg[item]
            r['family'] = fam
            r['files'].append(dest)
            for number, title, year, drawn in tb.get(dest, []):
                if title:
                    r['titles'][re.sub(r'\s+', ' ', title).strip()] += 1
                if year:
                    r['years'].append(year)
                if drawn:
                    r['drawn'][drawn] += 1
            m = re.search(r'-\s+(?:[A-Z]?\s?)?[\d-]+\s+-\s+(.+?)(?:\s+-\s+(?:DRN|CKD|ENG|ISS)\b.*)?$', re.sub(r'\.\w+$', '', name))
            if m and not r['titles']:
                r['titles'][m.group(1).strip()] += 1
            if owner:
                used[item][owner].add('folder')
    # boards in parts lists
    for board, device in con.execute("SELECT DISTINCT board, device FROM bom WHERE device != ''"):
        m = re.search(r'14-?(\d{3})', board)
        if m:
            item = f'SA14-{m.group(1)}'
            reg[item]['family'] = reg[item]['family'] or 'SA14'
            used[item][device].add('board')
    # mentions inside each module's own documents
    known = set(reg)
    owner_of = defaultdict(set)
    for dest, h in files:
        parts = dest.split('/')
        if len(parts) > 3 and (parts[0] in ('Modules', 'Products') or parts[:2] == ['Consoles', 'Models']):
            owner_of[h].add(parts[2])
    for h, text in con.execute('SELECT d.sha256, group_concat(p.text, " ") FROM pages p JOIN documents d ON d.id = p.doc_id GROUP BY d.sha256'):
        owners = owner_of.get(h)
        if not owners or not text:
            continue
        for fam, item in items_in(text, transformer_context=True):
            if item in known:
                for o in owners:
                    used[item][o].add('manual')
    if args.dry_run:
        fams = Counter(r['family'] for r in reg.values() if r['family'])
        print('dry run: ' + ', '.join(f'{FAMILY[f]} {n}' for f, n in sorted(fams.items())) +
              f'; {len({c for u in used.values() for c in u})} modules with sub-items; nothing written')
        return
    con.executescript('''DROP TABLE IF EXISTS reg_items; DROP TABLE IF EXISTS reg_used;
        CREATE TABLE reg_items (item TEXT PRIMARY KEY, family TEXT, title TEXT, year INTEGER, drawn TEXT, files TEXT);
        CREATE TABLE reg_used (item TEXT, code TEXT, evidence TEXT, weight INTEGER, PRIMARY KEY (item, code, evidence));''')
    W = {'board': 3, 'folder': 2, 'manual': 1}
    for item, r in reg.items():
        if not r['family']:
            continue
        def good(t):   # real words, not OCR debris or a bare drawing number
            words = re.findall(r'[A-Za-z]{3,}', t)
            return len(words) >= 2 and sum(bool(re.search(r'[AEIOUY]', w, re.I)) for w in words) == len(words) \
                and not re.match(r'^[\d\s/-]+$', t)
        cands = [t for t, _ in r['titles'].most_common() if good(t)]
        title = cands[0] if cands else ''
        con.execute('INSERT OR REPLACE INTO reg_items VALUES (?,?,?,?,?,?)',
                    (item, FAMILY[r['family']], title, min(r['years']) if r['years'] else None,
                     r['drawn'].most_common(1)[0][0] if r['drawn'] else '', json.dumps(sorted(set(r['files']))[:60])))
        for code, ev in used[item].items():
            for e in ev:
                con.execute('INSERT OR IGNORE INTO reg_used VALUES (?,?,?,?)', (item, code, e, W[e]))
    con.commit()
    for fam, n, u in con.execute('''SELECT i.family, COUNT(DISTINCT i.item), COUNT(DISTINCT u.item) FROM reg_items i
                                    LEFT JOIN reg_used u ON u.item = i.item GROUP BY i.family'''):
        print(f'  {fam:30} {n:4} items, {u} with a known parent module')
    print(con.execute('SELECT COUNT(DISTINCT code) FROM reg_used').fetchone()[0], 'modules have sub-items')


if __name__ == '__main__':
    main()
