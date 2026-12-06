#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Register submodules at their clone in WBSps.ca/Github.WardBeckSystems/ (the one local copy, tools/wbs_home.py).

For every submodule whose path is under a PREFIX: find its clone (the repo name, or the repo name plus its -Function
suffix after a GitHub rename), check the clone holds the submodule's recorded commit and has no uncommitted changes,
then move the gitlink in the index to the clone's path at the clone's HEAD and give .gitmodules the new path and the
clone's own origin URL. The old checkout is left on disk (trash it after checking: tools/trash_log.csv).

Reads:   .gitmodules, WBSps.ca's index (gitlinks), every clone under WBSps.ca/Github.WardBeckSystems (wbs_home.repos)
Writes:  .gitmodules (staged), the index (gitlinks moved), tools/submodule_moves.json {old path: new path}
Status:  one-off (done 2026-11-27: the 382 module submodules registered at their clones; Products/Modules emptied)
Rerun:   yes; a submodule already at its clone is not under the old PREFIX, so nothing happens to it
Needs:   git; standard library only

Usage:
    python3 tools/move_submodules_home.py --help
    python3 tools/move_submodules_home.py PREFIX [PREFIX ...] --dry-run   # what would move, nothing written
    python3 tools/move_submodules_home.py Products/Modules Products/Console  # move them (stages the change)

Tutorial:
    1. Clone every repo first into its place (tools/wbs_home.py nest()) and push each clone, so it holds the commit.
    2. Run with --dry-run; every SKIP line says why (no clone, clone behind the recorded commit, uncommitted work).
    3. Run it, then `git diff --cached --stat`; commit only .gitmodules and the moved gitlinks (git commit -- <paths>:
       other sessions share the index).
    4. Fix the links: tools/move_relink.py --map tools/submodule_moves.json. Then trash the old checkouts and log them.

Related: tools/wbs_home.py, tools/nest_home.py, tools/move_relink.py, tools/public_links.py
"""
import argparse
import json
import os
import re
import subprocess
import sys

import wbs_home

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.relpath(wbs_home.HOME, TOP).replace(os.sep, '/')   # WBSps.ca/Github.WardBeckSystems


def git(d, *a, check=False):
    r = subprocess.run(['git', '-C', os.path.join(TOP, d), *a], capture_output=True, text=True)
    if check and r.returncode:
        sys.exit(f'git {" ".join(a)} in {d}: {r.stderr}')
    return r


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('prefixes', nargs='+', metavar='PREFIX', help='submodule paths under this move (e.g. Products/Modules)')
    ap.add_argument('--dry-run', action='store_true', help='list what would move, write nothing')
    a = ap.parse_args()
    dry = a.dry_run
    prefixes = [p.rstrip('/') for p in a.prefixes]
    with open(os.path.join(TOP, '.gitmodules'), encoding='utf-8') as fh:
        text = fh.read()
    blocks = re.split(r'(?=^\[submodule )', text, flags=re.M)
    clones = sorted(wbs_home.repos())   # every clone, wherever its family folder is
    index = {l.split('\t', 1)[1]: l.split()[1] for l in git('.', 'ls-files', '-s').stdout.splitlines() if l.startswith('160000')}
    moves, out, problems = {}, [], []
    for b in blocks:
        m = re.search(r'^\s*path = (.*)$', b, re.M)
        u = re.search(r'^\s*url = (.*)$', b, re.M)
        if not m or not any(m.group(1) == p or m.group(1).startswith(p + '/') for p in prefixes):
            out.append(b); continue
        old = m.group(1)
        name = u.group(1).rstrip('/').split('/')[-1].removesuffix('.git')
        hit = [c for c in clones if c == name] or [c for c in clones if c.startswith(name + '-')]
        if len(hit) != 1:
            problems.append(f'{old}: clone of {name}: {hit or "none"}'); out.append(b); continue
        new = wbs_home.rel(hit[0])   # WBSps.ca/Github.WardBeckSystems/<family folders>/<clone>
        rec = index.get(old)
        head = git(new, 'rev-parse', 'HEAD').stdout.strip()
        if not rec or git(new, 'merge-base', '--is-ancestor', rec, head).returncode:
            problems.append(f'{old}: clone {hit[0]} HEAD {head[:9]} does not contain the recorded {str(rec)[:9]}'); out.append(b); continue
        if git(new, 'status', '--porcelain', '-uno', '--ignore-submodules=all').stdout.strip():
            problems.append(f'{old}: clone {hit[0]} has uncommitted changes'); out.append(b); continue
        origin = git(new, 'remote', 'get-url', 'origin').stdout.strip() or u.group(1)
        b = b.replace(m.group(0), m.group(0).replace(old, new)).replace(u.group(0), u.group(0).replace(u.group(1), origin))
        out.append(b)
        moves[old] = new
        if not dry:
            git('.', 'update-index', '--force-remove', old, check=True)
            git('.', 'update-index', '--add', '--cacheinfo', f'160000,{head},{new}', check=True)
    for p in problems:
        print('SKIP', p)
    print(f'{len(moves)} submodules {"would move" if dry else "moved"} to {HOME}/, {len(problems)} skipped')
    if not dry and moves:
        with open(os.path.join(TOP, '.gitmodules'), 'w', encoding='utf-8') as fh:
            fh.write(''.join(out))
        git('.', 'add', '.gitmodules', check=True)
        f = os.path.join(TOP, 'tools', 'submodule_moves.json')
        prev = {}
        if os.path.exists(f):
            with open(f, encoding='utf-8') as fh:
                prev = json.load(fh)
        prev.update(moves)
        with open(f, 'w', encoding='utf-8') as fh:
            json.dump(prev, fh, indent=1, sort_keys=True)


if __name__ == '__main__':
    main()
