#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Sort the loose files of each module folder into its kind folders.

The kind folders are SCHEMATICS/ MECHANICAL/ PINOUTS/ MANUALS/ PHOTOS/ SOFTWARE/ KICAD/ OCR/. For every file at a module's top level it asks tools/module_layout.py which kind it is (from its name, its .md note's
origin and its siblings), and every .md note goes to OCR/. With --apply it moves them: git mv for files the module repo
tracks (in batches), a plain rename for the media the repo ignores. It fixes the relative links inside the moved notes,
makes a kind folder only when something goes in it, and appends old -> new paths (relative to 2026/) to
tools/module_moves.tsv so the database and the site can follow (tools/apply_module_moves.py). ABOUT (what each kind
folder holds) is also imported by tools/make_module_readmes.py.

Reads:   each module folder (2026/Modules/<CAT>/<M>, links to the clones, from tools/modules_home.py), its .md notes
Writes:  with --apply: the moved files and fixed notes in each module repo (git mv stages them there),
         tools/module_moves.tsv (appended). Even without --apply, tools/modules_home.py refreshes the 2026/Modules links
Status:  one-off (done 2026-11-25: every module folder sorted by kind); ABOUT is a library (imported by make_module_readmes)
Rerun:   safe; a sorted module has nothing at its top level to move. module_moves.tsv is appended, never rewritten
Needs:   git; tools/module_layout.py, tools/modules_home.py

Usage:
    python3 tools/sort_module_folders.py --help
    python3 tools/sort_module_folders.py --dry-run                  # counts per kind and random samples, nothing moved
    python3 tools/sort_module_folders.py --apply                    # sort every module folder
    python3 tools/sort_module_folders.py --apply 2026/Modules/AMPLIFIERS/M124    # just these folders

Tutorial:
    1. Use it when files land loose at the top of module folders again (a new scan batch, a recovered drive).
    2. Run the dry run and read the samples per kind: a drawing filed under MANUALS means module_layout.kind_of needs a
       rule, not a hand move. --samples sets how many per kind (default 15, or the N environment variable).
    3. Run --apply on one module first, check its folders and that its notes' links still open.
    4. Run tools/apply_module_moves.py so the database and site follow, then commit in each module repo with explicit paths.

