#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Each converted board linked to its sub-assembly's repo, and each sub-assembly's repo to its boards.

    python3 tools/engineering/link_subassemblies.py [--dry-run]

Data: tools/subassemblies.json (make_subassemblies.py: SUBASSEMBLY.SA14-nnn repo → its boards, the folder names under
Engineering/PCB/). Writes, and is safe to run again:

- Engineering/PCB/<board>/board.json  "subassembly": {sa, title, repo, url}
- Engineering/PCB/<board>/README.md   a "Sub-assembly:" line under the title, to the repo on GitHub
- Engineering/PCB/index.html          the SA14-nnn under each board's card, to the repo
- <SA repo>/README.md                 its "## Boards" list linked to each board's page on the site

convert_boards.py runs this after it rewrites the boards; folder_index.py shows the board.json link on the board's page.
"""
import json, os, re, sys
from urllib.parse import quote

TOP = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(TOP, 'tools'))
import wbs_home   # noqa: E402

PCB = os.path.join(TOP, 'Engineering', 'PCB')
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
OWNER = 'WardBeckSystems'
DRY = '--dry-run' in sys.argv
MARK = 'Sub-assembly: '


def write(path, old, new, what):
    if new == old:
        return 0
    print(('would write ' if DRY else 'wrote ') + what)
    if not DRY:
        open(path, 'w', encoding='utf-8').write(new)
    return 1


def main():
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
