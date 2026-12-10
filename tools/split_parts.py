#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Split the long lists of PARTS onto their own wiki sheets, so PARTS.html stays a small page (user, 2026-12-06).

From PARTS.md (made by the inventory pipeline, tools/pipeline/make_parts.py, and tools/internal_parts.py) it takes two
sections: "Parts by device" becomes PAGES/Parts-by-device.md (.html), a section per device linked to the device's wiki
page; "Full parts list" becomes PAGES/Parts-<category>.md (.html), one sheet per top category (WBS-CUSTOM, Passive,
Electromechanical, Semiconductor, Hardware; the small ones together as Other). In PARTS.md and PARTS.html each section
becomes a short list of its sheets, with an id so #parts-by-device and #full-parts-list still land there, and a marker
comment so a section already split is left as it is. The sheets are rendered like every wiki sheet
(tools/internal_parts.render_wiki).

Reads:   PARTS.md, PARTS.html (site root); PAGES/<device>.md (to link a device's page when it has one)
Writes:  PAGES/Parts-by-device.md/.html, PAGES/Parts-<category>.md/.html; PARTS.md and PARTS.html rewritten in place
Status:  active (first run 2026-12-06: PARTS.html 485 KB -> 49 KB)
Rerun:   safe; a split section carries the marker and is skipped. Run it after anything rebuilds PARTS.md / PARTS.html
Needs:   standard library only; tools/internal_parts.py and tools/pipeline/make_html.py (the wiki renderer)

Usage:
    python3 tools/split_parts.py --help
    python3 tools/split_parts.py --dry-run          # which sections are still whole, nothing written
    python3 tools/split_parts.py                    # split them, write the sheets, rewrite PARTS.md/.html

Tutorial:
    1. Run it right after the parts pipeline (tools/pipeline/make_parts.py) or tools/internal_parts.py rebuilds PARTS.
    2. Read the last line: which sections it split and how big PARTS.html is now (it should be well under 100 KB).
    3. Open PARTS.html and one of the PAGES/Parts-*.html sheets; check the #parts-by-device and #full-parts-list links.
    4. A KeyError on a section title means PARTS.md renamed its ## heading: update the titles in main().

Related: tools/internal_parts.py, tools/pipeline/make_parts.py, tools/pipeline/make_html.py
"""
import argparse
import html
import os
import re
import sys
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import internal_parts  # noqa: E402  (render_wiki: the site's renderer + chrome)

MARK = '<!-- split: tools/split_parts.py -->'
BIG = ['WBS-CUSTOM', 'Passive', 'Electromechanical', 'Semiconductor', 'Hardware']


def sections(md):
    """{title: (start, end)} of the ## sections."""
    hs = [(m.start(), m.group(1)) for m in re.finditer(r'^## (.+)$', md, re.M)]
    return {t: (a, hs[i + 1][0] if i + 1 < len(hs) else len(md)) for i, (a, t) in enumerate(hs)}


def slug(t):
    return re.sub(r'[^a-z0-9]+', '-', t.lower()).strip('-')


def sheet(name, title, body):
    md = ['---', 'type: "index"', f'title: "{title}"', 'tags: ["parts"]', '---', '', f'# {title}', '',
          '[← Parts](../PARTS.md)', ''] + body + ['', '_Split from PARTS.md by `tools/split_parts.py`._', '']
    rel = os.path.join('PAGES', name + '.md')
    with open(os.path.join(ROOT, rel), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(md))
    internal_parts.render_wiki(rel.replace('.md', '.html'), rel)


def by_device(seg):
    body, n = [], 0
    for m in re.finditer(r'^### (.+?)\n(.*?)(?=^### |\Z)', seg, re.S | re.M):
        dev, table = m.group(1).strip(), m.group(2).strip()
        n += 1
        page = os.path.join(ROOT, 'WBSps.ca', 'PAGES', dev + '.md')
        body += [f'<a id="{dev.lower()}"></a>', '', f'### {dev}' + (f' · [{dev} page]({dev}.md)' if os.path.exists(page) else ''),
                 '', table, '']
    lead = seg.split('\n### ', 1)[0].split('\n', 1)[1].strip()
    devs = re.findall(r'^### (.+)$', seg, re.M)
    sheet('Parts-by-device', 'Parts by device', [lead, '', ' · '.join(f'[{d}](#{d.lower()})' for d in devs), ''] + body)
    return lead, n


def full_list(seg):
    lines = seg.split('\n')
    head_i = next(i for i, l in enumerate(lines) if l.startswith('| Part number'))
    intro = '\n'.join(lines[1:head_i]).strip()
    head, rule = lines[head_i], lines[head_i + 1]
    groups = defaultdict(list)
    for l in lines[head_i + 2:]:
        if l.startswith('| '):
            top = l.split(' | ')[2].split(' / ')[0].strip()
            groups[top if top in BIG else 'Other'].append(l)
    made = []
    for g in BIG + ['Other']:
        if not groups[g]:
            continue
        cats = sorted({l.split(' | ')[2].split(' / ')[0].strip() for l in groups[g]})
        title = f'Parts: {g}' if g != 'Other' else 'Parts: other categories'
        what = f'{len(groups[g])} parts' + (f' ({", ".join(cats)})' if g == 'Other' else '')
        sheet(f'Parts-{slug(g)}', title, [intro, '', f'{what}.', '', head, rule] + groups[g])
        made.append((g, f'Parts-{slug(g)}', what))
    return intro, made


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as fh:
        fh.write(text)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='say which sections are still whole, write nothing')
    args = ap.parse_args()
    p_md, p_ht = os.path.join(ROOT, 'WBSps.ca', 'PARTS.md'), os.path.join(ROOT, 'WBSps.ca', 'PARTS.html')
    md, ht = read(p_md), read(p_ht)
    sec = sections(md)
    if args.dry_run:
        todo = [t for t in ('Parts by device', 'Full parts list') if MARK not in md[sec[t][0]:sec[t][1]]]
        print(f'would split: {", ".join(todo) or "nothing (both sections already split)"}; '
              f'PARTS.html is {len(ht.encode()) // 1024} KB')
        return
    new = {}   # section title -> the markdown that replaces it
    a, b = sec['Parts by device']
    if MARK not in md[a:b]:
        lead, n = by_device(md[a:b])
        line = f'{lead} A section for each of the {n} devices, on its own sheet: [Parts by device](PAGES/Parts-by-device.md).'
        new['Parts by device'] = line
    a, b = sec['Full parts list']
    if MARK not in md[a:b]:
        intro, made = full_list(md[a:b])
        new['Full parts list'] = (intro + ' One sheet per category:\n\n'
                                  + '\n'.join(f'- [{g if g != "Other" else "Other categories"}](PAGES/{f}.md) — {w}' for g, f, w in made))
    for title, text in new.items():
        a, b = sections(md)[title]
        md = md[:a] + f'## {title}\n\n{MARK}\n{text}\n\n' + md[b:]
        h = re.sub(r'\[([^\]]+)\]\(([^)]+)\.md\)', lambda m: f'<a href="{m.group(2)}.html">{html.escape(m.group(1))}</a>', html.escape(text, quote=False))
        h = re.sub(r'^- (.*)$', r'<li>\1</li>', h, flags=re.M)
        h = re.sub(r'`([^`]+)`', r'<code>\1</code>', h)
        h = h.replace('\n\n<li>', '</p>\n<ul><li>', 1) + ('</ul>' if '<li>' in h else '</p>')
        h = f'<h2 id="{slug(title)}">{title}</h2>\n{MARK}\n<p>' + h
        i = ht.index(f'<h2>{title}</h2>') if f'<h2>{title}</h2>' in ht else ht.index(f'<h2 id="{slug(title)}">{title}</h2>')
        j = ht.find('<h2', i + 4)
        if j < 0:
            j = ht.index('<div class="foot">', i)
        ht = ht[:i] + h + '\n' + ht[j:]
    write(p_md, md)
    write(p_ht, ht)
    print(f'PARTS split: {", ".join(new) or "nothing new"}; PARTS.html now {len(ht.encode()) // 1024} KB')


if __name__ == '__main__':
    main()
