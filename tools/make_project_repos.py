#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Every console and intercom project in 2026/Consoles as its own repository, homed in its family's index repo.

The projects come from tools/make_job_repos.py (job numbers YY####, merged): CONSOLE.<job>-<client> for a console job,
INTERCOM.<job>-<client> for an intercom job (MicroCOM, MiniCOM, matrices, IFB), CONSOLE.MODEL.<model> for a console
model, CONSOLE.<name> for a project with no job number, and one per project folder of the photo piles. What may be
public is decided by the site's own gate, tools/pipeline/make_site.py: a file on its ban list (private originals,
e-mail, "DO NOT UPLOAD" ...) stays out, and every note (.md) goes in scrubbed of logins and e-mail addresses. Files
are staged as hard links (STAGE_DIR, default /tmp/project-stage), the repo is created on GitHub (backing off under
GitHub's creation limit) and cloned INSIDE its index repo (CONSOLE/Console/<project folder>, INTERCOM/Intercom/...:
the index is the one home of its projects, user 2026-12-06), and tools/distribute_to_repo.py commits and pushes.
--index then registers every project in WardBeckSystems/Console and WardBeckSystems/Intercom (.gitmodules + gitlink
= the clone's pushed HEAD), rewrites their README and jobs.csv, and commits and pushes. It only adds and updates:
it never removes a project or a checkout. WBSps.ca registers only the two index repos.

Reads:   2026/Consoles (make_job_repos.SRC); the ban list and scrubber of tools/pipeline/make_site.py;
         tools/project_repos.json and project_repos_extra.json; the index repos' .gitmodules; GitHub (gh)
Writes:  GitHub repos CONSOLE.* / INTERCOM.* / CONSOLE.MODEL.* (created, committed, pushed) and their clones inside
         CONSOLE/Console or INTERCOM/Intercom; tools/project_repos.json; with --index the Console and Intercom repos
         (README.md, jobs.csv, .gitmodules, gitlinks: committed and pushed) and _catalog/index_homes.js (for 404.html)
Status:  active (337 project repos made 2026-11-27; homed in the index repos 2026-12-06)
Rerun:   projects already in project_repos.json are skipped; --index is idempotent (a project whose clone has
         unpushed commits is left at its old gitlink and reported); --dry-run stages and counts only, and with
         --index shows what would change (no commit, no push)
Needs:   gh (logged in as WardBeckSystems), git, tools/distribute_to_repo.py; network

Usage:
    python3 tools/make_project_repos.py --help
    python3 tools/make_project_repos.py --dry-run                 # files each project would get; stages in STAGE_DIR, then removes
    python3 tools/make_project_repos.py --only CONSOLE.940238-X   # make one project's repo (inside its index)
    python3 tools/make_project_repos.py --index --dry-run         # what the index repos would gain or update
    python3 tools/make_project_repos.py --index                   # register + refresh the indexes (commit + push)

Tutorial:
    1. A new project started as a repo (not from 2026/Consoles): clone it inside CONSOLE/Console (or
       INTERCOM/Intercom) under its project folder name, add it to tools/project_repos_extra.json with its kind,
       title, job, year, folders, files and sha, then run --index.
    2. Before --index, check `gh auth status` is WardBeckSystems (RULEBOOK 6.5): it commits and pushes the indexes.
    3. After --index, record the index repos' new gitlinks in WBSps.ca (git commit -- <index path>) and push.
    4. Check with `python3 tools/one_copy.py`: every project checked out once, inside its index.

Related: tools/make_job_repos.py, tools/distribute_to_repo.py, tools/wbs_home.py, tools/one_copy.py,
         tools/project_repos.json
"""
import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import time
from urllib.parse import quote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import make_job_repos as J  # noqa: E402
import wbs_home  # noqa: E402

TOP = J.TOP
G = wbs_home.HOME
OWNER = 'WardBeckSystems'
PILES = {('1960-1969', '1967-1969'), ('1970-1979', '1970-1979'), ('1980-1989', '1980-1989'), ('1980-1989', '1989-1999')}
STAGE = os.path.join(os.environ.get('STAGE_DIR', '/tmp'), 'project-stage')
STATE = os.path.join(TOP, 'tools', 'project_repos.json')   # repo name -> {kind, title, folders, sha}
EXTRA = os.path.join(TOP, 'tools', 'project_repos_extra.json')   # projects started as repos, not from 2026/Consoles
TRAILER = '\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'


def slug(s):
    s = re.sub(r'[^A-Za-z0-9._-]+', '-', s).strip('-.')
    return re.sub(r'-{2,}', '-', s)


def projects():
    """[(repo, kind, title, job, year, [(dec, dir-relative-to-SRC)])]"""
    jobs, other, years = J.collect()
    out = []
    for no in sorted(jobs):
        folders = jobs[no]
        kind = J.kind_of(no, folders)
        names = [n for _, _, n in folders if n]
        what = max(names, key=lambda s: (sum(ch.isupper() for ch in s), len(s))) if names else ''
        year = years.get(no) or ('19' if no[:2] > '30' else '20') + no[:2]
        title = f'{no} - {what}' if what else no
        out.append((f'{kind.upper()}.{slug(title)}', kind, title, no, year, [(dec, d) for dec, d, _ in folders]))
    # collect() skips a folder named like its decade (1970-1979/1970-1979): those are photo piles, add them
    other = list(other) + [(dec, d) for dec, d in sorted(PILES) if dec == d and (dec, d) not in other]
    for dec, d in other:
        if dec == 'Models':
            out.append((f'CONSOLE.MODEL.{slug(d)}', 'console', f'{d} (model)', '', '', [(dec, d)]))
        elif (dec, d) in PILES:
            pile = os.path.join(J.SRC, dec, d)
            for p in sorted(os.listdir(pile)):
                if os.path.isdir(os.path.join(pile, p)):
                    out.append((f'CONSOLE.{slug(p)}', 'console', p, '', '', [(dec, f'{d}/{p}')]))
        else:
            out.append((f'CONSOLE.{slug(d)}', 'console', d, '', dec, [(dec, d)]))
    seen = {}
    for i, (repo, *rest) in enumerate(out):
        n = repo[:100]
        while n in seen:
            n = f'{repo[:96]}-{len(seen)}'
        seen[n] = 1
        out[i] = (n, *rest)
    return out


_SITE = None


def site_gate():
    """tools/pipeline/make_site.py, configured on the 2026 tree: its ban list (is_banned, PRIVATE_SRC) and scrub()."""
    global _SITE
    if _SITE is None:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'pipeline'))
        import make_site
        make_site.configure(os.path.join(TOP, '2026'))
        _SITE = make_site
    return _SITE


def published(dec, rel):
    """The file's archive path when the site's gate lets it be public, else None: rel is inside 2026/Consoles/<dec>/."""
    m = site_gate()
    key = '/'.join(('Consoles', dec, rel.replace(os.sep, '/')))
    if m.PRIVATE_SRC.search(key) or m.is_banned(key):
        return None
    return os.path.join(J.SRC, dec, rel)


def readme(title, kind, no, year, folders, files):
    what = f'Ward-Beck Systems job **{no}**' + (f', {J.yr(year)}' if year and year.isdigit() else '') if no else \
        f'Ward-Beck Systems {"console model" if title.endswith("(model)") else "project"}'
    lines = [f'# {title}', '', f'{what} ({kind}).', '',
             'In the archive: ' + ', '.join(f'[{dec}/{d}]({J.page(dec, d)})' for dec, d in folders), '',
             'Photos, scans, PDFs and drawings are here with their notes (`.md`: date, origin and the text read '
             'from each page).', '', f'## {len(files)} files', '']
    lines += [f'- [{f}]({quote(f)})' for f in files if not f.endswith('.md')][:2000]
    lines += ['', '---', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca) · archive by Anthony Peter Kuzub · '
              '[WBSps.ca](https://WBSps.ca)', '']
    return '\n'.join(lines)


def stage(p):
    repo, kind, title, no, year, folders = p
    dst = os.path.join(STAGE, repo)
    shutil.rmtree(dst, ignore_errors=True)
    kept, left = [], 0
    for dec, d in folders:
        src = os.path.join(J.SRC, dec, d)
        pre = '' if len(folders) == 1 else J.safe(os.path.basename(d))
        for rel in J.files_of(src):
            if os.path.basename(rel) == 'index.html':
                continue
            pub = published(dec, os.path.join(d, rel))
            if pub is None:
                left += 1
                continue
            out = os.path.join(dst, pre, rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if rel.endswith('.md'):
                with open(pub, encoding='utf-8', errors='replace') as f:
                    text = site_gate().scrub(f.read())      # logins and e-mail addresses removed
                with open(out, 'w', encoding='utf-8') as f:
                    f.write(text)
            else:
                try:
                    os.link(os.path.join(src, rel), out)
                except OSError:
                    shutil.copy2(os.path.join(src, rel), out)
            kept.append(os.path.relpath(out, dst))
    os.makedirs(dst, exist_ok=True)
    open(os.path.join(dst, 'README.md'), 'w', encoding='utf-8').write(readme(title, kind, no, year, folders, sorted(kept)))
    return dst, len(kept), left


def sh(*a, **k):
    return subprocess.run(a, text=True, capture_output=True, **k)


def index_dir(kind):
    """The family's index repo clone (CONSOLE/Console, INTERCOM/Intercom)."""
    return wbs_home.repo_dir(J.REPOS[kind][0])


def make_repo(repo, about, kind, path):
    """Create the GitHub repo if needed and clone it inside its index repo at path (or find its existing clone)."""
    if sh('gh', 'repo', 'view', f'{OWNER}/{repo}').returncode:
        wait = 180
        while True:     # GitHub limits repo creation ("too many repositories, too quickly"): back off, never give up
            r = sh('gh', 'repo', 'create', f'{OWNER}/{repo}', '--public', '--description', about[:300])
            if not r.returncode or not sh('gh', 'repo', 'view', f'{OWNER}/{repo}').returncode:
                break
            print(f'  create {repo} failed ({r.stderr.strip()[:90]}); waiting {wait // 60} min', flush=True)
            time.sleep(wait)     # a rolling window: probe every 3 min rather than back off for long
        time.sleep(20)
    known = wbs_home.repos(refresh=True).get(repo)
    clone = known or os.path.join(index_dir(kind), path)   # the index is the project's home
    if not os.path.isdir(os.path.join(clone, '.git')):
        os.makedirs(clone, exist_ok=True)
        sh('git', 'init', '-q', '-b', 'main', clone)
        sh('git', '-C', clone, 'remote', 'add', 'origin', f'https://github.com/{OWNER}/{repo}.git')
        r = sh('git', '-C', clone, 'fetch', '-q', '--filter=blob:none', 'origin')
        if not r.returncode and sh('git', '-C', clone, 'rev-parse', 'origin/main').returncode == 0:
            sh('git', '-C', clone, 'reset', '-q', 'origin/main')
            sh('git', '-C', clone, 'branch', '-u', 'origin/main')
    return clone


def load_state():
    try:
        state = json.load(open(STATE))
    except OSError:
        state = {}
    try:
        state.update(json.load(open(EXTRA)))
    except OSError:
        pass
    return state


def build(ps, dry):
    state = load_state()
    for p in ps:
        repo, kind, title, no, year, folders = p
        dst, n, left = stage(p)
        print(f'{repo}: {n} files ({left} not on the site, left out)', flush=True)
        if dry or not n:
            shutil.rmtree(dst, ignore_errors=True)
            continue
        clone = make_repo(repo, f'Ward-Beck Systems {kind} {"job " + no if no else "project"}: {title}', kind,
                          J.safe(title))
        r = subprocess.run([sys.executable, os.path.join(TOP, 'tools', 'distribute_to_repo.py'), dst, clone,
                            '--message', f'{title}: photos, scans, PDFs, drawings and their notes'])
        shutil.rmtree(dst, ignore_errors=True)
        if r.returncode:
            print(f'FAIL {repo}', flush=True)
            continue
        sha = sh('git', '-C', clone, 'rev-parse', 'HEAD').stdout.strip()
        state[repo] = dict(kind=kind, title=title, job=no, year=year, folders=[f'{a}/{b}' for a, b in folders],
                           files=n, sha=sha)
        json.dump(state, open(STATE, 'w'), indent=1, sort_keys=True)


def write_homes(dry=False):
    """_catalog/index_homes.js: {index folder: {project folder: repo}} for 404.html (a file too big for the site opens in
    its project's own repository on GitHub)."""
    homes = {}
    for kind, (name, *_rest) in J.REPOS.items():
        repo = index_dir(kind)
        homes[os.path.relpath(repo, wbs_home.HOME).replace(os.sep, '/')] = dict(sorted(wbs_home._submodule_paths(repo).items()))
    out = os.path.join(TOP, 'WBSps.ca', '_catalog', 'index_homes.js')
    text = ('// Made by tools/make_project_repos.py --index: the project repos homed in each index repo (folder -> repo).\n'
            'window.WBS_INDEX_HOMES = ' + json.dumps(homes, ensure_ascii=False, indent=0) + ';\n')
    if not dry:
        open(out, 'w', encoding='utf-8').write(text)
    print(f'{os.path.relpath(out, TOP)}: {sum(map(len, homes.values()))} projects')


def index(dry=False):
    """Console and Intercom: register every project (.gitmodules + gitlink = its clone's pushed HEAD), README + jobs.csv.
    Adds and updates only; never removes a project or a checkout."""
    state = load_state()
    for kind, (name, full, title, about) in J.REPOS.items():
        repo = index_dir(kind)
        listed = wbs_home._submodule_paths(repo)            # {path: repo name}
        where = {r: p for p, r in listed.items()}
        gm = os.path.join(repo, '.gitmodules')
        added = updated = 0
        for r, s in sorted(state.items()):
            if s['kind'] != kind or r in where:
                continue
            clone = wbs_home.repos(refresh=True).get(r)
            path = os.path.relpath(clone, repo) if clone and clone.startswith(repo + os.sep) else J.safe(s['title'])
            if not os.path.exists(os.path.join(repo, path, '.git')):
                print(f'  {r}: no clone at {name}/{path} (clone it there first); not registered')
                continue
            where[r] = path
            added += 1
            if not dry:
                sh('git', '-C', repo, 'config', '-f', gm, f'submodule.{path}.path', path)
                sh('git', '-C', repo, 'config', '-f', gm, f'submodule.{path}.url', f'https://github.com/{OWNER}/{r}.git')
        for r, path in sorted(where.items()):
            clone = os.path.join(repo, path)
            if not os.path.exists(os.path.join(clone, '.git')):
                continue
            head = sh('git', '-C', clone, 'rev-parse', 'HEAD').stdout.strip()
            if sh('git', '-C', clone, 'branch', '-r', '--contains', head).stdout.strip() == '':
                print(f'  {r}: HEAD {head[:7]} not pushed; gitlink left as it was')
                continue
            cur = sh('git', '-C', repo, 'ls-files', '-s', '--', path).stdout.split()
            if not cur or cur[1] != head:
                updated += 1
                if not dry:
                    sh('git', '-C', repo, 'update-index', '--add', '--cacheinfo', f'160000,{head},{path}')
        rows = []
        for r, path in where.items():
            s = state.get(r) or {}
            rows.append((r, path, s.get('job', ''), s.get('year', ''), s.get('title') or path, s.get('files', ''),
                         s.get('folders', [])))
        rows.sort(key=lambda x: (x[2] == '', x[2] or x[4]))
        print(f'{name}: {len(rows)} projects ({added} new, {updated} gitlinks to update)')
        if dry:
            continue
        with open(os.path.join(repo, 'jobs.csv'), 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['job', 'year', 'name', 'repo', 'folder', 'files', 'archive'])
            for r, path, job, year, t, files, folders in rows:
                w.writerow([job, year, t, f'{OWNER}/{r}', path, files, ';'.join(folders)])
        lines = [f'# {title}', '', about, '', 'Every project is its own repository, checked out here as a submodule in '
                 'its own folder: this repo is the one home of its projects (`git clone --recurse-submodules`, or clone '
                 'one project on its own). WBSps.ca references this index. Made by `tools/make_project_repos.py`; '
                 'every project is also in `jobs.csv`.', '',
                 f'## {len(rows)} projects', '', '| Job | Year | Project | Files |', '|---|---|---|---|']
        lines += [f"| {job or '—'} | {J.yr(year) if str(year).isdigit() else year} | "
                  f"[{t}](https://github.com/{OWNER}/{r}) | {files} |" for r, path, job, year, t, files, _ in rows]
        lines += ['', '---', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca) · archive by Anthony Peter Kuzub · '
                  '[WBSps.ca](https://WBSps.ca)', '']
        open(os.path.join(repo, 'README.md'), 'w', encoding='utf-8').write('\n'.join(lines))
        sh('git', '-C', repo, 'add', 'README.md', 'jobs.csv', '.gitmodules')
        if not sh('git', '-C', repo, 'diff', '--cached', '--quiet').returncode:
            print(name, 'nothing to commit')
            continue
        r = sh('git', '-C', repo, 'commit', '-q', '-m',
               f'{name}: the home of its {len(rows)} projects (each checked out here as a submodule)' + TRAILER)
        print(name, r.stdout.strip() or r.stderr.strip()[:200])
        print(name, sh('git', '-C', repo, 'push', '-q', 'origin', 'HEAD').stderr.strip()[:300] or 'pushed')
    write_homes(dry)


def main():
    ap = argparse.ArgumentParser(description='Every console and intercom project its own repository (GitHub).')
    ap.add_argument('--dry-run', action='store_true', help='stage and count only: no GitHub, no clone, no state written')
    ap.add_argument('--only', nargs='*', metavar='REPO', help='only these project repos (by name)')
    ap.add_argument('--index', action='store_true',
                    help='only register / refresh the projects in the Console and Intercom index repos')
    a = ap.parse_args()
    if a.index:
        return index(a.dry_run)
    ps = projects()
    if a.only:
        ps = [p for p in ps if p[0] in a.only]
    done = load_state()
    if not a.dry_run:
        ps = [p for p in ps if p[0] not in done]
    print(f'{len(ps)} projects', flush=True)
    build(ps, a.dry_run)
    if not a.dry_run and not a.only:
        index()


if __name__ == '__main__':
    main()
