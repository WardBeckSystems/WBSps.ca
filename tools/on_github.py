#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Which files of a local folder are NOT on GitHub yet, matched by content (whatever their name or place).

The check before an old source folder (2026/Consoles, 2026/_inbox …) goes to the Trash (tools/REORGANIZE.md step 8:
"nothing left only on this disk"). Every clone's origin/main is read once: its git blob ids, and the sha256 of every
LFS object. Then each local file is hashed both ways; a file whose bytes are in any clone is on GitHub (in whatever
repo, under whatever name). The rest are listed, with what they are, so they can be distributed, or dropped for a
known reason (a PSD made into a JPEG, a JPEG shrunk, a PDF package split, a duplicate picture that lost the dedupe).

Reads:   every git clone under WBSps.ca/Github.WardBeckSystems (origin/main, else HEAD; no fetch: run
         tools/verify_repos.py first so the refs are current); the folders given
Writes:  nothing; --out FILE.tsv: one row per file not found (path, size, extension, renewed | only here)
Status:  active (written 2026-12-06 to empty 2026/)
Rerun:   safe, read-only; the clone index is cached in /tmp/on_github_index.json for an hour (--fresh to rebuild)
Needs:   git, git-lfs; standard library only

Usage:
    python3 tools/on_github.py --help
    python3 tools/on_github.py 2026/Consoles                       # a summary: found / missing by extension
    python3 tools/on_github.py 2026/Consoles --out /tmp/missing.tsv
    python3 tools/on_github.py 2026/_inbox 2026/_private --fresh

Tutorial:
    1. python3 tools/verify_repos.py: every clone OK (pushed), so origin/main is what GitHub holds.
    2. Run this on the folder. A file not found is "renewed" (a repo has a file of that name: the shrunk JPEG, the
       regenerated sidecar or page) or "only here". Exit 0 = nothing only here: the folder may go (gio trash, never rm).
    3. Otherwise read --out: distribute the files into their repos (tools/distribute_to_repo.py), or note why they are
       not wanted, then run again.

Related: tools/verify_repos.py, tools/one_copy.py, tools/distribute_to_repo.py, tools/REORGANIZE.md
"""
import argparse
import collections
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLONES = os.path.join(TOP, 'WBSps.ca', 'Github.WardBeckSystems')
CACHE = '/tmp/on_github_index.json'
SKIP_DIRS = {'.git', 'node_modules', '__pycache__'}


def clones():
    """Every git checkout under CLONES (symlinks not followed)."""
    out = []
    for d, ds, fs in os.walk(CLONES):
        if '.git' in ds or '.git' in fs:
            out.append(d)
        ds[:] = [x for x in ds if x not in SKIP_DIRS and not os.path.islink(os.path.join(d, x))]
    return out


def repo_ids(repo):
    """(git blob ids, LFS sha256 oids, file names) of the repo's origin/main (else HEAD)."""
    env = dict(os.environ, GIT_LFS_SKIP_SMUDGE='1', GIT_TERMINAL_PROMPT='0')
    ref = 'origin/main'
    if subprocess.run(['git', '-C', repo, 'rev-parse', '-q', '--verify', ref], capture_output=True).returncode:
        ref = 'HEAD'
    r = subprocess.run(['git', '-C', repo, 'ls-tree', '-r', ref], capture_output=True, text=True, env=env)
    blobs, names = [], []
    for ln in r.stdout.splitlines():
        meta, _, path = ln.partition('\t')
        if meta.split()[1:2] == ['blob']:
            blobs.append(meta.split()[2])
            names.append(os.path.basename(path))
    r = subprocess.run(['git', '-C', repo, 'lfs', 'ls-files', '-l', ref], capture_output=True, text=True, env=env)
    oids = [ln.split()[0] for ln in r.stdout.splitlines() if ln.strip()]
    return blobs, oids, names


def index(fresh):
    """Every clone's blob ids, LFS oids and file names (cached for an hour)."""
    if not fresh and os.path.exists(CACHE) and time.time() - os.path.getmtime(CACHE) < 3600:
        with open(CACHE) as f:
            d = json.load(f)
        if 'names' in d:
            return set(d['blobs']), set(d['oids']), set(d['names'])
    blobs, oids, names = set(), set(), set()
    cs = clones()
    with ThreadPoolExecutor(8) as ex:
        for b, o, n in ex.map(repo_ids, cs):
            blobs.update(b)
            oids.update(o)
            names.update(n)
    print(f'{len(cs)} clones: {len(blobs)} blobs, {len(oids)} LFS objects', file=sys.stderr)
    with open(CACHE, 'w') as f:
        json.dump({'blobs': sorted(blobs), 'oids': sorted(oids), 'names': sorted(names)}, f)
    return blobs, oids, names


def hashes(path):
    """(path, size, git blob id, sha256) of one file."""
    size = os.path.getsize(path)
    g = hashlib.sha1(b'blob %d\0' % size)
    s = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            g.update(chunk)
            s.update(chunk)
    return path, size, g.hexdigest(), s.hexdigest()


def files(folder):
    for d, ds, fs in os.walk(folder):
        ds[:] = [x for x in ds if x not in SKIP_DIRS and not os.path.islink(os.path.join(d, x))]
        for f in fs:
            p = os.path.join(d, f)
            if not os.path.islink(p) and os.path.isfile(p):
                yield p


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('folders', nargs='+', help='folders to check (symlinks inside are skipped)')
    ap.add_argument('--out', help='TSV of the files not found')
    ap.add_argument('--fresh', action='store_true', help='rebuild the clone index (else cached for an hour)')
    ap.add_argument('--dry-run', action='store_true', help='only count the files to hash')
    a = ap.parse_args()
    todo = [p for fo in a.folders for p in files(fo)]
    print(f'{len(todo)} files, {sum(os.path.getsize(p) for p in todo) / 1e9:.1f} GB to hash', file=sys.stderr)
    if a.dry_run:
        return 0
    blobs, oids, names = index(a.fresh)
    found, missing = 0, []
    with ProcessPoolExecutor(os.cpu_count()) as ex:
        for p, size, g, s in ex.map(hashes, todo, chunksize=16):
            if g in blobs or s in oids:
                found += 1
            else:
                kind = 'renewed' if os.path.basename(p) in names else 'only here'
                missing.append((p, size, os.path.splitext(p)[1].lower() or '(none)', kind))
    print(f'found {found}, not found {len(missing)} ({sum(m[1] for m in missing) / 1e9:.2f} GB)')
    for kind, say in (('renewed', 'a newer copy under the same name in a repo (shrunk, regenerated, re-made)'),
                      ('only here', 'ONLY HERE: no same content and no same name in any repo')):
        ms = [m for m in missing if m[3] == kind]
        by, mb = collections.Counter(m[2] for m in ms), collections.Counter()
        for m in ms:
            mb[m[2]] += m[1]
        print(f' {len(ms)} {say}')
        for ext, n in by.most_common(15):
            print(f'  {ext:10} {n:7}  {mb[ext] / 1e6:10.1f} MB')
    if a.out:
        with open(a.out, 'w') as f:
            f.write('path\tsize\text\tkind\n')
            for p, size, ext, kind in sorted(missing):
                f.write(f'{os.path.relpath(p, TOP)}\t{size}\t{ext}\t{kind}\n')
    return 0 if not any(m[3] == 'only here' for m in missing) else 1


if __name__ == '__main__':
    sys.exit(main())
