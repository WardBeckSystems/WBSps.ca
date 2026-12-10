#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Audit the disk against git: every repository checked out exactly once, where its index says it lives.

The user's rule (2026-12-06): "the physical disk represents the git — folders are git repos, no duplicates,
reference one another", and "the index repositories are the home for the submodules". This walks the workspace
for every git checkout (a `.git` folder or file), groups them by GitHub URL and reports:

  DUPLICATE   the same repository checked out in more than one folder (with each copy's state: commit,
              ahead / behind, uncommitted files), so the stale copies can be retired;
  NOT HOME    a repository an index repo lists as its submodule (Console, Intercom, ...) checked out
              somewhere other than inside that index at the path the index gives;
  EMPTY       a submodule folder of an index that holds no checkout (only the gitlink);
  DOUBLE REF  a repository registered both by WBSps.ca and by an index repo (the index should be the only one).
  shared      (not a fault) one repository that several repos register as their own submodule (Generators in the XTM
              and the Tap): each checkout is a reference its parent needs to build.

Reads:   every .git under the WBSps.ca root (node_modules, site/ and symlinks skipped); each .gitmodules
Writes:  nothing (a report on stdout; --json for machines)
Status:  active
Rerun:   safe, read-only; about 2 s (no network unless --fetch)
Needs:   git; standard library only

Usage:
    python3 tools/one_copy.py --help
    python3 tools/one_copy.py                 # the report; exit 1 when anything is out of place
    python3 tools/one_copy.py --fetch         # fetch each duplicate first so ahead / behind is current
    python3 tools/one_copy.py --json > x.json

