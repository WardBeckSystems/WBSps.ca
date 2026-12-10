#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Each converted board linked to its sub-assembly's repo, and each sub-assembly's repo to its boards.

It reads which boards belong to which SUBASSEMBLY.SA14-nnn repo (tools/subassemblies.json, from make_subassemblies.py)
and writes the link both ways: into each board's board.json and README.md and under its card on the boards' index, and
into each sub-assembly repo's README "## Boards" list, as links to the boards' pages on the site. It only rewrites a
file whose text changes, and prints each file it changes.

Reads:   tools/subassemblies.json; Engineering/PCB/<board>/board.json, README.md; Engineering/PCB/index.html;
         each SUBASSEMBLY.SA14-nnn repo's README.md (found with tools/wbs_home.py)
Writes:  Engineering/PCB/<board>/board.json ("subassembly": {sa, title, repo, url});
         Engineering/PCB/<board>/README.md (a "Sub-assembly:" line under the title, to the repo on GitHub);
         Engineering/PCB/index.html (the SA14-nnn under each board's card); <SA repo>/README.md (its boards linked)
Status:  active (written 2026-12-06; convert_boards.py runs it after it rewrites the boards)
Rerun:   safe and idempotent: the old links are taken out and written again; unchanged files are not touched
Needs:   standard library only

Usage:
    python3 tools/engineering/link_subassemblies.py --help
    python3 tools/engineering/link_subassemblies.py --dry-run     # name each file it would change
    python3 tools/engineering/link_subassemblies.py               # write the links both ways

Tutorial:
    1. Run it after tools/make_subassemblies.py changes tools/subassemblies.json, or after convert_boards.py (which
       already calls it).
    2. Run --dry-run first; "missing board folder" lines name boards in the JSON with no folder in Engineering/PCB.
    3. Run it, then commit the site files and, in each sub-assembly repo that changed, its README.md.
    4. tools/pipeline/folder_index.py shows the board.json link on each board's page.

Related: tools/make_subassemblies.py, tools/engineering/convert_boards.py, tools/pipeline/folder_index.py, tools/wbs_home.py
"""
import argparse, json, os, re, sys
from urllib.parse import quote

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(TOP, 'tools'))
import wbs_home   # noqa: E402

PCB = os.path.join(TOP, 'Engineering', 'PCB')
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
OWNER = 'WardBeckSystems'
DRY = False
MARK = 'Sub-assembly: '


def write(path, old, new, what):
    if new == old:
        return 0
    print(('would write ' if DRY else 'wrote ') + what)
    if not DRY:
        open(path, 'w', encoding='utf-8').write(new)
    return 1


def main():
    global DRY
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('--dry-run', action='store_true', help='name each file it would change, write nothing')
    DRY = ap.parse_args().dry_run
    index = json.load(open(os.path.join(TOP, 'tools', 'subassemblies.json'), encoding='utf-8'))
    of = {}   # board folder → its sub-assembly
    for repo, s in index.items():
        for b in s['boards']:
            of[b] = dict(sa=s['sa'], title=s['title'], repo=repo, url=f'https://github.com/{OWNER}/{repo}')
    n = 0
    for b, s in sorted(of.items()):
        d = os.path.join(PCB, b)
        if not os.path.isdir(d):
            print(f'missing board folder: {b} ({s["repo"]})')
            continue
        bj = os.path.join(d, 'board.json')
        if os.path.exists(bj):
            raw = open(bj, encoding='utf-8').read()
            rec = json.loads(raw)
            rec['subassembly'] = s
            n += write(bj, raw, json.dumps(rec, indent=2), f'{b}/board.json')
        rm = os.path.join(d, 'README.md')
        if os.path.exists(rm):
            old = open(rm, encoding='utf-8').read()
            lines = [x for x in old.split('\n') if not x.startswith(MARK)]
            line = f'{MARK}[{s["sa"]}' + (f' · {s["title"]}' if s['title'] else '') + f']({s["url"]})'
            at = next((i + 1 for i, x in enumerate(lines) if x.startswith('**')), 1)   # under the bold title, else the heading
            lines[at:at] = ['', line, '']
            new = re.sub(r'\n{3,}', '\n\n', '\n'.join(lines))
            n += write(rm, old, new, f'{b}/README.md')

    # the boards' index: the sub-assembly under each card's name
    ix = os.path.join(PCB, 'index.html')
    old = open(ix, encoding='utf-8').read()
    new = re.sub(r'<small class="sa">.*?</small>', '', old)
    for b, s in of.items():
        new = new.replace(f'<b>{b.replace("&", "&amp;")}</b>',
                          f'<b>{b.replace("&", "&amp;")}</b><small class="sa"><a href="{s["url"]}">{s["sa"]}</a></small>', 1)
    n += write(ix, old, new, 'Engineering/PCB/index.html')

    # each sub-assembly's repo: its boards linked to their pages
    for repo, s in sorted(index.items()):
        rm = os.path.join(wbs_home.repo_dir(repo), 'README.md')
        if not s['boards'] or not os.path.exists(rm):
            continue
        old = open(rm, encoding='utf-8').read()
        new = old
        for b in s['boards']:
            if os.path.isdir(os.path.join(PCB, b)):
                link = f'- [{b}]({SITE}Engineering/PCB/{quote(b)}/)'
                new = re.sub(rf'^- (?:`{re.escape(b)}`|\[{re.escape(b)}\]\([^)]*\))$', lambda m: link, new, flags=re.M)
        n += write(rm, old, new, f'{repo}/README.md')
    print(f'{len(of)} boards in {len(index)} sub-assemblies; {n} file(s) {"to change" if DRY else "changed"}')


if __name__ == '__main__':
    main()
