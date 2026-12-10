#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Run KiCad's own checks on every KiCad file of the archive: ERC on each schematic, DRC on each board.

The public repos are the submodules registered in .gitmodules under the home folder (private repos are never
registered). In each clone, git lists the committed .kicad_sch and .kicad_pcb files with their blob ids. Each new or
changed file is checked with `kicad-cli sch erc` or `kicad-cli pcb drc` (all severities, JSON report, 5 minutes at
most, several at a time); a file whose blob is unchanged keeps its last result. Violations are counted by severity
and kind, and kept (up to 250 per file) with their items and positions. viewer.html shows a schematic or board with
KiCanvas and lists its violations beside it; PAGES/KiCad-Checks.html is the index. A schematic traced from a scan is
lines with no parts yet, so its open wire ends are expected, not faults.

Reads:   .gitmodules; the KiCad files committed in each public clone under WBSps.ca/Github.WardBeckSystems (wbs_home);
         the last _catalog/kicad_checks/index.json
Writes:  _catalog/kicad_checks/index.json (one row per file: repo, folder, path, blob, check, counts by severity, the
         commonest kinds, KiCad version) and _catalog/kicad_checks/<repo>.json (every violation of that repo's files);
         a repo's file is removed when it has no checked files left
Status:  active
Rerun:   safe: only files whose blob changed are checked again (all with --force); the JSON is rewritten each run
Needs:   KiCad 9 (kicad-cli on PATH), git

Usage:
    python3 tools/kicad_checks.py --help
    python3 tools/kicad_checks.py --only CONSOLE.EuroConsole       # check one repo's files (repeat --only for more)
    python3 tools/kicad_checks.py                                  # every public repo, changed files only
    python3 tools/kicad_checks.py --force --jobs 4                 # check everything again, 4 at a time

Tutorial:
    1. Commit the KiCad file in its repo clone first: only committed files are checked, by blob id.
    2. Make sure the repo is a registered submodule (in .gitmodules); private repos are never checked.
    3. Run with --only <repo> for a quick look; the last lines name the files kicad-cli could not check.
    4. Open PAGES/KiCad-Checks.html (and the file in viewer.html) and read the violations; fix the data, not the output.
    5. Run without --only before committing _catalog/kicad_checks/ (with --only the index keeps rows of files that
       may since have gone).

Related: tools/eagle2kicad_pcb.py, tools/symbol_synth.py, tools/wbs_home.py, viewer.html
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOP, 'tools'))
import wbs_home  # noqa: E402

HOME = os.path.relpath(wbs_home.HOME, TOP).replace(os.sep, '/')   # WBSps.ca/Github.WardBeckSystems, as .gitmodules writes it
OUT = os.path.join(TOP, 'WBSps.ca', '_catalog', 'kicad_checks')
CAP = 250            # violations kept per file (the counts are always whole)
SEV = ('error', 'warning', 'exclusion', 'info')


DIRS = {}   # repo name -> its folder under HOME (MODULES/AMPLIFIERS/MODULES.AMPLIFIERS.M124-…; tools/wbs_home.py)


def public_repos():
    """The registered submodules in HOME (the public ones: private repos are never registered), by repo name."""
    paths = re.findall(r'^\s*path = (.*)$', open(os.path.join(TOP, '.gitmodules')).read(), re.M)
    for p in paths:
        p = p.strip()
        if p.startswith(HOME + '/'):
            DIRS[os.path.basename(p)] = p[len(HOME) + 1:]
    return sorted(DIRS)


def files_of(repo):
    """[(path, blob)] of the KiCad schematics and boards committed in the repo."""
    d = os.path.join(TOP, HOME, DIRS.get(repo, repo))
    if not os.path.exists(os.path.join(d, '.git')):
        return []
    out = subprocess.run(['git', '-C', d, 'ls-files', '-s', '-z', '--', '*.kicad_sch', '*.kicad_pcb'], capture_output=True).stdout
    rows = []
    for line in out.decode(errors='replace').split('\0'):
        if line:
            meta, path = line.split('\t', 1)
            rows.append((path, meta.split()[1]))
    return rows


def run(repo, path):
    """kicad-cli on one file -> (check, report dict) or (check, {'failed': reason})."""
    src = os.path.join(TOP, HOME, DIRS.get(repo, repo), path)
    check = 'erc' if path.endswith('.kicad_sch') else 'drc'
    with tempfile.TemporaryDirectory() as tmp:
        rpt = os.path.join(tmp, 'r.json')
        cmd = ['kicad-cli', 'sch' if check == 'erc' else 'pcb', check, '--format', 'json', '--severity-all', '-o', rpt, src]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        except subprocess.TimeoutExpired:
            return check, {'failed': 'timed out'}
        if not os.path.exists(rpt):
            return check, {'failed': (r.stderr or r.stdout).strip().splitlines()[-1:] or ['no report']}
        return check, json.load(open(rpt))


