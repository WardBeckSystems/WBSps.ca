#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Split every device manual into sections and store the boilerplate repeated across manuals once.

Sections are found by their headings in capitals (CIRCUIT DESCRIPTION, SPECIFICATIONS, INSTALLATION, OPERATION,
MAINTENANCE / ALIGNMENT, PARTS LIST, WARRANTY, GENERAL DESCRIPTION …) in the text layer, OCR or Word text of each
device's documents; a heading in a table of contents, a parts-table column or OCR debris is not taken. Each section's
paragraphs are fingerprinted (the first 40 normalised words); a paragraph found in the manuals of SHARED_MIN (5) or
more devices is boilerplate: it is stored once in shared_text, and the section keeps only what is its own.

Reads:   DB tables files (which device folder a file is filed in), pages, documents
Writes:  DB tables sections(sha256, device, kind, heading, page, text, own_text, shared_ids) and
         shared_text(id, kind, text, devices, docs), both dropped and rebuilt
Status:  active (run_all.sh, after make_viewer.py and bom_ocr.py)
Rerun:   safe; both tables are rebuilt from scratch
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_sections.py --help
    python3 tools/pipeline/make_sections.py --dry-run     # count sections and boilerplate, nothing written
    python3 tools/pipeline/make_sections.py [DB_PATH]     # rebuild the tables

Tutorial:
    1. Run after OCR and filing (run_all.sh does). It reads every page of every filed document: a few minutes.
    2. Read the summary: sections per kind, devices, and the share of device-specific text.
    3. make_wiki.py shows the sections on each device page with the boilerplate folded away.

