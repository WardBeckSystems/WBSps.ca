#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Module repo names: WardBeckSystems/MODULES.<CAT>.<M>-<Function-Words>, from the module's function.

The function of each module lives in tools/module_names.tsv (module<TAB>function, from the manuals, title blocks,
brochures and price lists). repo_name() turns it into the repo name (a module with no known function keeps the bare
MODULES.<CAT>.<M>); title() gives "<M> <function>" for page titles. Run on its own it renames the repos on GitHub and
sets their descriptions (gh api PATCH), or with --local points .gitmodules, the submodule config and each clone's
origin at the new names.

Reads:   tools/module_names.tsv; .gitmodules (the module submodules); GitHub (gh repo list, for the remote rename)
Writes:  remote: each module repo's name and description on GitHub. --local: .gitmodules, the submodule.<path>.url
         git config of WBSps.ca, and the origin URL of each clone (renaming the clone folder is tools/wbs_home.py's
         and tools/nest_home.py's job, not this one's)
Status:  library (imported by tools/make_module_readmes.py for title()); its renames were done 2026-11-26/27, run again
         when tools/module_names.tsv gains or changes a function
Rerun:   idempotent: a repo already at its name is patched to the same name and description; --local skips submodules
         whose URL is already right (but rewrites .gitmodules every time, unchanged when nothing moved)
Needs:   gh, logged in as an account that may rename WardBeckSystems repos (the remote rename only); git

Usage:
    python3 tools/module_repo_names.py --help
    python3 tools/module_repo_names.py --dry-run          # renames it would make on GitHub (reads gh repo list); nothing changed
    python3 tools/module_repo_names.py --local --dry-run  # submodule URLs it would re-point; nothing changed
    python3 tools/module_repo_names.py                    # rename on GitHub and set the descriptions
    python3 tools/module_repo_names.py --local            # point .gitmodules and each clone's origin at the new names

Tutorial:
    1. Add or correct the module's line in tools/module_names.tsv (module, a tab, its function in plain words).
    2. Run --dry-run and read the "old -> new" lines: only the modules you changed should appear.
    3. Run it (as WardBeckSystems: RULEBOOK 6.5), then --local, then move the clone folder to its new name
       (tools/wbs_home.py nest) and commit .gitmodules with an explicit path (git commit -- .gitmodules).
    4. Rebuild the module READMEs (tools/make_module_readmes.py) so their titles follow.

Related: tools/make_module_readmes.py, tools/modules_home.py, tools/wbs_home.py, tools/module_names.tsv
"""
import argparse
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OWNER = 'WardBeckSystems'


def functions():
    """{module code: its function} from tools/module_names.tsv."""
    out = {}
    with open(os.path.join(ROOT, 'tools', 'module_names.tsv'), encoding='utf-8') as fh:
        for line in fh:
            if line.startswith('#') or not line.strip():
                continue
            m, _, f = line.rstrip('\n').partition('\t')
            out[m.strip()] = f.strip()
    return out


def slug(text):
    return re.sub(r'[^A-Za-z0-9]+', '-', text).strip('-')


def repo_name(cat, mod, names=None):
    """MODULES.<cat>.<mod>-<Function-Words> (bare MODULES.<cat>.<mod> when the function is not known)."""
    f = (names if names is not None else functions()).get(mod, '')
    return f'MODULES.{cat}.{mod}' + (f'-{slug(f)}' if f else '')


def title(mod, names=None):
    """'<mod> <function>' for a page title."""
    f = (names if names is not None else functions()).get(mod, '')
    return f'{mod} {f}'.strip()


def submodules():
    """(path, cat, mod, current repo name) for every module submodule (WBSps.ca/Github.WardBeckSystems/…/MODULES.*)."""
    with open(os.path.join(ROOT, '.gitmodules'), encoding='utf-8') as fh:
        s = fh.read()
    rx = wbs_home.path_re()
    for path, url in re.findall(r'path = (WBSps\.ca/Github\.WardBeckSystems/[^\n]+)\n\s*url = (\S+)', s):
        h = rx.search(path + '/')   # the repo itself (not a folder inside one), wherever its family folder is
        if not h or h.group(2) or not h.group(1).startswith('MODULES.'):
            continue
        m = re.match(r'MODULES\.([A-Z0-9-]+)\.(R?[A-Z]*\d+[A-Z0-9]*?)(?:-.+)?$', os.path.basename(path))
        yield path, m.group(1), m.group(2), url.rstrip('/').split('/')[-1].removesuffix('.git')


def gh(*args):
    return subprocess.run(['gh', *args], capture_output=True, text=True)


def rename_remote(dry_run=False):
    """Rename every module repo on GitHub to repo_name() and set its description."""
    names = functions()
    have = set(gh('repo', 'list', OWNER, '--limit', '2000', '--json', 'name', '-q', '.[].name').stdout.split())
    for path, cat, mod, _ in submodules():
        old, new = f'MODULES.{cat}.{mod}', repo_name(cat, mod, names)
        desc = f'Ward-Beck Systems {title(mod, names)} ({cat}) — module archive for WBSps.ca'
        src = new if new in have else old if old in have else None
        if not src:
            print('not on GitHub yet:', old)
            continue
        if dry_run:
            if src != new:
                print(f'would rename {src} -> {new}')
            continue
        r = gh('api', '-X', 'PATCH', f'repos/{OWNER}/{src}', '-f', f'name={new}', '-f', f'description={desc}')
        print(('ok  ' if r.returncode == 0 else 'FAIL') + f' {src} -> {new}' + ('' if r.returncode == 0 else ' ' + r.stderr.strip()[:200]))
        time.sleep(0.5)


def point_local(dry_run=False):
    """.gitmodules, the submodule config and each clone's origin pointed at the new repo names."""
    gm = os.path.join(ROOT, '.gitmodules')
    with open(gm, encoding='utf-8') as fh:
        s = fh.read()
    names = functions()
    for path, cat, mod, cur in submodules():
        new = repo_name(cat, mod, names)
        if cur == new:
            continue
        url = f'https://github.com/{OWNER}/{new}.git'
        if dry_run:
            print(f'would point {path} -> {new}')
            continue
        s = re.sub(rf'(path = {re.escape(path)}\n\s*url = )\S+', lambda m: m.group(1) + url, s)
        full = os.path.join(ROOT, path)
        if os.path.exists(os.path.join(full, '.git')):
            subprocess.run(['git', '-C', full, 'remote', 'set-url', 'origin', url])
        subprocess.run(['git', '-C', ROOT, 'config', f'submodule.{path}.url', url])
        print(path, '->', new)
    if not dry_run:
        with open(gm, 'w', encoding='utf-8') as fh:
            fh.write(s)


def main():
    ap = argparse.ArgumentParser(description='Rename the module repos to MODULES.<CAT>.<M>-<Function> (GitHub, or --local).')
    ap.add_argument('--local', action='store_true', help='point .gitmodules and each clone\'s origin at the new names')
    ap.add_argument('--dry-run', action='store_true', help='print the renames, change nothing')
    a = ap.parse_args()
    if a.local:
        point_local(a.dry_run)
    else:
        rename_remote(a.dry_run)


if __name__ == '__main__':
    main()