def violations(check, rep):
    """Every violation of a report as [severity, type, description, [[item, x, y], …]]."""
    vs = rep.get('violations', []) + [v for s in rep.get('sheets', []) for v in s.get('violations', [])]
    if check == 'drc':
        vs += [dict(v, type=v.get('type', 'unconnected_items')) for v in rep.get('unconnected_items', [])]
        vs += [dict(v, type=v.get('type', 'schematic_parity')) for v in rep.get('schematic_parity', [])]
    out = []
    for v in vs:
        items = [[i.get('description', ''), round(i.get('pos', {}).get('x', 0), 3), round(i.get('pos', {}).get('y', 0), 3)]
                 for i in v.get('items', [])]
        out.append([v.get('severity', 'error'), v.get('type', ''), v.get('description', ''), items])
    return out


def main():
    ap = argparse.ArgumentParser(description="KiCad's ERC / DRC (kicad-cli) on every committed KiCad file of the public repos.")
    ap.add_argument('--jobs', type=int, default=8, help='checks run at once (default 8)')
    ap.add_argument('--only', action='extend', nargs='+', default=[], metavar='REPO',
                    help='only these repos (by repo name); may be repeated')
    ap.add_argument('--force', action='store_true', help='check every file again, changed or not')
    a = ap.parse_args()
    jobs, force, only = a.jobs, a.force, a.only
    os.makedirs(OUT, exist_ok=True)
    idx_path = os.path.join(OUT, 'index.json')
    old = {(r['repo'], r['path']): r for r in json.load(open(idx_path))['files']} if os.path.exists(idx_path) else {}
    repos = [r for r in public_repos() if not only or r in only]
    todo, keep = [], []
    for repo in repos:
        for path, blob in files_of(repo):
            o = old.get((repo, path))
            if o and o.get('blob') == blob and not force:
                keep.append(o)
            else:
                todo.append((repo, path, blob))
    print(f'{len(todo)} files to check, {len(keep)} unchanged', flush=True)

    def one(t):
        repo, path, blob = t
        check, rep = run(repo, path)
        return repo, path, blob, check, rep
    with ThreadPoolExecutor(jobs) as pool:
        done = list(pool.map(one, todo))

    per_repo = {}
    for repo in {t[0] for t in todo}:   # the repos checked now: their detail files are rebuilt from scratch
        p = os.path.join(OUT, repo + '.json')
        per_repo[repo] = json.load(open(p)) if os.path.exists(p) else {}
        for path in list(per_repo[repo]):
            if (repo, path) in {(r, p_) for r, p_, *_ in todo}:
                del per_repo[repo][path]
    rows = list(keep)
    for repo, path, blob, check, rep in done:
        row = {'repo': repo, 'dir': DIRS.get(repo, repo), 'path': path, 'blob': blob, 'check': check}
        if 'failed' in rep:
            row['failed'] = ' '.join(rep['failed']) if isinstance(rep['failed'], list) else rep['failed']
        else:
            vs = violations(check, rep)
            sev = Counter(v[0] for v in vs)
            row['n'] = {s: sev[s] for s in SEV if sev[s]}
            row['kinds'] = Counter(v[1] for v in vs).most_common(6)
            row['kicad'] = rep.get('kicad_version', '')
            per_repo[repo][path] = {'check': check, 'units': rep.get('coordinate_units', 'mm'), 'total': len(vs), 'v': vs[:CAP]}
        rows.append(row)
    for repo, d in per_repo.items():
        p = os.path.join(OUT, repo + '.json')
        if d:
            with open(p, 'w') as fh:
                json.dump(d, fh, separators=(',', ':'))
        elif os.path.exists(p):
            os.remove(p)
    present = {(r, p) for r in repos for p, _ in files_of(r)} if not only else None
    if present is not None:
        rows = [r for r in rows if (r['repo'], r['path']) in present]
    for r in rows:
        r['dir'] = DIRS.get(r['repo'], r.get('dir', r['repo']))   # where it is now
    rows.sort(key=lambda r: (r['repo'], r['path']))
    tot = Counter()
    for r in rows:
        for s, n in r.get('n', {}).items():
            tot[r['check'] + ' ' + s] += n
    with open(idx_path, 'w') as fh:
        json.dump({'about': 'KiCad ERC (schematics) and DRC (boards) by kicad-cli, tools/kicad_checks.py', 'totals': dict(tot),
                   'files': rows}, fh, separators=(',', ':'))
    failed = [r for r in rows if 'failed' in r]
    print(f'{len(rows)} files: ' + ', '.join(f'{k} {v}' for k, v in sorted(tot.items())) + f'; {len(failed)} could not be checked')
    for r in failed[:10]:
        print('  FAILED', r['repo'], r['path'], r['failed'][:120])


if __name__ == '__main__':
    main()