Related: tools/pipeline/make_wiki.py, tools/module_specs.py
"""
import argparse, hashlib, os, re, sqlite3
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED_MIN = 5
KINDS = [
    ('circuit', 'Circuit description', r'CIRCUIT\s+DESCRIPTION|THEORY\s+OF\s+OPERATION|FUNCTIONAL\s+DESCRIPTION|CIRCUIT\s+OPERATION|BLOCK\s+DIAGRAM\s+DESCRIPTION'),
    ('specs', 'Specifications', r'SPECIFICATIONS?|PERFORMANCE\s+DATA|TECHNICAL\s+DATA'),
    ('installation', 'Installation', r'INSTALLATION|MOUNTING|INTERCONNECTION|CONNECTIONS'),
    ('operation', 'Operation', r'OPERATING\s+INSTRUCTIONS|OPERATION|CONTROLS(?:\s+AND\s+INDICATORS)?|FRONT\s+PANEL'),
    ('maintenance', 'Maintenance & alignment', r'MAINTENANCE|ALIGNMENT|CALIBRATION|TEST\s+PROCEDURES?|ADJUSTMENTS?|TROUBLE\s*SHOOTING'),
    ('parts', 'Parts list', r'PARTS?\s+LIST|BILL\s+OF\s+MATERIALS|REFERENCE\s+DESIGNATOR'),
    ('warranty', 'Warranty', r'WARRANTY|GUARANTEE'),
    ('general', 'General description', r'GENERAL\s+DESCRIPTION|INTRODUCTION|GENERAL\s+INFORMATION|DESCRIPTION'),
]
# a heading: optional section number, the keyword(s), in capitals, at a line / paragraph start or after a number
HEADING = re.compile(r'(?:(?<=\n)|^|(?<=\s))(?:(?:SECTION\s+)?\d{1,2}(?:\.\d{1,2})*\.?\s+)?(' + '|'.join(f'(?P<{k}>{rx})' for k, _, rx in KINDS) + r')\b(?=[\s:.\-]|$)')


def norm(t):
    return re.sub(r'[^a-z0-9 ]+', ' ', t.lower()).split()


def paragraphs(text):
    """Split into paragraph-sized chunks (OCR text often has no blank lines: fall back to sentences grouped ~60 words)."""
    paras = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
    if len(paras) <= 1:
        sents = re.split(r'(?<=[.!?])\s+', text)
        paras, cur = [], []
        for s in sents:
            cur.append(s)
            if sum(len(x.split()) for x in cur) >= 60:
                paras.append(' '.join(cur))
                cur = []
        if cur:
            paras.append(' '.join(cur))
    return paras


def fingerprint(p):
    w = norm(p)
    if len(w) < 12:
        return None
    return hashlib.sha1(' '.join(w[:40]).encode()).hexdigest()[:16]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('--dry-run', action='store_true', help='count sections and boilerplate, write nothing')
    args = ap.parse_args()
    con = sqlite3.connect(f'file:{args.db}?mode=ro', uri=True) if args.dry_run else sqlite3.connect(args.db, timeout=120)
    owners = defaultdict(set)
    for dest, h in con.execute('SELECT dest, sha256 FROM files'):
        p = dest.split('/')
        if len(p) > 3 and (p[0] in ('Modules', 'Products') or p[:2] == ['Consoles', 'Models']):
            owners[h].add(p[2])
    docs = defaultdict(list)
    for h, page, text in con.execute('SELECT d.sha256, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id ORDER BY d.sha256, p.page'):
        if h in owners and text and len(text) > 80:
            docs[h].append((page, text))
    found = []   # (sha, device, kind, heading, page, text)
    for h, pages in docs.items():
        # one stream per document; remember page starts so each section knows its page
        stream, starts = '', []
        for page, text in pages:
            starts.append((len(stream), page))
            stream += '\n' + text + '\n'
        page_at = lambda pos: max((pg for s, pg in starts if s <= pos), default=1)
        hits = []
        for m in HEADING.finditer(stream):
            kind = next(k for k, _, _ in KINDS if m.group(k))
            if m.group(1).isupper():   # headings are written in capitals; "operation" in a sentence is not one
                hits.append((m.start(), m.end(), kind, m.group(1)))
        merged = []
        for i, (s, e, kind, head) in enumerate(hits):
            end = hits[i + 1][0] if i + 1 < len(hits) else min(len(stream), e + 6000)
            body = stream[e:end].strip(' :.-\n')
            words = body.split()
            if len(words) < 15:
                continue   # a heading in a table of contents, not a section
            head = ' '.join(head.split())
            if kind not in ('parts', 'specs'):
                if len(re.findall(r'\b(?:C|R|Q|IC|CR)\d{1,3}\b', body[:400])) >= 3:
                    continue   # the DESCRIPTION column of a parts table
                if sum(bool(re.fullmatch(r'[a-z]{3,}[.,;:]?', w)) for w in words[:120]) < 0.25 * min(120, len(words)):
                    continue   # not prose: a drawing, a table, OCR debris
            if merged and merged[-1][0] == kind and merged[-1][2] == head:
                merged[-1][3] += '\n\n' + body   # the same heading again on the next page: one section
                continue
            merged.append([kind, s, head, body])
        for kind, s, head, body in merged:
            for dev in owners[h]:
                found.append((h, dev, kind, head, page_at(s), body[:12000]))
    # boilerplate: paragraphs repeated across the manuals of many devices
    seen_dev, seen_doc, sample, fkind = defaultdict(set), defaultdict(set), {}, {}
    for h, dev, kind, head, page, body in found:
        for p in paragraphs(body):
            f = fingerprint(p)
            if f:
                seen_dev[f].add(dev)
                seen_doc[f].add(h)
                sample.setdefault(f, p)
                fkind.setdefault(f, kind)
    shared = {f for f, d in seen_dev.items() if len(d) >= SHARED_MIN}
    if args.dry_run:
        print(f'dry run: {len(found)} sections in {len(docs)} documents, {len({r[1] for r in found})} devices; '
              f'{len(shared)} shared boilerplate paragraphs; nothing written')
        return
    con.executescript('''DROP TABLE IF EXISTS sections; DROP TABLE IF EXISTS shared_text;
        CREATE TABLE sections (sha256 TEXT, device TEXT, kind TEXT, heading TEXT, page INTEGER, text TEXT, own_text TEXT, shared_ids TEXT);
        CREATE TABLE shared_text (id TEXT PRIMARY KEY, kind TEXT, text TEXT, devices INTEGER, docs INTEGER);''')
    con.executemany('INSERT INTO shared_text VALUES (?,?,?,?,?)',
                    [(f, fkind[f], sample[f][:3000], len(seen_dev[f]), len(seen_doc[f])) for f in shared])
    rows = []
    for h, dev, kind, head, page, body in found:
        own, refs = [], []
        for p in paragraphs(body):
            f = fingerprint(p)
            (refs if f in shared else own).append(f if f in shared else p)
        rows.append((h, dev, kind, head, page, body, '\n\n'.join(own), ','.join(dict.fromkeys(refs))))
    con.executemany('INSERT INTO sections VALUES (?,?,?,?,?,?,?,?)', rows)
    con.commit()
    print(f'{len(rows)} sections in {len(docs)} documents, {len({r[1] for r in rows})} devices; '
          f'{len(shared)} shared boilerplate paragraphs')
    for kind, n, d, own in con.execute('''SELECT kind, COUNT(*), COUNT(DISTINCT device), SUM(LENGTH(own_text)) * 100 / MAX(1, SUM(LENGTH(text)))
                                          FROM sections GROUP BY kind ORDER BY 2 DESC'''):
        print(f'  {kind:12} {n:5} sections, {d:4} devices, {own:3}% device-specific text')


if __name__ == '__main__':
    main()
