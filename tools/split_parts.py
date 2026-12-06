#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""PARTS.html is too big for one page (user, 2026-12-06): its long lists go onto their own wiki sheets.

    python3 tools/split_parts.py

From PARTS.md (made by the inventory pipeline, 2026/timelines/make_parts.py, and tools/internal_parts.py):
  "Parts by device"   -> PAGES/Parts-by-device.md (.html): a section per device, linked to the device's wiki page
  "Full parts list"   -> PAGES/Parts-<category>.md (.html): one sheet per top category (WBS-CUSTOM, Passive,
                         Electromechanical, Semiconductor, Hardware; the small ones together as Other)
In PARTS.md and PARTS.html each section becomes a short list of its sheets (with an id, so #parts-by-device and
#full-parts-list still land there). The sheets are rendered like every wiki sheet (tools/internal_parts.render_wiki).
Run after anything rebuilds PARTS.md / PARTS.html; a section already split is left as it is.
"""
import html, os, re, sys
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
    open(os.path.join(ROOT, rel), 'w', encoding='utf-8').write('\n'.join(md))
    internal_parts.render_wiki(rel.replace('.md', '.html'), rel)


def by_device(seg):
    body, n = [], 0
    for m in re.finditer(r'^### (.+?)\n(.*?)(?=^### |\Z)', seg, re.S | re.M):
        dev, table = m.group(1).strip(), m.group(2).strip()
        n += 1
        page = os.path.join(ROOT, 'PAGES', dev + '.md')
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


def main():
    p_md, p_ht = os.path.join(ROOT, 'PARTS.md'), os.path.join(ROOT, 'PARTS.html')
    md, ht = open(p_md, encoding='utf-8').read(), open(p_ht, encoding='utf-8').read()
    new = {}   # section title -> (markdown, html) that replaces it
    sec = sections(md)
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
        sec = sections(md); a, b = sec[title]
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
    open(p_md, 'w', encoding='utf-8').write(md)
    open(p_ht, 'w', encoding='utf-8').write(ht)
    print(f'PARTS split: {", ".join(new) or "nothing new"}; PARTS.html now {len(ht.encode()) // 1024} KB')


if __name__ == '__main__':
    main()
