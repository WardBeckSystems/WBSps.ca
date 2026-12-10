#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Keep each device simulation in its device's repository, and the simulator's catalogue pointing at it.

The user (2026-12-04): "these simulations should live on the repo of the device". So each plugin lives at
<repo>/SIMULATION/<id>.js, its preview at <repo>/SIMULATION/<id>.png and its art in <repo>/SIMULATION/assets/ (one
folder per repo: devices of a series share it). WBSps.ca keeps the simulator itself: siumulation.html,
siumulation-index.html and siumulation-plugins/ (plugins.js, _manifest.json, wiki_links.js, _template.js); its tools are
in tools/simulation/. siumulation-plugins/_manifest.json names each plugin's "repo"; this tool writes its "dir", that
repo's SIMULATION/ folder as the site serves it, from tools/wbs_home.py. A plugin finds its art with SIM.art(id), which
reads "dir" from the catalogue, so a repo can move without editing the plugin.

Reads:   siumulation-plugins/_manifest.json; the clones under WBSps.ca/Github.WardBeckSystems (tools/wbs_home.py);
         for move: plugins, previews/ and assets/ still left in siumulation-plugins/
Writes:  _manifest.json ("dir" of every entry); move: the plugins, previews and art into <repo>/SIMULATION/ (git init
         of a repo not cloned yet); move and readme: the Simulations section of each repo's README.md (between the
         <!-- simulations --> markers)
Status:  active (dirs, readme); move is one-off (done 2026-12-04: the plugins moved into 29 device repos)
Rerun:   safe; dirs and readme rewrite the same text, move finds nothing left to move
Needs:   standard library only (git for a new repo); node to rebuild the catalogue afterwards

Usage:
    python3 tools/sim_home.py --help
    python3 tools/sim_home.py dirs --dry-run     # which "dir" values and READMEs would change, nothing written
    python3 tools/sim_home.py dirs               # refresh every "dir" in _manifest.json
    python3 tools/sim_home.py readme             # refresh "dir", then each repo's Simulations section
    python3 tools/sim_home.py move               # refresh "dir", move what is left in siumulation-plugins/, then readme

Tutorial:
    1. After tools/nest_home.py moves clones into family folders, run `dirs`, then node tools/simulation/build_catalog.js
       so plugins.js follows; open siumulation-index.html and check a few plugins still find their art.
    2. After adding a plugin to _manifest.json (with its "repo"), run `readme` so the repo's README lists it.
    3. `move` is only for a plugin dropped into siumulation-plugins/ the old way: it rewrites its asset paths to
       SIM.art(id) and moves it, its preview and its art (NO OWNER lines: art whose plugin it cannot tell; add it to OWNER).
    4. Commit in each device repo and in WBSps.ca with explicit paths.

Related: tools/wbs_home.py, tools/nest_home.py, tools/simulation/build_catalog.js, tools/simulation/make_previews.js
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wbs_home import HOME, repo_dir, nest, repos   # noqa: E402

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUG = os.path.join(TOP, 'WBSps.ca', 'siumulation-plugins')
MANIFEST = os.path.join(PLUG, '_manifest.json')
SITE_HOME = os.path.relpath(HOME, os.path.join(TOP, 'WBSps.ca'))   # Github.WardBeckSystems: the clones' path on the site (its root is WBSps.ca/)
OLD = 'siumulation-plugins/assets/'
SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
BEGIN, END = '<!-- simulations: tools/sim_home.py -->', '<!-- /simulations -->'
# a title for the repos made for the simulations (the rest have their README already)
TITLES = {'PRODUCTS.XTM4': 'Ward-Beck XTM4 meter', 'PRODUCTS.QUBE': 'Ward-Beck QubeAmp class-D amplifier',
          'PRODUCTS.PPM': 'Ward-Beck PPM driver 14-060', 'PRODUCTS.SLM': 'Ward-Beck SLM series loudness meters',
          'PRODUCTS.OBSOLETE': 'Ward-Beck obsolete products (QSP, SMS, VMS, misc)',
          'PRODUCTS.AV': 'Ward-Beck AV series (AVM, AVS, RA24, RAV 24, AVB VID BUDDY)', 'PRODUCTS.AMA': 'Ward-Beck AMA series',
          'PRODUCTS.DMS': 'Ward-Beck DMS series', 'PRODUCTS.RLM': 'Ward-Beck RLM series',
          'PRODUCTS.M400': 'Ward-Beck M400 series meter panels', 'PRODUCTS.SERIALBOX': 'Ward-Beck SerialBoxx series',
          'PRODUCTS.CUSTOM-SYSTEMS': 'Ward-Beck custom systems (55XXXX, 1994-98, E8200)',
          'SIMULATIONS.RD': 'Ward-Beck R&D register (2016): device simulations',
          'CONSOLE.MODEL.R2K': 'Ward-Beck R2K radio consoles'}
# art whose name does not start with its plugin's id
OWNER = {'mf6220-fan-door.jpg': 'mf6220-frame', 'mf6220-midplane.jpg': 'mf6220-frame',
         'rd53-concept-sketch.png': 'rd53-ideviceatodadapter'}


def load():
    with open(MANIFEST, encoding='utf-8') as fh:
        return json.load(fh)


def save(m):
    with open(MANIFEST, 'w', encoding='utf-8') as fh:
        json.dump(m, fh, indent=1, ensure_ascii=False)
        fh.write('\n')


def dirs(m):
    names = sorted(set(repos()) | {e['repo'] for e in m})
    for e in m:   # where the clone is (a project inside its index repo: Console/R2K (model)), else where it belongs
        d = repos().get(e['repo'])
        where = os.path.relpath(d, HOME).replace(os.sep, '/') if d else nest(e['repo'], names)
        e['dir'] = f'{SITE_HOME}/{where}/SIMULATION/'
    return m


