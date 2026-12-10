#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Give every device simulation a wiki device page when the archive has none, so no simulated product is orphaned.

For each ready plugin in the simulator catalogue (window.SIM_CATALOG in siumulation-plugins/plugins.js) that has no
device page (data/sim_links.json, made by sim_links.py), writes PAGES/<product>.md: front matter marked
`made_by: "sim_pages"`, a link to open the simulation, family, year (YYYY|n), depth, its tabs, archive folder,
summary, highlights and footnotes. Only pages carrying that marker are ever rewritten or removed, so a page
make_wiki.py writes for the same code always wins; a marked page whose plugin now has a real page is removed.

Reads:   ROOT/siumulation-plugins/plugins.js and _manifest.json; tools/pipeline/data/sim_links.json; ROOT/PAGES/*.md
Writes:  ROOT/PAGES/<product>.md (only its own marked pages; removes its own stale ones and their .html)
Status:  active (run_all.sh, before sim_links.py)
Rerun:   safe and idempotent: a page is rewritten only when its text changed; other pages are never touched.
Needs:   standard library only

Usage:
    python3 tools/pipeline/sim_pages.py --help
    python3 tools/pipeline/sim_pages.py 2026 --dry-run    # count pages it would write / remove, nothing written
    python3 tools/pipeline/sim_pages.py 2026              # write 2026/PAGES/<product>.md for unmatched simulations

Tutorial:
    1. Run before sim_links.py (run_all.sh does), so the next sim_links pass links these pages both ways.
    2. ROOT: run_all.sh passes 2026/; the live site's PAGES/ and siumulation-plugins/ are at the WBSps.ca root and
       newer, so pass `.` to work on the site itself. --dry-run first.
    3. Read the counts it prints (written, removed); open one written page to check it reads well.
    4. make_html.py turns the .md pages into HTML on its next run.

Related: tools/pipeline/sim_links.py, tools/pipeline/make_wiki.py, tools/pipeline/make_html.py
"""
import argparse
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '2026'))   # the default archive tree; main() sets the one given
PAGES = os.path.join(ROOT, 'PAGES')
MARK = 'made_by: "sim_pages"'


def catalog():
    s = open(os.path.join(ROOT, 'siumulation-plugins', 'plugins.js'), encoding='utf-8').read()
    s = s[s.index('window.SIM_CATALOG') :]
    s = s[s.index('[') :]
    depth, i = 0, 0
    for i, ch in enumerate(s):   # the array ends where its brackets balance (strings hold no brackets that matter here)
        depth += ch == '['
        depth -= ch == ']'
        if depth == 0:
            break
    return json.loads(s[: i + 1])


def page_name(product, pid):
    p = re.sub(r'\s*#.*', '', product or '').strip() or pid.upper()
    return re.sub(r'[^A-Za-z0-9]+', '-', p).strip('-')


wy = lambda y: f'[{y}\\|{y - 1967}](Year-{y}.md)' if isinstance(y, int) and 1900 < y < 2100 else '—'
md = lambda h: re.sub(r'\s+', ' ', re.sub(r'<(b|strong)>(.*?)</\1>', r'**\2**', re.sub(r'<(i|em)>(.*?)</\1>', r'*\2*',
                re.sub(r'<span class="mono">(.*?)</span>', r'`\1`', str(h)))).replace('<br>', ' ')).strip()   # light HTML -> Markdown
md_strip = lambda h: re.sub(r'<[^>]+>', '', md(h))
esc = lambda s: str(s).replace('|', '\\|')


def main():
    global ROOT, PAGES
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root', nargs='?', default=ROOT, help='the tree with PAGES/ and siumulation-plugins/ (default 2026)')
    ap.add_argument('--dry-run', action='store_true', help='count the pages it would write and remove; write nothing')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    PAGES = os.path.join(ROOT, 'PAGES')
    try:
        with open(os.path.join(HERE, 'data', 'sim_links.json'), encoding='utf-8') as f:
            linked = set(json.load(f)['plugins'])
    except (OSError, ValueError, KeyError):
        linked = set()
    mine = {f[:-3] for f in os.listdir(PAGES) if f.endswith('.md') and MARK in open(os.path.join(PAGES, f), encoding='utf-8').read(400)}
    keep, made = set(), 0
    mprod = {m['id']: m.get('product') for m in json.load(open(os.path.join(ROOT, 'siumulation-plugins', '_manifest.json'), encoding='utf-8'))}
    for e in catalog():
        if e.get('status') != 'ready':
            continue
        name = page_name(mprod.get(e['id']) or e.get('product'), e['id'])   # the manifest's name, as sim_links.py matches it
        if name in keep:   # two plugins with one product name (M6204 / M6204A): the second goes under its id
            name = page_name(e['id'], e['id']).upper()
        path = os.path.join(PAGES, name + '.md')
        if e['id'] in linked and name not in mine:
            continue   # it has a real device page
        if os.path.exists(path) and name not in mine:
            continue   # make_wiki's page under this name: never overwrite it
        prod = re.sub(r'\s*#.*', '', e.get('product') or e['id']).strip()
        what = re.sub(r'\s*\(\d{4}\|\d+\)\s*$', '', (e.get('name') or '').split('·', 1)[-1]).strip() or e.get('family', '')
        sim = f"../siumulation.html?plugin={e['id']}"
        tabs = ' · '.join(f"[{esc(t['label'])}]({sim}#{t['id']})" for t in e.get('tabs', []))
        y = e.get('year')
        lines = ['---', 'type: "product"', f'code: {json.dumps(name)}', f'title: {json.dumps(what)}',
                 f'category: {json.dumps(e.get("family", ""))}'] + ([f'year: {y}'] if isinstance(y, int) else []) + [
                 f'tags: {json.dumps(["product", "simulation", re.sub(r"[^a-z0-9]+", "-", e.get("family", "").lower()).strip("-")])}',
                 MARK, '---', '', f'# {prod} — {what}', '',
                 f'**▶ [Open the {prod} simulation]({sim})** — front panel, operator tutorial, one second in slow motion, '
                 'block diagram, schematics and how each control drives the firmware', '',
                 '|  |  |', '|---|---|', '| Type | product (simulated) |',
                 f'| Family | {esc(e.get("family", ""))} |', f'| Year | {wy(y)} |',
                 f'| Depth | {esc(e.get("depth", ""))} |', f'| Simulation tabs | {tabs} |',
                 f'| Archive folder | `{esc(e.get("folder", ""))}` |', '']
        if e.get('summary'):
            lines += ['## What it is', '', e['summary'], '']
        if e.get('highlights'):
            lines += ['## In the simulation', ''] + [f'- {h}' for h in e['highlights']] + ['']
        if e.get('footnotes'):   # the small details the artwork and files reveal (plugin `footnotes`)
            lines += ['## Footnotes', ''] + [f'{i}. {md_strip(n["text"])}' + (f' — `{n["src"]}`' if n.get('src') else '')
                                            for i, n in enumerate(e['footnotes'], 1)] + ['']
        lines += ['This page was made from the device simulation because the archive database has no device page for '
                  f'{prod}. See the [simulation index](../siumulation-index.html) for every simulated product.', '']
        text = '\n'.join(lines)
        if not os.path.exists(path) or open(path, encoding='utf-8').read() != text:
            if not a.dry_run:
                with open(path, 'w', encoding='utf-8') as f:
                    f.write(text)
            made += 1
        keep.add(name)
    for old in mine - keep:   # a plugin that now has a real page, or was removed
        if a.dry_run:
            print('would remove', old + '.md')
            continue
        os.remove(os.path.join(PAGES, old + '.md'))
        if os.path.exists(os.path.join(PAGES, old + '.html')):
            os.remove(os.path.join(PAGES, old + '.html'))
    print(f'sim_pages: {len(keep)} simulation-only device pages ({made} {"to write" if a.dry_run else "written"}, '
          f'{len(mine - keep)} {"to remove" if a.dry_run else "removed"})')


if __name__ == '__main__':
    main()
