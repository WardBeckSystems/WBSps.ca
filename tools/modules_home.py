#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""The list of module repos, and the 2026/Modules/<CAT>/<M> link farm that lets the pipeline find them.

Every module repo is a submodule cloned in WBSps.ca/Github.WardBeckSystems/MODULES/ (in its category's folder when ten
or more share it: MODULES/<CAT>/MODULES.<CAT>.<M>[-Function]; tools/wbs_home.py). The pipeline thinks in <CAT>/<M>
(the catalog db stores 2026-relative dests like Modules/AMPLIFIERS/M124/...), so 2026/Modules is a gitignored folder of
links, 2026/Modules/<CAT>/<M> -> the clone. modules() reads the module submodules out of .gitmodules; ensure_farm()
makes the missing links, re-points the wrong ones and removes the links of modules no longer registered. Tools list
modules with module_dirs() (the link paths, so path[-2:] is (CAT, M)) and never glob Products/.

Reads:   .gitmodules (the module submodules and their clone paths)
Writes:  2026/Modules/<CAT>/<M> symbolic links to the clones (and nothing else: a real folder there stops it)
Status:  library (imported by tools/sort_module_folders.py, make_panels.py, make_module_svg_gallery.py,
         module_extras.py, module_specs.py, make_module_readmes.py, regen_module_readmes.py, verify_repos.py,
         forum_quotes.py, build_plugins.py, export_cpp_modules.py, recategorize_modules.py, move_relink.py,
         fix_module_pages.py); also run on its own to rebuild the links
Rerun:   safe and idempotent: links already right are left alone; module_dirs() runs ensure_farm() every time
Needs:   standard library

Usage:
    python3 tools/modules_home.py --help
    python3 tools/modules_home.py --dry-run          # links it would make, re-point or remove; nothing written
    python3 tools/modules_home.py                    # (re)build the 2026/Modules/<CAT>/<M> links

Tutorial:
    1. Run it after a module repo is registered, renamed or moved to another category (.gitmodules changed).
    2. Run --dry-run first: "make" lines are new modules, "remove" lines modules no longer in .gitmodules.
    3. "is a real folder, not a link" means files were left in 2026/Modules/<CAT>/<M>: move them into the clone
       (tools/wbs_home.py repo_dir) first, then run again.
    4. In code: modules_home.modules() -> [(cat, code, clone)], module_dirs() -> link paths, module_dir('M124').

Related: tools/wbs_home.py, tools/module_layout.py, tools/module_repo_names.py
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = wbs_home.HOME   # the official local copy (kept as a name: callers read it)
FARM = os.path.join(ROOT, '2026', 'Modules')
NAME = re.compile(r'^MODULES\.([A-Z0-9-]+)\.(R?[A-Z]*\d+[A-Z0-9]*?)(?:-.+)?$')


def modules():
    """[(cat, code, clone dir)] for every module submodule in .gitmodules."""
    out = []
    with open(os.path.join(ROOT, '.gitmodules'), encoding='utf-8') as fh:
        text = fh.read()
    for path in re.findall(r'^\s*path = (WBSps\.ca/Github\.WardBeckSystems/(?:[^\n]*/)?MODULES\.[^\n/]+)$', text, re.M):
        m = NAME.match(os.path.basename(path))
        if m:
            out.append((m.group(1), m.group(2), os.path.join(ROOT, path)))
    return sorted(out)


def ensure_farm(dry_run=False):
    """Make every 2026/Modules/<CAT>/<M> link point at its clone; remove links of modules no longer registered.
    {link: clone}. dry_run: print what would change ("make", "repoint", "remove") and write nothing."""
    want = {os.path.join(FARM, c, m): d for c, m, d in modules()}
    if os.path.islink(FARM):
        if dry_run:
            print(f'remove  {FARM} (a link: becomes a folder of links)')
        else:
            os.remove(FARM)
    for link, d in want.items():
        target = os.path.relpath(d, os.path.dirname(link))
        if os.path.islink(link) and os.readlink(link) == target:
            continue
        if os.path.lexists(link) and not os.path.islink(link):
            raise SystemExit(f'{link} is a real folder, not a link: move it into its clone first')
        if dry_run:
            print(f'{"repoint" if os.path.lexists(link) else "make":7} {os.path.relpath(link, ROOT)} -> {target}')
            continue
        os.makedirs(os.path.dirname(link), exist_ok=True)
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(target, link)
    for cat in (os.listdir(FARM) if os.path.isdir(FARM) else []):   # links of modules no longer registered
        if not os.path.isdir(os.path.join(FARM, cat)):
            continue
        for m in os.listdir(os.path.join(FARM, cat)):
            p = os.path.join(FARM, cat, m)
            if os.path.islink(p) and p not in want:
                if dry_run:
                    print(f'remove  {os.path.relpath(p, ROOT)}')
                else:
                    os.remove(p)
    return want


def module_dirs():
    """The module folders as 2026/Modules/<CAT>/<M> (links into the clones), sorted."""
    return sorted(ensure_farm())


def module_dir(code):
    """2026/Modules/<CAT>/<code> for a module code (the link path), or None when no module repo has it."""
    return next((os.path.join(FARM, c, m) for c, m, _ in modules() if m == code), None)


def main():
    ap = argparse.ArgumentParser(description='Rebuild the 2026/Modules/<CAT>/<M> links to the module clones.')
    ap.add_argument('--dry-run', action='store_true', help='print what would change, write nothing')
    a = ap.parse_args()
    n = len(ensure_farm(dry_run=a.dry_run))
    print(f'{n} module links in 2026/Modules' + (' (dry run: nothing written)' if a.dry_run else ''))


if __name__ == '__main__':
    main()
