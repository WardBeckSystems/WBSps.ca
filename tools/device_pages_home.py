#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Give each product, sub-assembly and Premote repo a site of its own: its devices' wiki pages and simulations inside it.

The user (2026-12-06): "whatever the site has the repo should have its own site as well"; "each repo should have a
stand alone simulation page accordingly". So for each public repo of WBSps.ca with no index.html at its root:

  PRODUCTS.* (a series)  every device of the series whose wiki page is WBSps.ca/PAGES/<DEVICE>.html (a folder of the
                         repo named after it, or a page the series' simulations name in siumulation-plugins/wiki_links.js)
                         moves into the repo: the page to <DEVICE>/index.html, its .md to <DEVICE>/README.md, its
                         simulation links to the repo's own simulator. PAGES/<DEVICE>.html and .md become redirects in
                         the module form (meta refresh + location.replace + canonical + a link), listed in
                         tools/device_pages_home.tsv (make_wiki.py / make_html.py leave those pages alone).
  every repo             a root index.html (typed-paper wiki sheet): its README, and for a series its devices;
                         SIMULATION/index.html when the repo has simulations: the archive's one simulator core
                         (siumulation.html, fetched from the main site, same origin) running only this repo's plugins
                         from this repo's own SIMULATION/ folder; .nojekyll.

The moved page keeps the links it had at PAGES/; --relink then runs tools/move_relink.py with every move (the .html
pages as OLD NEW pairs, so the moved pages are rebased too; the .md pages as a --map, since this tool writes their links
already rebased), and tools/public_links.py --only <repo> makes each repo standalone (links out of the repo absolute,
its own files relative). The main site publishes only SIMULATION/ of the product repos (tools/pages_build.py
SITE_PART); it adds the pages listed in the .tsv and each repo's root index.html, so the redirects land on the main site
too, also for the repos too big for a Pages site of their own.

Reads:   WBSps.ca/.gitmodules, the clones (tools/wbs_home.py), WBSps.ca/PAGES/<DEVICE>.html/.md,
         WBSps.ca/siumulation-plugins/_manifest.json and wiki_links.js, each repo's README.md
Writes:  in each repo: index.html, <DEVICE>/index.html + README.md, SIMULATION/index.html, .nojekyll;
         in WBSps.ca: PAGES/<DEVICE>.html + .md (redirects), tools/device_pages_home.tsv; with --relink the pages
         move_relink.py and public_links.py change
Status:  active (first run 2026-12-06)
Rerun:   safe. A page that is a redirect already is not moved again (the repo's copy is the page now); index.html and
         SIMULATION/index.html are rewritten only when this tool wrote them (generator meta); the .tsv keeps old rows.
Needs:   python markdown package (the user's install); git; node not needed

Usage:
    python3 tools/device_pages_home.py --help
    python3 tools/device_pages_home.py --dry-run            # each repo: devices to move, pages to write; nothing written
    python3 tools/device_pages_home.py [--only REPO ...]    # move the pages, write the indexes, redirects and the .tsv
    python3 tools/device_pages_home.py --relink [--only REPO ...]   # then move_relink.py + public_links.py per repo
    python3 tools/device_pages_home.py --list               # the repos it would serve (public, no root index.html)

Tutorial:
    1. --dry-run: read the device count per repo and the "no page" lines (folders with no wiki page stay as they are).
    2. Run it, then --relink. Look at git -C <clone> status: index.html, <DEVICE>/index.html, README.md, SIMULATION/.
    3. Open a repo's index.html and a device page (tools/screenshot.mjs --serve <clone>); the simulator needs the
       network (its core is on the main site).
    4. Commit in each repo (explicit paths), push, enable Pages (public repos only; a repo whose tracked files pass
       1 GB cannot have one), then record the gitlinks in WBSps.ca with the redirects and relinked pages.
    5. python3 tools/qc_links.py on the changed site pages.

Related: tools/move_relink.py, tools/public_links.py, tools/pages_build.py (SITE_PART), tools/sim_home.py,
         tools/pipeline/make_wiki.py, tools/pipeline/make_html.py
"""
import argparse
import html
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wbs_home import repo_dir, SITE   # noqa: E402

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE_URL = 'https://wardbecksystems.github.io/WBSps.ca/'
PAGES = os.path.join(SITE, 'PAGES')
TSV = os.path.join(TOP, 'tools', 'device_pages_home.tsv')
GEN = '<meta name="generator" content="device_pages_home.py">'
SAFE = "/%:@&=+$,;!*~()'"
FAMILIES = ('PRODUCTS.', 'SUBASSEMBLY.', 'Premote.WBSps.ca')


def rel(p):
    return os.path.relpath(p, TOP).replace(os.sep, '/')


def site_url(path):
    """https URL of a path from the WBSps.ca repo root, as the main site serves it."""
    path = path[len('WBSps.ca/'):] if path.startswith('WBSps.ca/') else path
    return SITE_URL + quote(path, safe=SAFE)


def read(p):
    with open(p, encoding='utf-8', errors='surrogateescape') as fh:
        return fh.read()


def write(p, s, dry, done):
    if os.path.exists(p) and read(p) == s:
        return
    done.append(rel(p))
    if not dry:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8', errors='surrogateescape') as fh:
            fh.write(s)


def is_redirect(t):
    return 'http-equiv="refresh"' in t[:1500] and len(t) < 2000


def is_redirect_md(t):
    return "own page now: [" in t and len(t) < 1500


def ours(p):
    return not os.path.exists(p) or GEN in read(p)[:3000]


# ---- what there is -------------------------------------------------------------------------------------------------
def candidates():
    """[(repo name, clone folder)] public submodules of the families, with no root index.html of anyone else's."""
    out = []
    gm = subprocess.run(['git', '-C', TOP, 'config', '-f', '.gitmodules', '--get-regexp', r'\.url$'],
                        capture_output=True, text=True).stdout.split('\n')
    for line in gm:
        if not line.strip():
            continue
        name = re.sub(r'\.git$', '', line.split()[1].rstrip('/')).rsplit('/', 1)[-1]
        if not name.startswith(FAMILIES):
            continue
        d = repo_dir(name)
        if d and os.path.isdir(d) and ours(os.path.join(d, 'index.html')):
            out.append((name, d))
    return sorted(out)


def catalogue():
    man = json.load(open(os.path.join(SITE, 'siumulation-plugins', '_manifest.json'), encoding='utf-8'))
    wl = read(os.path.join(SITE, 'siumulation-plugins', 'wiki_links.js'))
    m = re.search(r'SIM_WIKI\s*=\s*(\{.*\})', wl, re.S)
    wiki = json.loads(m.group(1).rstrip().rstrip(';')) if m else {}
    return man, wiki


def front(md):
    """YAML-ish front matter of a wiki .md: {key: value}."""
    out = {}
    m = re.match(r'^---\n(.*?)\n---\n', md, re.S)
    if m:
        for l in m.group(1).split('\n'):
            k, _, v = l.partition(':')
            v = v.strip()
            try:
                out[k.strip()] = json.loads(v)
            except ValueError:
                out[k.strip()] = v.strip('"')
    return out


def devices(name, d, man, wiki, claimed):
    """[(page name, folder in the repo)] of the series' devices whose wiki page is still in PAGES/."""
    pages = {f[:-5] for f in os.listdir(PAGES) if f.endswith('.html')}
    out, seen = [], set()
    for f in sorted(os.listdir(d)):
        if f in pages and os.path.isdir(os.path.join(d, f)) and not f.startswith('.'):
            out.append((f, f))
            seen.add(f)
    for e in man:   # pages the series' simulations name, with no folder of their own in any series repo
        if e.get('repo') != name:
            continue
        for p in wiki.get(e['id'], []):
            if p in pages and p not in seen and claimed.get(p, name) == name and p not in claimed.get('', {}):
                out.append((p, p))
                seen.add(p)
    return out


# ---- link rewriting ------------------------------------------------------------------------------------------------
LINK = re.compile(r'''(?P<pre>(?:href|src)\s*=\s*["']|\]\()(?P<url>[^"'()\s<>]+)''')


def sim_links(t, ids, sim_url):
    """../siumulation.html?plugin=ID (a plugin of this repo) -> the repo's own simulator (absolute: public_links makes
    it relative in the repo's .html pages; a README on GitHub needs it absolute)."""
    def one(m):
        u = m.group('url')
        q = re.match(r'^(?:\.\./)*(?:https://wardbecksystems\.github\.io/WBSps\.ca/)?siumulation\.html\?plugin=([\w.-]+)(#.*)?$', u)
        if q and q.group(1) in ids:
            return m.group('pre') + sim_url + '?plugin=' + q.group(1) + (q.group(2) or '')
        return m.group(0)
    return LINK.sub(one, t)


def rebase_md(t, old_dir, new_dir, repo_root, moved):
    """Links of a wiki .md written for PAGES/, rewritten for its place in the repo: its own repo's files relative,
    everything else absolute on the main site (a .md page as its .html twin when there is one)."""
    def one(m):
        u = m.group('url')
        if re.match(r'^[a-z][a-z0-9+.-]*:|^[#/]', u, re.I):
            return m.group(0)
        path, _, frag = u.partition('#')
        path, _, qs = path.partition('?')
        tgt = os.path.normpath(os.path.join(old_dir, unquote(path))).replace(os.sep, '/')
        tgt, was = moved.get(tgt, tgt), tgt
        tail = ('?' + qs if qs else '') + ('#' + frag if frag else '')
        if tgt.startswith(repo_root + '/') and (tgt != was or os.path.exists(os.path.join(TOP, tgt))):
            r = os.path.relpath(tgt, new_dir).replace(os.sep, '/')
            return m.group('pre') + quote(r, safe=SAFE) + ('/' if u.endswith('/') else '') + tail
        if tgt.startswith('..'):
            return m.group(0)
        if tgt.endswith('.md') and os.path.exists(os.path.join(TOP, tgt[:-3] + '.html')):
            tgt = tgt[:-3] + '.html'
        if not os.path.exists(os.path.join(TOP, tgt)):
            return m.group(0)
        return m.group('pre') + site_url(tgt) + ('/' if u.endswith('/') else '') + tail
    return LINK.sub(one, t)


# ---- pages ---------------------------------------------------------------------------------------------------------
def redirect_html(title, url):
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>'
            f'<link rel="canonical" href="{url}"><meta http-equiv="refresh" content="0; url={url}">'
            f'<script>location.replace("{url}"+location.hash)</script></head><body><a href="{url}">{title}</a></body></html>')


def redirect_md(title, url):
    return f'# {title}\n\nThis is the device\'s own page now: [{title}]({url})\n'


def wiki_style():
    t = read(os.path.join(PAGES, 'Year-2015.html'))
    m = re.search(r'<style>.*?</style>', t, re.S)
    return m.group(0) if m else ''


def year(y):
    try:
        y = int(y)
        return f'{y}|{y - 1967}'
    except (TypeError, ValueError):
        return ''


def sheet(title, body, style, gh):
    nav = ''.join(f'<a href="{SITE_URL}{h}">{n}</a>' for h, n in (
        ('index.html', 'Index'), ('Home.html', 'Wiki home'), ('PAGES/Timeline.html', 'Timeline'),
        ('search.html', 'Search')))
    nav += f'<a href="https://github.com/WardBeckSystems/{gh}">GitHub</a>'
    return ('<!doctype html><html data-skin="wiki" lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">' + GEN +
            f'<title>{html.escape(title)}</title>'
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">'
            + style + f'<link rel="stylesheet" href="{SITE_URL}_catalog/wbs_skin.css" data-wbs-skin></head>'
            f'<body><article class="sheet"><div class="top">{nav}</div>\n{body}\n'
            '<div class="foot">An archive by Anthony Peter Kuzub · <a href="https://wbsps.ca">WBSps.ca</a> · '
            '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)<br><small>generated by tools/device_pages_home.py '
            'from README.md</small></div></article></body></html>\n')


def root_index(name, d, devs, sims, style):
    import markdown
    readme = os.path.join(d, 'README.md')
    md = read(readme) if os.path.exists(readme) else f'# {name}\n'
    md = re.sub(r'https://wardbecksystems\.github\.io/WBSps\.ca/siumulation\.html\?plugin=([\w.-]+)',
                lambda m: 'SIMULATION/?plugin=' + m.group(1) if m.group(1) in sims else m.group(0), md)
    md = re.sub(r'https://wardbecksystems\.github\.io/WBSps\.ca/siumulation-index\.html', 'SIMULATION/' if sims
                else r'\g<0>', md)
    m = re.search(r'<h1>(.*?)</h1>', markdown.markdown(md))
    title = re.sub(r'<[^>]+>', '', html.unescape(m.group(1))) if m else name
    devs = [x for x in devs if f'[{x[0]}](' not in md]   # a device the README lists already is not listed twice
    md = re.sub(r'\]\(https://wardbecksystems\.github\.io/WBSps\.ca/' + re.escape(rel(d)[len('WBSps.ca/'):]) + r'/([^)]*)\)',
                r'](\1)', md)   # its own pages relative
    body = markdown.markdown(md, extensions=['tables'])
    if devs:
        rows = []
        for page, folder, fm in devs:
            sim = [i for i, e in sims.items() if page in e['pages']][:1]
            link = ''.join(f'<a href="SIMULATION/?plugin={i}">simulation</a>' for i in sim)
            rows.append(f'<tr><td><a href="{quote(folder, safe=SAFE)}/">{html.escape(page)}</a></td>'
                        f'<td>{html.escape(str(fm.get("title", "")))}</td><td>{year(fm.get("year"))}</td>'
                        f'<td>{link}</td></tr>')
        table = ('<h2>Devices</h2><table><thead><tr><th>Device</th><th>What it is</th><th>Year</th><th></th></tr>'
                 '</thead><tbody>' + ''.join(rows) + '</tbody></table>')
        at = body.find('</p>', body.find('</h1>')) if '</h1>' in body else -1   # after the README's opening line
        body = body[:at + 4] + '\n' + table + body[at + 4:] if at >= 0 else table + body
    def gh(m):   # a folder with no page of its own, or a note, is read on GitHub (Pages lists no folders)
        u = m.group(2)
        if re.match(r'^[a-z][a-z0-9+.-]*:|^[#/]', u, re.I) or u.startswith('SIMULATION/'):
            return m.group(0)
        path = unquote(u.split('#')[0].split('?')[0]).rstrip('/')
        full = os.path.join(d, path)
        if os.path.isdir(full) and not os.path.exists(os.path.join(full, 'index.html')):
            return f'{m.group(1)}https://github.com/WardBeckSystems/{name}/tree/main/{quote(path, safe=SAFE)}"'
        if path.endswith('.md') and os.path.isfile(full):
            return f'{m.group(1)}https://github.com/WardBeckSystems/{name}/blob/main/{quote(path, safe=SAFE)}"'
        if path and not os.path.exists(full):   # the README names a folder that is not there: no link
            return 'data-gone="' + html.escape(u) + '"'
        return m.group(0)
    body = re.sub(r'(href=")([^"]*)"', gh, body)
    body = re.sub(r'<a data-gone="[^"]*">(.*?)</a>', r'\1', body)
    return sheet(title, body, style, name)


def sim_page(name, sims, devs):
    """SIMULATION/index.html: the main site's simulator core, running this repo's plugins from this folder."""
    pages = {p: f for p, f, _ in devs}
    here = {'repo': name, 'pages': {p: '../' + quote(f, safe=SAFE) + '/' for p, f in pages.items()}}
    first = sorted(sims)[0] if sims else ''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">{GEN}
<title>{html.escape(name)} simulations</title></head>
<body><p id="wait" style="font:14px system-ui;padding:40px;text-align:center">Loading the simulator…
<a href="{SITE_URL}siumulation.html?plugin={first}">open it on WBSps.ca</a></p>
<script>
/* The archive's one simulator core (WBSps.ca/siumulation.html, same origin), run here on this repo's own plugins:
   SIM_HERE tells it to list only {name}'s simulations, load them from this folder, and link this repo's device pages.
   Written by tools/device_pages_home.py. */
(async () => {{
  const core = {json.dumps(SITE_URL)}, here = {json.dumps(here)};
  here.dir = new URL('./', location.href).href;
  for (const k in here.pages) here.pages[k] = new URL(here.pages[k], location.href).href;
  try {{
    const r = await fetch(core + 'siumulation.html', {{cache: 'no-cache'}});
    if (!r.ok) throw new Error(r.status);
    let t = await r.text();
    t = t.replace(/<head>/i, '<head><base href="' + core + '"><script>window.SIM_HERE=' + JSON.stringify(here) + '<\\/script>');
    document.open(); document.write(t); document.close();
  }} catch (e) {{ document.getElementById('wait').insertAdjacentText('afterbegin', 'The simulator core could not load (' + e.message + '). '); }}
}})();
</script></body></html>
'''


# ---- main ----------------------------------------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='say what it would do, write nothing')
    ap.add_argument('--only', action='append', default=[], metavar='REPO', help='only this repo (repeatable)')
    ap.add_argument('--list', action='store_true', help='list the repos it serves and stop')
    ap.add_argument('--relink', action='store_true', help='after writing: move_relink.py and public_links.py')
    a = ap.parse_args()
    dry = a.dry_run
    repos = [(n, d) for n, d in candidates() if not a.only or n in a.only]
    # repos already served by an earlier run keep their place in the .tsv (index.html is theirs now)
    rows = []
    if os.path.exists(TSV):
        rows = [l.rstrip('\n').split('\t') for l in open(TSV, encoding='utf-8') if l.strip() and not l.startswith('#')]
    if a.list:
        for n, d in repos:
            print(n, rel(d))
        return
    man, wiki = catalogue()
    style = wiki_style()
    claimed = {}   # a page the simulations of two repos name goes to neither (it has a folder somewhere, or stays)
    for e in man:
        for p in wiki.get(e['id'], []):
            claimed[p] = e.get('repo') if claimed.get(p, e.get('repo')) == e.get('repo') else '?'
    # a device with a folder in a series repo belongs to that repo, whichever simulation names it
    pages = {f[:-5] for f in os.listdir(PAGES) if f.endswith('.html')}
    claimed[''] = {f for n, d in candidates() if n.startswith('PRODUCTS.') for f in os.listdir(d)
                   if f in pages and os.path.isdir(os.path.join(d, f))}
    done, moves, total = [], [], 0
    for name, d in repos:
        root = rel(d)
        sims = {e['id']: {'pages': wiki.get(e['id'], [])} for e in man
                if e.get('repo') == name and e.get('status') == 'ready' and os.path.exists(os.path.join(d, 'SIMULATION', e['file']))}
        sim_url = site_url(root + '/SIMULATION/')
        devs = []
        series = name.startswith('PRODUCTS.')
        found = devices(name, d, man, wiki, claimed) if series else []
        moved_map = {rel(os.path.join(PAGES, p + '.' + x)): rel(os.path.join(d, f, 'index.html' if x == 'html' else 'README.md'))
                     for p, f in found for x in ('html', 'md')}
        for page, folder in found:
            src_h, src_m = os.path.join(PAGES, page + '.html'), os.path.join(PAGES, page + '.md')
            new_h, new_m = os.path.join(d, folder, 'index.html'), os.path.join(d, folder, 'README.md')
            th = read(src_h)
            fm = front(read(src_m)) if os.path.exists(src_m) else {}
            title = re.search(r'<title>(.*?)</title>', th, re.S)
            title = title.group(1) if title else page
            url = quote(os.path.relpath(os.path.join(d, folder), PAGES).replace(os.sep, '/'), safe=SAFE) + '/'
            plain = re.sub(r'<[^>]+>', '', html.unescape(html.unescape(title)))
            if is_redirect(th):   # moved before: the repo's copy is the page; only the redirects are written again
                if os.path.exists(new_m):
                    fm = front(read(new_m)) or fm
                if os.path.exists(new_h):
                    devs.append((page, folder, fm))
                    write(src_h, redirect_html(title, url), dry, done)
                    if os.path.exists(src_m) and is_redirect_md(read(src_m)):
                        write(src_m, redirect_md(plain, url), dry, done)
                continue
            devs.append((page, folder, fm))
            total += 1
            write(new_h, sim_links(th, sims, sim_url), dry, done)
            moves.append((rel(src_h), rel(new_h), name))
            if os.path.exists(src_m):
                tm = sim_links(read(src_m), sims, sim_url)
                tm = rebase_md(tm, rel(PAGES), rel(os.path.join(d, folder)), root, moved_map)
                write(new_m, tm, dry, done)
                moves.append((rel(src_m), rel(new_m), name))
                write(src_m, redirect_md(plain, url), dry, done)
            write(src_h, redirect_html(title, url), dry, done)
        if series:
            print(f'{name}: {len(devs)} device pages ({sum(1 for m in moves if m[2] == name and m[0].endswith(".html"))} moved now), {len(sims)} simulations')
        if sims:
            write(os.path.join(d, 'SIMULATION', 'index.html'), sim_page(name, sims, devs), dry, done)
        write(os.path.join(d, 'index.html'), root_index(name, d, devs, sims, style), dry, done)
        write(os.path.join(d, '.nojekyll'), '', dry, done)
    have = {(r[0], r[1]) for r in rows}
    rows += [list(m) for m in moves if (m[0], m[1]) not in have]
    out = '# old page (path from the WBSps.ca repo root; now a redirect)\tits page now\trepo\n' + \
        ''.join('\t'.join(r) + '\n' for r in sorted(rows))
    write(TSV, out, dry, done)
    print(f'{len(repos)} repos, {total} device pages moved, {len(done)} files written' + (' (dry run)' if dry else ''))
    if dry:
        for f in done[:40]:
            print('  would write', f)
        return
    if a.relink:
        relink(rows, [rel(d) for n, d in repos])


def relink(rows, roots):
    """move_relink.py with every move (html pairs: those pages moved; md: links only), then public_links.py per repo."""
    pairs, mp = [], {}
    for old, new, _ in rows:
        if old.endswith('.html'):
            pairs += [old, new]
        else:
            mp[old] = new
    mapf = os.path.join(TOP, 'logs', 'device_pages_home.map.json')
    os.makedirs(os.path.dirname(mapf), exist_ok=True)
    json.dump(mp, open(mapf, 'w'), indent=0)
    ins = sorted({r for r in roots if '/PRODUCTS/' in r})
    cmd = [sys.executable, os.path.join(TOP, 'tools', 'move_relink.py'), *pairs, '--map', mapf]
    for i in ins:
        cmd += ['--in', i]
    print('move_relink.py:', len(pairs) // 2, 'pages,', len(mp), 'notes')
    subprocess.run(cmd, cwd=TOP, check=True)
    cmd = [sys.executable, os.path.join(TOP, 'tools', 'public_links.py')]
    for r in roots:
        cmd += ['--only', r]
    subprocess.run(cmd, cwd=TOP, check=True)


if __name__ == '__main__':
    main()