Tutorial:
    1. Run it after moving or cloning repos. A clean run prints "one copy of everything" and exits 0.
    2. DUPLICATE: keep the registered copy (or the index's); before retiring another copy, its line must say
       "clean, nothing unpushed" (commit or push anything else first). Retire with `gio trash`, never rm.
    3. NOT HOME / EMPTY: move the checkout into the index folder at the path shown (`mv`; every clone has its own
       .git folder, so a rename is enough), then commit the index's gitlink and push it.
    4. DOUBLE REF: drop the registration from WBSps.ca (`git rm --cached` + its .gitmodules entry); the index repo
       is the one home, WBSps.ca references the index.

Related: tools/wbs_home.py (repo_dir finds clones, index homes first), tools/verify_repos.py, tools/pages_build.py
"""
import argparse
import json
import os
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# app repos whose submodules are code dependencies, not archive collections
APPS = {'XTM.WBSps.ca', 'Ward-Beck-Audio-Tap', 'YOU_TUBE', 'Ward-Beck-Plugin-Core', 'COMS.WBSps.ca', 'mxl-hands-on'}
SKIP = {'node_modules', '__pycache__', 'target', '.cache'}


def git(path, *args):
    r = subprocess.run(['git', '-C', path, *args], capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else ''


def norm(url):
    url = url.strip().rstrip('/')
    if url.endswith('.git'):
        url = url[:-4]
    if url.startswith('git@github.com:'):
        url = 'https://github.com/' + url[len('git@github.com:'):]
    return url.lower()


def checkouts(top, include_2026=False):
    """Every folder under top that is a git checkout (its own .git dir or a gitfile), symlinks not followed."""
    out = []
    for root, dirs, files in os.walk(top):
        rel = os.path.relpath(root, top)
        if rel == '.':
            dirs[:] = [d for d in dirs if d not in ('site',) and (include_2026 or d != '2026')]
        if '.git' in dirs or '.git' in files:
            if root != top:
                out.append(root)
        dirs[:] = [d for d in dirs if d not in SKIP and d != '.git' and not os.path.islink(os.path.join(root, d))]
    return out


def gitmodules(repo):
    """[(path, url)] from a repo's .gitmodules."""
    f = os.path.join(repo, '.gitmodules')
    if not os.path.isfile(f):
        return []
    lines = subprocess.run(['git', 'config', '-f', f, '-z', '--get-regexp', r'^submodule\..*\.(path|url)$'],
                           capture_output=True, text=True).stdout.split('\0')
    by = {}
    for entry in filter(None, lines):
        key, _, val = entry.partition('\n')
        name, field = key[len('submodule.'):].rsplit('.', 1)
        by.setdefault(name, {})[field] = val
    return [(v['path'], v['url']) for v in by.values() if 'path' in v and 'url' in v]


def registered(path, top):
    """True when path is a submodule its parent checkout registers (a gitlink), i.e. a reference, not a stray copy."""
    d = os.path.dirname(path)
    while d.startswith(top) and len(d) >= len(top):
        if os.path.exists(os.path.join(d, '.git')):
            rel = os.path.relpath(path, d)
            return bool(git(d, 'ls-files', '-s', '--', rel).startswith('160000'))
        if d == top:
            break
        d = os.path.dirname(d)
    return False


def state(path, fetch=False):
    if fetch:
        git(path, 'fetch', '-q')
    head = git(path, 'rev-parse', '--short', 'HEAD')
    sb = git(path, 'status', '-sb').splitlines()
    dirty = len(git(path, 'status', '--porcelain').splitlines())
    track = sb[0] if sb else ''
    unpushed = 'ahead' in track or '(no branch)' in track or 'No commits' in track
    return {'head': head, 'track': track.lstrip('# '), 'dirty': dirty,
            'safe': dirty == 0 and not unpushed}


def audit(top, fetch=False):
    found = {}
    for p in [top] + checkouts(top):
        u = norm(git(p, 'remote', 'get-url', 'origin'))
        if u:
            found.setdefault(u, []).append(p)
    root_mods = {norm(u): os.path.join(top, p) for p, u in gitmodules(top)}
    report = {'duplicate': [], 'not_home': [], 'empty': [], 'double_ref': []}
    shared = []
    # index repos: any checkout whose .gitmodules lists other repos of the archive
    index_home = {}
    top_url = norm(git(top, 'remote', 'get-url', 'origin'))
    for u, paths in found.items():
        if u == top_url:
            continue   # the site itself (and stale clones of it) is not an index
        for p in paths:
            if os.path.basename(p) in APPS:
                continue
            for sp, su in gitmodules(p):
                index_home.setdefault(norm(su), (p, os.path.join(p, sp)))
    for u, paths in sorted(found.items()):
        if len(paths) > 1 and all(registered(p, top) for p in paths) and \
                len({os.path.dirname(p) for p in paths}) == len(paths):
            shared.append({'url': u, 'copies': [os.path.relpath(p, top) for p in sorted(paths)]})
        elif len(paths) > 1:
            report['duplicate'].append({'url': u, 'copies': [dict(path=os.path.relpath(p, top), **state(p, fetch))
                                                             for p in sorted(paths)]})
    for u, (idx, want) in sorted(index_home.items()):
        have = found.get(u, [])
        if want not in have:
            if have:
                report['not_home'].append({'url': u, 'index': os.path.relpath(idx, top),
                                           'want': os.path.relpath(want, top),
                                           'now': [os.path.relpath(p, top) for p in have]})
            else:
                report['empty'].append({'url': u, 'want': os.path.relpath(want, top)})
        if u in root_mods:
            report['double_ref'].append({'url': u, 'index': os.path.relpath(idx, top),
                                         'root_path': os.path.relpath(root_mods[u], top)})
    return report, shared


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                 epilog='Tutorial and details: see the module docstring or tools/README.md.')
    ap.add_argument('--root', default=TOP, help='workspace root (default: the WBSps.ca repo)')
    ap.add_argument('--fetch', action='store_true', help='git fetch each duplicate first (network)')
    ap.add_argument('--json', action='store_true', help='print the report as JSON')
    a = ap.parse_args()
    rep, shared = audit(os.path.abspath(a.root), a.fetch)
    if a.json:
        json.dump(dict(rep, shared=shared), sys.stdout, indent=1)
        print()
    else:
        for d in shared:
            print(f"shared      {d['url']}  (a submodule of {len(d['copies'])} repos: {', '.join(d['copies'])})")
        for d in rep['duplicate']:
            print(f"DUPLICATE   {d['url']}")
            for c in d['copies']:
                ok = 'clean, nothing unpushed' if c['safe'] else f"{c['dirty']} uncommitted; {c['track']}"
                print(f"            {c['path']}  @{c['head']}  {ok}")
        for d in rep['not_home']:
            print(f"NOT HOME    {d['want']}  (now {', '.join(d['now'])})")
        for d in rep['empty']:
            print(f"EMPTY       {d['want']}  (no checkout of {d['url']} on disk)")
        for d in rep['double_ref']:
            print(f"DOUBLE REF  {d['root_path']}  (also in index {d['index']})")
        n = {k: len(v) for k, v in rep.items()}
        print('one copy of everything' if not any(n.values()) else
              f"{n['duplicate']} duplicate · {n['not_home']} not home · {n['empty']} empty · {n['double_ref']} double ref")
    sys.exit(1 if any(rep.values()) else 0)


if __name__ == '__main__':
    main()
