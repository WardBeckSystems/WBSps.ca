#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Create the queued WardBeckSystems repos on GitHub and push their local clones, one at a time.

The queue is tools/repo_queue.json: a list of {"name", "path" (the local clone, relative to the WBSps.ca root),
"visibility" ("public" / "private"), "description"}. For each entry not marked done it creates the repo with gh
(a repo that exists already is only pushed), adds the origin remote and pushes HEAD to main. GitHub limits repo
creation ("too many repositories, too quickly"): on that answer it waits 3 minutes and tries again, never gives up.
A pushed entry is marked "done": true in the queue, so a rerun carries on where it stopped; entries added to the
queue while it runs are taken too. A queued path that no longer exists (the clones were nested by family since)
is found again by the repo's name (tools/wbs_home.py repo_dir).

Reads:   tools/repo_queue.json, each queued clone, GitHub (gh repo view)
Writes:  the GitHub repos (gh repo create), each clone's origin remote and its push, "done" marks in the queue
Status:  active (the 105 queued repos of 2026-11-27 are all done; add entries to queue more)
Rerun:   yes; done entries are skipped, an existing repo is only pushed
Needs:   git, gh (logged in to an account that can create repos in WardBeckSystems), network

Usage:
    python3 tools/create_repos.py --help
    python3 tools/create_repos.py --dry-run          # the entries it would take, nothing created or pushed
    python3 tools/create_repos.py                    # create and push every entry not done yet

Tutorial:
    1. Make the local clone first (git init, a first commit) where tools/wbs_home.py nest(name) says it belongs.
    2. Add an entry to tools/repo_queue.json: name, path (e.g. WBSps.ca/Github.WardBeckSystems/<nest>), visibility,
       description. Private repos (PRODUCTS.*, ENGINEERING.*, RECOVERY.*) must never become submodules (RULEBOOK 1.5).
    3. Run with --dry-run, check the list, then run it for real. It may wait for GitHub for a long time: leave it.
    4. Afterwards each entry has "done": true; register public repos as submodules and commit with explicit paths.

Related: tools/wbs_home.py, tools/make_project_repos.py, tools/create_module_repos.sh
"""
import argparse
import json
import os
import subprocess
import time

import wbs_home

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Q = os.path.join(TOP, 'tools', 'repo_queue.json')
OWNER = 'WardBeckSystems'


def sh(*a, **k):
    return subprocess.run(a, capture_output=True, text=True, **k)


def load():
    with open(Q) as fh:
        return json.load(fh)


def clone_of(e):
    """The entry's local clone: its queued path, or wherever its name is cloned now (the family folders)."""
    p = os.path.join(TOP, e['path'])
    return p if os.path.isdir(p) else wbs_home.repo_dir(e['name'])


def main():
    global Q
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='list the entries it would take; nothing created or pushed')
    ap.add_argument('--queue', default=Q, help='the queue file (default: tools/repo_queue.json)')
    a = ap.parse_args()
    Q = a.queue
    dry = a.dry_run
    seen = set()
    while True:   # entries added to the queue while this runs are taken too
        todo = [e for e in load() if not e.get('done') and e['name'] not in seen]
        if not todo:
            break
        e = todo[0]
        seen.add(e['name'])
        name, path = e['name'], clone_of(e)
        print(f'{name}: {e.get("visibility", "public")}  {os.path.relpath(path, TOP)}', flush=True)
        if dry:
            continue
        if sh('gh', 'repo', 'view', f'{OWNER}/{name}').returncode:
            while True:
                r = sh('gh', 'repo', 'create', f'{OWNER}/{name}', '--' + e.get('visibility', 'public'),
                       '--description', e.get('description', '')[:300])
                if not r.returncode or not sh('gh', 'repo', 'view', f'{OWNER}/{name}').returncode:
                    break
                print(f'  create failed ({r.stderr.strip()[:80]}); waiting 3 min', flush=True)
                time.sleep(180)
            time.sleep(20)
        url = f'https://github.com/{OWNER}/{name}.git'
        if sh('git', '-C', path, 'remote', 'get-url', 'origin').returncode:
            sh('git', '-C', path, 'remote', 'add', 'origin', url)
        r = sh('git', '-C', path, 'push', '-q', '-u', 'origin', 'HEAD:main')
        if r.returncode:
            print(f'  push failed: {r.stderr.strip()[:300]}', flush=True)
            continue
        fresh = load()   # the queue may have grown while this ran: mark this one done in the file as it is now
        for f in fresh:
            if f['name'] == name:
                f['done'] = True
        with open(Q, 'w') as fh:
            json.dump(fresh, fh, indent=1)
        print('  pushed', flush=True)


if __name__ == '__main__':
    main()