Related: tools/module_layout.py, tools/modules_home.py, tools/apply_module_moves.py, tools/make_module_readmes.py
"""
import argparse
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from urllib.parse import quote, unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from module_layout import KINDS, TOP, is_note, kind_of, origin_of  # noqa: E402
import modules_home  # noqa: E402  the module folders (2026/Modules/<CAT>/<M> -> clones)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y2026 = os.path.join(ROOT, '2026')
MOVES = os.path.join(ROOT, 'tools', 'module_moves.tsv')
LINK = re.compile(r'\]\(([^)\s]+)\)')


def plan(moddir):
    names = [n for n in os.listdir(moddir) if not n.startswith('.')]
    files = [n for n in names if n not in TOP and n not in KINDS and not is_note(n)]
    notes = [n for n in names if is_note(n)]
    out = []
    for n in files:
        note = n + '.md'
        k = kind_of(n, origin_of(os.path.join(moddir, note)) if note in notes else '', names, os.path.join(moddir, n))
        out.append((n, f'{k}/{n}'))
    out += [(n, f'OCR/{n}') for n in notes]
    return out


def fix_links(text, old_dir, new_dir, newpath_of):
    """Relative links in a note moved from old_dir to new_dir; links to moved siblings point at their new place."""
    def sub(m):
        url = m.group(1)
        if re.match(r'^[a-z]+:|^#|^/', url):
            return m.group(0)
        target = os.path.normpath(os.path.join(old_dir, unquote(url)))
        target = newpath_of.get(target, target)
        rel = os.path.relpath(target, new_dir).replace(os.sep, '/')
        return '](' + quote(rel, safe='/#()') + ')'
    return LINK.sub(sub, text)


ABOUT = {
    'SCHEMATICS': 'Electrical drawings: schematics (-02-), functional diagrams (-01-), component layouts (-06-), wiring (-09-), '
                  'PCB files (.pcb .dsn), and beside each scan its `(EXTRACTED).svg`: the vectors traced from it.',
    'MECHANICAL': 'Mechanical drawings: front panels, cover plates, metalwork and hardware (-03- drawings), AutoCAD files, '
                  'each with its `(EXTRACTED).svg` vectors; `<module> - front panel.svg` is the front panel as vectors.',
    'PINOUTS': 'Pinouts: the RTO-144 edge connector (connection sheets, connector layouts and rear views, strapping), and '
               'the pinout / connections drawings made from them. The module root `RTO.json` lists every contact.',
    'KICAD': 'KiCad: a schematic (`.kicad_sch`) traced from each electrical drawing, the module symbol (`.kicad_sym`) and '
             'its PCB projects. Traced schematics are the line work only: redraw with symbols over them.',
    'MANUALS': 'Manuals and manual pages, price lists, RTO-144 connection sheets, brochures, ads and other document scans.',
    'PHOTOS': 'Photographs of the module itself: front, back, inside, racked.',
    'SOFTWARE': 'Program listings and firmware, and `plugin/`: the module as a Rust VST3 / CLAP plugin and Audio Tap insert, '
                'where there is one.',
    'OCR': 'The note of every file in this module, `<file name>.md`: its date and how it was dated, where it came from, '
           'its SHA-256, the title block, traced vectors and the text recovered by OCR.',
}


def tracked_files(moddir):
    """Paths git knows under moddir (the module's own repo, or WBSps.ca for a module not split off yet)."""
    out = subprocess.run(['git', '-C', moddir, 'ls-files', '-z', '--', '.'], capture_output=True, check=True).stdout
    return {p for p in out.decode('utf-8', 'surrogateescape').split('\0') if p}


def apply(moddir, moves):
    newpath_of = {os.path.join(moddir, a): os.path.join(moddir, b) for a, b in moves}
    for k in {b.split('/')[0] for a, b in moves}:   # a kind folder only when something goes in it (no placeholder README)
        os.makedirs(os.path.join(moddir, k), exist_ok=True)
    known = tracked_files(moddir)
    by_kind = {}
    for a, b in moves:
        if a in known or a + '/' in {p[:len(a) + 1] for p in known if p.startswith(a + '/')}:
            by_kind.setdefault(b.split('/')[0], []).append(a)
    for k, srcs in by_kind.items():   # tracked: git mv, in batches (one index write per batch)
        for i in range(0, len(srcs), 200):
            subprocess.run(['git', '-C', moddir, 'mv', '-k', '--', *srcs[i:i + 200], k + '/'], check=True)
    for a, b in moves:                # the rest (media the repos ignore): a plain rename, the hard link goes with it
        src, dst = os.path.join(moddir, a), os.path.join(moddir, b)
        if os.path.lexists(src) and not os.path.lexists(dst):
            os.rename(src, dst)
    for a, b in moves:
        dst = os.path.join(moddir, b)
        if b.startswith('OCR/'):
            with open(dst, encoding='utf-8') as fh:
                t = fh.read()
            n = fix_links(t, moddir, os.path.join(moddir, 'OCR'), newpath_of)
            if n != t:
                with open(dst, 'w', encoding='utf-8') as fh:
                    fh.write(n)
    rel = os.path.relpath(moddir, Y2026).replace(os.sep, '/')
    with open(MOVES, 'a', encoding='utf-8') as fh:
        for a, b in moves:
            fh.write(f'{rel}/{a}\t{rel}/{b}\n')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('dirs', nargs='*', help='module folders to sort (default: every module, tools/modules_home.py)')
    ap.add_argument('--apply', action='store_true', help='move the files (default: dry run)')
    ap.add_argument('--dry-run', action='store_true', help='counts and samples only (the default without --apply)')
    ap.add_argument('--samples', type=int, default=int(os.environ.get('N', 15)), help='samples per kind in a dry run')
    a = ap.parse_args()
    apply_it = a.apply and not a.dry_run
    dirs = [os.path.abspath(d) for d in a.dirs] or modules_home.module_dirs()
    total, samples = Counter(), defaultdict(list)
    for d in dirs:
        moves = plan(d)
        for src, dst in moves:
            k = dst.split('/')[0]
            total[k] += 1
            samples[k].append(f'{os.path.basename(d)}: {src}')
        if apply_it and moves:
            apply(d, moves)
    print(dict(total))
    if not apply_it:
        rng = random.Random(1)
        for k, v in samples.items():
            print(f'\n== {k}')
            for s in rng.sample(v, min(len(v), a.samples)):
                print('  ', s)


if __name__ == '__main__':
    main()
