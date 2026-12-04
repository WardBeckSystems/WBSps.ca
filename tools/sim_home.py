#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Each device simulation lives in its device's repository (user, 2026-12-04: "these simulations should live on the
repo of the device"):

    <repo>/SIMULATION/<id>.js        the plugin
    <repo>/SIMULATION/<id>.png       its preview (the index card, the timeline)
    <repo>/SIMULATION/assets/…       its art (one folder per repo: devices of a series share it)

WBSps.ca keeps the simulator itself: siumulation.html, siumulation-index.html and siumulation-plugins/ (the catalogue
plugins.js, _manifest.json, wiki_links.js, _template.js and tools/). siumulation-plugins/_manifest.json names each
plugin's "repo"; "dir" is that repo's SIMULATION/ folder as the site serves it, written here from tools/wbs_home.py.
A plugin finds its art with SIM.art(id), which reads "dir" from the catalogue, so a repo can move without editing it.

    python3 tools/sim_home.py dirs     refresh every "dir" (after tools/nest_home.py moves clones), then run
                                       node siumulation-plugins/tools/build_catalog.js
    python3 tools/sim_home.py move     move plugins, previews and art still in siumulation-plugins/ into their repos
                                       (a repo not cloned yet is made at wbs_home.repo_dir with git init)
    python3 tools/sim_home.py readme   write the Simulations section of each repo's README.md (between the markers)
"""
import json, os, re, shutil, subprocess, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from wbs_home import HOME, repo_dir, nest, repos   # noqa: E402

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUG = os.path.join(TOP, 'siumulation-plugins')
MANIFEST = os.path.join(PLUG, '_manifest.json')
SITE_HOME = os.path.relpath(HOME, TOP)   # WBSps.ca/Github.WardBeckSystems: the clones sit at their site paths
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
    return json.load(open(MANIFEST))


def save(m):
    with open(MANIFEST, 'w') as fh:
        json.dump(m, fh, indent=1, ensure_ascii=False)
        fh.write('\n')


def dirs(m):
    names = sorted(set(repos()) | {e['repo'] for e in m})
    for e in m:
        e['dir'] = f'{SITE_HOME}/{nest(e["repo"], names)}/SIMULATION/'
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
            with open(os.path.join(d, e['file']), 'w') as fh:
                fh.write(rewrite(open(src).read(), e['id']))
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


def readme(m):
    by_repo = {}
    for e in m:
        by_repo.setdefault(e['repo'], []).append(e)
    for name, es in sorted(by_repo.items()):
        root = os.path.dirname(os.path.normpath(os.path.join(TOP, es[0]['dir'])))
        p = os.path.join(root, 'README.md')
        old = open(p).read() if os.path.exists(p) else (
            f'# {name}\n\n{TITLES.get(name, name)}\n\nPart of the Ward-Beck Systems Preservation Society archive — '
            'https://WBSps.ca · https://WBSps.Kuzub.com\n\n© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)\n')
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
            with open(p, 'w') as fh:
                fh.write(new)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd not in ('dirs', 'move', 'readme'):
        sys.exit(__doc__)
    m = dirs(load())
    save(m)
    if cmd == 'move':
        move(m)
    if cmd in ('move', 'readme'):
        readme(m)


if __name__ == '__main__':
    main()
