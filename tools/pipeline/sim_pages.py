"""A wiki device page for every device simulation that has no device page of its own.

In:  siumulation-plugins/plugins.js (window.SIM_CATALOG: id, product, name, year, family, folder, summary, highlights, tabs)
     and timelines/data/sim_links.json (sim_links.py: which plugins already have a wiki page).
Out: PAGES/<product>.md for each unmatched plugin (front matter `made_by: "sim_pages"`). Only pages carrying that marker
     are ever rewritten or removed, so a page make_wiki.py writes for the same code always wins.
Run before sim_links.py (run_all.sh), so the next sim_links pass links these pages both ways.

usage: python3 -I sim_pages.py ROOT_2026
"""
import json, os, re, sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '2026'))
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
    try:
        linked = set(json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'sim_links.json'),
                                    encoding='utf-8'))['plugins'])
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
            open(path, 'w', encoding='utf-8').write(text)
            made += 1
        keep.add(name)
    for old in mine - keep:   # a plugin that now has a real page, or was removed
        os.remove(os.path.join(PAGES, old + '.md'))
        if os.path.exists(os.path.join(PAGES, old + '.html')):
            os.remove(os.path.join(PAGES, old + '.html'))
    print(f'sim_pages: {len(keep)} simulation-only device pages ({made} written, {len(mine - keep)} removed)')


if __name__ == '__main__':
    main()
