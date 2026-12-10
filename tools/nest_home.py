#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Re-file the clones in WBSps.ca/Github.WardBeckSystems where tools/wbs_home.py says they belong.

Names repeated ten or more times are kept in a folder (MODULES/<CAT>/, CONSOLE/, CONSOLE/MODEL/, INTERCOM/,
SUBASSEMBLY/, PRODUCTS/). For each clone not where wbs_home.nest() puts it: the folder is moved; a registered
submodule's gitlink is moved in the index (update-index, so it is the same commit) and its .gitmodules section
renamed. .gitignore's block for the clones is written again: one `!` line per family folder and per registered
top-level repo, and the unregistered (private) clones inside family folders named so they stay ignored. Links in
WBSps.ca's own tracked text files that name a moved repo's old folder (Github.WardBeckSystems/<repo>/... and its
%2F-encoded form) are pointed at the new one.

Reads:   every clone under WBSps.ca/Github.WardBeckSystems, WBSps.ca's index, .gitmodules, .gitignore, tracked text files
Writes:  moves clone folders; the index (gitlinks), .gitmodules, .gitignore, the relinked text files, tools/nest_moves.json
Status:  active (first run 2026-11-28; run again when a new family reaches ten repos)
Rerun:   yes; with every clone in place it moves nothing (it still rewrites .gitignore's clone block, same content)
Needs:   git; standard library only

Usage:
    python3 tools/nest_home.py --help
    python3 tools/nest_home.py --dry-run      # how many clones would move, and the first twelve
    python3 tools/nest_home.py                # move them, fix .gitmodules / .gitignore / links

Tutorial:
    1. Run --dry-run after cloning new repos. "0 clones to move" means nothing to do.
    2. Make sure no other session is working inside a clone that will move, then run it.
    3. Commit only what it lists: .gitmodules, .gitignore, the moved gitlinks and the relinked files
       (git commit -- <paths>; tools/nest_moves.json has the list). The submodules themselves do not change.
    4. Pages inside the submodules still name old places: run tools/public_links.py for those.

Related: tools/wbs_home.py, tools/move_submodules_home.py, tools/public_links.py, tools/sim_home.py
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home as w

TOP = w.TOP
HOME_REL = os.path.relpath(w.HOME, TOP).replace(os.sep, '/')   # WBSps.ca/Github.WardBeckSystems
TEXT = re.compile(r'\.(html?|md|js|json|txt|csv|tsv|py|css|xml|svg|yml|yaml)$', re.I)


def git(*a, inp=None):
    r = subprocess.run(['git', '-C', TOP, *a], capture_output=True, text=True, input=inp)
    if r.returncode:
        raise RuntimeError(f'git {" ".join(a)}: {r.stderr.strip()}')
    return r.stdout


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='count the clones that would move, change nothing')
    dry = ap.parse_args().dry_run
    clones = w.repos(refresh=True)
    names = list(clones)
    links = {}   # path -> sha of every gitlink under HOME
    for line in git('ls-files', '-s', '--', HOME_REL).splitlines():
        meta, path = line.split('\t', 1)
        if meta.startswith('160000'):
            links[path] = meta.split()[1]
    moves = []
    for name, d in sorted(clones.items()):
        old = os.path.relpath(d, TOP).replace(os.sep, '/')
        new = f'{HOME_REL}/{w.nest(name, names)}'
        if old != new:
            moves.append((name, old, new))
    print(f'{len(moves)} clones to move, {sum(o in links for _, o, _ in moves)} of them submodules')
    if dry:
        for m in moves[:12]:
            print('  ', m[1][len(HOME_REL) + 1:], '->', m[2][len(HOME_REL) + 1:])
        return
    gm_path = os.path.join(TOP, '.gitmodules')
    with open(gm_path, encoding='utf-8') as fh:
        gm = fh.read()
    idx_in = []
    for name, old, new in moves:
        os.makedirs(os.path.dirname(os.path.join(TOP, new)), exist_ok=True)
        os.rename(os.path.join(TOP, old), os.path.join(TOP, new))
        if old in links:
            idx_in.append(f'0 {"0" * 40}\t{old}')                 # remove the old gitlink
            idx_in.append(f'160000 {links[old]}\t{new}')         # and record it at its new path
            gm = gm.replace(f'[submodule "{old}"]', f'[submodule "{new}"]').replace(f'\tpath = {old}\n', f'\tpath = {new}\n')
    if idx_in:
        git('update-index', '--index-info', inp='\n'.join(idx_in) + '\n')
    with open(gm_path, 'w', encoding='utf-8') as fh:
        fh.write(gm)

    # .gitignore: the clones' folder is ignored; each family folder and each registered top-level repo is let through;
    # the unregistered (private) clones inside a family folder are named
    clones = w.repos(refresh=True)
    reg = set(re.findall(r'^\s*path = (.*)$', gm, re.M))
    fams = w.families(list(clones))
    top_reg = sorted(n for n, d in clones.items() if '/' not in os.path.relpath(d, w.HOME) and f'{HOME_REL}/{n}' in reg)
    private = sorted(os.path.relpath(d, TOP).replace(os.sep, '/') for n, d in clones.items()
                     if '/' in os.path.relpath(d, w.HOME) and os.path.relpath(d, TOP).replace(os.sep, '/') not in reg)
    block = ['# local clones of every WardBeckSystems repo: the one local copy, names repeated ten or more times in a folder',
             '# (tools/wbs_home.py, tools/nest_home.py). Registered ones are submodules; private clones stay ignored.',
             f'/{HOME_REL}/*'] + [f'!/{HOME_REL}/{f}/' for f in fams] + [f'!/{HOME_REL}/{n}' for n in top_reg] + \
            ['# private clones inside the family folders (never submodules: they break the Pages build)'] + [f'/{p}/' for p in private]
    gi_path = os.path.join(TOP, '.gitignore')
    with open(gi_path, encoding='utf-8') as fh:
        gi = fh.read().split('\n')
    start = next(i for i, l in enumerate(gi) if l.startswith('# local clones of every WardBeckSystems repo'))
    end = next(i for i in range(start, len(gi)) if not gi[i].strip())   # the block runs to the first blank line
    gi = gi[:start] + block + [''] + gi[end:]
    with open(gi_path, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(gi))

    # links: every tracked text file of WBSps.ca itself (not inside the submodules) that names an old folder
    moved = {name: (old, new) for name, old, new in moves}
    pat = re.compile(r'Github\.WardBeckSystems(/|%2F)(' + '|'.join(re.escape(n) for n in sorted(moved, key=len, reverse=True)) +
                     r')(?=/|%2F|["\'?#)<>\s\]]|$)')
    def sub(m):
        sep = m.group(1)
        new = moved[m.group(2)][1][len(HOME_REL) + 1:]
        return 'Github.WardBeckSystems' + sep + new.replace('/', sep)
    changed, refs = [], 0
    for f in git('ls-files', '-z').split('\0'):
        if not f or not TEXT.search(f) or f.startswith(HOME_REL + '/') or f in ('.gitmodules', '.gitignore'):
            continue
        p = os.path.join(TOP, f)
        if not os.path.isfile(p) or os.path.islink(p):
            continue
        try:
            s = open(p, encoding='utf-8').read()
        except (UnicodeDecodeError, OSError):
            continue
        if 'Github.WardBeckSystems' not in s:
            continue
        t, n = pat.subn(sub, s)
        if n:
            with open(p, 'w', encoding='utf-8') as fh:
                fh.write(t)
            changed.append(f)
            refs += n
    with open(os.path.join(TOP, 'tools', 'nest_moves.json'), 'w', encoding='utf-8') as fh:
        json.dump({'moves': moves, 'relinked_files': changed}, fh, indent=1)
    print(f'moved {len(moves)}; .gitignore: {len(fams)} family folders, {len(top_reg)} top-level, {len(private)} private clones named; '
          f'{refs} links in {len(changed)} files')


if __name__ == '__main__':
    main()