def owner(name, ids):
    if name in OWNER:
        return OWNER[name]
    return next((i for i in sorted(ids, key=len, reverse=True) if name.startswith(i + '-') or name.startswith(i + '.')), None)


def rewrite(text, pid):
    """siumulation-plugins/assets/… -> SIM.art(id): the repo's art folder, wherever the site serves it."""
    art = f"SIM.art('{pid}')"
    text = re.sub(r"'siumulation-plugins/assets/'", art, text)                        # const ASSET = '…/assets/'
    text = text.replace("'" + OLD, art + "+'")                                         # '…/assets/x.svg', '…/assets/'+ID
    text = text.replace('href="' + OLD, 'href="${' + art + '}')                         # inside `…` templates
    return text.replace(OLD, 'SIMULATION/assets/')                                      # prose and comments


def move(m):
    ids = [e['id'] for e in m]
    by_id = {e['id']: e for e in m}
    moved = {'plugins': 0, 'previews': 0, 'assets': 0}
    new_repos = set()
    for e in m:
        d = os.path.join(TOP, e['dir'])
        root = os.path.dirname(os.path.normpath(d))
        if not os.path.isdir(os.path.join(root, '.git')):
            os.makedirs(root, exist_ok=True)
            subprocess.run(['git', 'init', '-q', '-b', 'main', root], check=True)
            new_repos.add(e['repo'])
        os.makedirs(os.path.join(d, 'assets'), exist_ok=True)
        src = os.path.join(PLUG, e['file'])
        if os.path.exists(src):
            with open(src, encoding='utf-8') as fh:
                text = fh.read()
            with open(os.path.join(d, e['file']), 'w', encoding='utf-8') as fh:
                fh.write(rewrite(text, e['id']))
            os.remove(src)
            moved['plugins'] += 1
        prev = os.path.join(PLUG, 'previews', e['id'] + '.png')
        if os.path.exists(prev):
            shutil.move(prev, os.path.join(d, e['id'] + '.png'))
            moved['previews'] += 1
    adir = os.path.join(PLUG, 'assets')
    for a in sorted(os.listdir(adir)) if os.path.isdir(adir) else []:
        o = owner(a, ids)
        if not o:
            print('NO OWNER', a)
            continue
        shutil.move(os.path.join(adir, a), os.path.join(TOP, by_id[o]['dir'], 'assets', a))
        moved['assets'] += 1
    for e in m:   # a plugin with no art of its own keeps no empty folder
        a = os.path.join(TOP, e['dir'], 'assets')
        if os.path.isdir(a) and not os.listdir(a):
            os.rmdir(a)
    print(moved, 'new repos:', sorted(new_repos))


def readme(m, dry_run=False):
    """Write the Simulations section of each repo's README.md; with dry_run, only list the READMEs that would change."""
    by_repo = {}
    for e in m:
        by_repo.setdefault(e['repo'], []).append(e)
    for name, es in sorted(by_repo.items()):
        root = os.path.dirname(os.path.normpath(os.path.join(TOP, es[0]['dir'])))
        p = os.path.join(root, 'README.md')
        old = open(p, encoding='utf-8').read() if os.path.exists(p) else (
            f'# {name}\n\n{TITLES.get(name, name)}\n\nPart of the Ward-Beck Systems Preservation Society archive — '
            'https://WBSps.ca\n\n© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)\n')
        rows = '\n'.join(f'- [{e.get("product") or e["id"]}]({SITE}siumulation.html?plugin={e["id"]}) — '
                         f'`SIMULATION/{e["file"]}`' for e in sorted(es, key=lambda e: e['id']))
        sec = (f'{BEGIN}\n## Simulations\n\nRun in the archive\'s device simulator ({SITE}siumulation-index.html). '
               f'Each plugin is `SIMULATION/<id>.js`, its art `SIMULATION/assets/`, its preview `SIMULATION/<id>.png`.\n\n'
               f'{rows}\n{END}')
        if BEGIN in old:
            new = re.sub(re.escape(BEGIN) + '.*?' + re.escape(END), lambda _: sec, old, flags=re.S)
        else:   # before the credit line when there is one
            i = old.find('Part of the Ward-Beck Systems')
            new = old[:i] + sec + '\n\n' + old[i:] if i >= 0 else old.rstrip('\n') + '\n\n' + sec + '\n'
        if new != old:
            if dry_run:
                print('would write', os.path.relpath(p, TOP))
                continue
            with open(p, 'w', encoding='utf-8') as fh:
                fh.write(new)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('cmd', choices=('dirs', 'move', 'readme'), help='dirs: refresh "dir"; readme: dirs + READMEs; '
                    'move: dirs + move what is left in siumulation-plugins/ + READMEs')
    ap.add_argument('--dry-run', action='store_true', help='report the "dir" values and READMEs that would change; '
                    'writes nothing (move is not run)')
    a = ap.parse_args()
    before = load()
    m = dirs(load())
    if a.dry_run:
        old = {e['id']: e.get('dir') for e in before}
        moved = [e['id'] for e in m if old.get(e['id']) != e['dir']]
        print(f'{len(moved)} of {len(m)} "dir" values would change' + (': ' + ' '.join(moved) if moved else ''))
        if a.cmd in ('move', 'readme'):
            readme(m, dry_run=True)
        return
    save(m)
    if a.cmd == 'move':
        move(m)
    if a.cmd in ('move', 'readme'):
        readme(m)


if __name__ == '__main__':
    main()
