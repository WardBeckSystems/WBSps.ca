#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Empty the DOCUMENTS repo: every file moved into the repo it is about (user, 2026-12-06: "i want it emptied and all
the shmooo inside dispersed to the repo of meningfulness").

A file goes, with its note (.md) and its tracings ("<name> (traced).dxf/.json"), to the first of:
  sub-assembly   a drawing number 14-nnn-tt-sss or "SA14-nnn" in its name     -> SUBASSEMBLY.SA14-nnn
  job            a job number (YY### / YY####, as in 94022-01-002) in its name -> CONSOLE.<job>… / INTERCOM.<job>…
  module         "Mnnn" or a module drawing number nnn-tt-sss in its name      -> MODULES.<CAT>.Mnnn…
  console model  a model (L1202A, R1400, ST3642 …) in its name                 -> CONSOLE.MODEL.<model>
  its note       the same, read from the note's "job number" line and summary (scans named 2021-3-16-23-40-9.jpg)
  its folder     _catalog/documents_routes.tsv (members' photos, ads, papers, unidentified drawings …)
A job with no repo yet gets one (CONSOLE.<job>-<client> or INTERCOM.<job>-<client>, the client from
2026/timelines/data/jobs.csv, intercom when its drawings say IFB / matrix / MicroCOM …): made locally here and queued
in tools/repo_queue.json for tools/create_repos.py. In a MODULES / SUBASSEMBLY repo a file goes into its kind folder
(tools/module_layout.py kind_of), its note into OCR/. A note's relative wiki links are made absolute (the site).
The DOCUMENTS folder pages (index.html, made by the old site build) go to the Trash (tools/trash_log.csv).
Most of DOCUMENTS was copies: a file already in a public repo byte for byte, or the same original (its note's
SHA-256) as another version there, is not moved again. Its group (file, note, tracings) is removed from DOCUMENTS
(git history keeps it) and its old path points at the copy. When the DOCUMENTS version is the bigger picture (more
pixels), it replaces the repo's copy under the repo's name first (highest resolution wins).

Reads:   the DOCUMENTS clone (git ls-files), _catalog/documents_routes.tsv, 2026/timelines/data/jobs.csv, the repo
         clones (tools/wbs_home.py)
Writes:  the files moved into the clones, committed (explicit paths) and pushed, in commits under 1.5 GB; new job
         clones + tools/repo_queue.json entries; _catalog/documents_dispersed.tsv (old path -> repo, path);
         _catalog/moved/ (viewer: DOCUMENTS/<old path> -> the clone path); the site's github.com/…/DOCUMENTS links
Status:  one-off (2026-12-06)
Rerun:   yes; what has left DOCUMENTS is not seen again. --dry-run writes the plan only
Needs:   git, gh (WardBeckSystems), gio (Trash); tools/wbs_home.py, tools/module_layout.py
Usage:
    python3 tools/disperse_documents.py --help
    python3 tools/disperse_documents.py --dry-run      # plan: counts per repo, $TMP/documents_plan.tsv
    python3 tools/disperse_documents.py                # move, commit, push; queue new repos
    python3 tools/create_repos.py                      # then: create and push the new job repos
Tutorial:
    1. Run --dry-run and read the counts per repo and the plan file. A wrong home: add or fix a line in
       _catalog/documents_routes.tsv (folder -> repo).
    2. Run it. Then tools/create_repos.py for the new job repos, and tools/make_project_repos.py --index.
    3. Commit the site's changed pages, _catalog/moved/ and _catalog/documents_dispersed.tsv (explicit paths).
Related: tools/distribute_to_repo.py, tools/relink_media.py, tools/module_layout.py, tools/create_repos.py
"""
import argparse
import collections
import csv
import datetime
import filecmp
import json
import os
import re
import subprocess
import sys
from urllib.parse import quote, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import wbs_home  # noqa: E402
import module_layout  # noqa: E402

SITE = 'https://wardbecksystems.github.io/WBSps.ca/'
ROUTES = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'documents_routes.tsv')
DISPERSED = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'documents_dispersed.tsv')
JOBS = os.path.join(ROOT, '2026', 'timelines', 'data', 'jobs.csv')
QUEUE = os.path.join(HERE, 'repo_queue.json')
TRASH_LOG = os.path.join(HERE, 'trash_log.csv')
CHUNK = 1500 * 1024 * 1024
ICOM = re.compile(r'INTERCOM|MICRO ?COM|MINI ?COM|\bIFB\b|COMMUNICA ?TIONS?|CROSSPOINT|TALKBACK|MATRIX|PARTY ?LINE|'
                  r'BELT ?PACK|KEY ?PANEL', re.I)
CONS = re.compile(r'CONSOLE|MIXER|FADER|RENAISS|\bR\d{3,4}\b|MONITOR|PROGRAM|TURRET|PREAMP|HEADPHONE', re.I)


def sh(*a, cwd=None, check=True):
    r = subprocess.run(a, cwd=cwd, text=True, capture_output=True)
    if check and r.returncode:
        raise SystemExit(f'{" ".join(a[:4])}: {r.stderr.strip()[:300]}')
    return r.stdout


class Repos:
    def __init__(self):
        self.all = wbs_home.repos()
        self.jobs, self.mods, self.sas, self.models = collections.defaultdict(list), collections.defaultdict(list), {}, {}
        for n in self.all:
            p = n.split('.')
            if p[0] in ('CONSOLE', 'INTERCOM') and len(p) > 1:
                m = re.match(r'(\d{6})(-|$)', p[1])
                if m:
                    self.jobs[m.group(1)].append(n)
                if p[1] == 'MODEL' and len(p) > 2:
                    self.models[p[2]] = n
            if p[0] == 'MODULES' and len(p) > 2:
                m = re.match(r'M(\d{3,4})([A-Z0-9]*)', p[2])
                if m:
                    self.mods[m.group(1)].append((m.group(2), n))
            if p[0] == 'SUBASSEMBLY':
                m = re.match(r'SA14-(\d{3})', p[1])
                if m:
                    self.sas.setdefault(m.group(1), n)
        self.job_names = {}
        for r in csv.DictReader(open(JOBS, encoding='utf-8')):
            name = (r.get('name') or '').strip()
            name = name if re.search(r'[A-Za-z]{2}', name) else ''   # some rows hold a drawing number, not a client
            if name or pad(r['job']) not in self.job_names:
                self.job_names[pad(r['job'])] = name, r.get('year', '')
        self.new = {}   # job -> new repo name

    def job(self, j):
        c = self.jobs.get(j)
        return sorted(c, key=len)[0] if c else None

    def mod(self, num, suf=''):
        c = self.mods.get(num, [])
        for test in (lambda s: s == suf, lambda s: bool(suf) and s.startswith(suf), lambda s: s == ''):
            hit = [n for s, n in c if test(s)]
            if hit:
                return sorted(hit, key=len)[0]
        return c[0][1] if len(c) == 1 else None


def pad(j):
    j = j.strip()
    return j if len(j) == 6 else j[:2] + '0' + j[2:] if len(j) == 5 else j


def by_name(R, n):
    """(repo, why) from a file name or a note's summary, or (None, 'job <j>') for a known job with no repo yet."""
    m = re.search(r'(?<![\dA-Z])(?:[A-D] ?)?14-(\d{3})-0\d-\d{3}', n) or re.search(r'\bSA ?14-(\d{3})', n)
    if m and m.group(1) in R.sas:
        return R.sas[m.group(1)], 'SA14-' + m.group(1)
    for m in re.finditer(r'(?<![\d-])(?:[A-D] ?)?(\d{5,6})(?=-0?\d{1,2}-\d{3}(?!\d)| -| \(|$)', n):
        j = pad(m.group(1))
        if R.job(j):
            return R.job(j), 'job ' + j
        if j in R.job_names and re.match(r'[6-9]\d', j):
            return None, 'job ' + j
    m = re.search(r'\bM(\d{3,4})([A-Z]*)\b', n)
    if m and R.mod(m.group(1), m.group(2)):
        return R.mod(m.group(1), m.group(2)), 'M' + m.group(1) + m.group(2)
    m = re.search(r'(?<![\d-])(?:[A-D] ?)?(\d{3})-0\d-\d{3}(?!\d)', n)
    if m and R.mod(m.group(1)):
        return R.mod(m.group(1)), 'M' + m.group(1)
    for k, v in R.models.items():
        if re.search(r'(?<![A-Z0-9])' + re.escape(k) + r'(?![A-Z0-9])', n, re.I):
            return v, 'model ' + k
    return None


SKIP_TOP = ('DOCUMENTS', 'WBSps.ca', '_stage', '_audit', '.git')   # not homes: this repo, the site clone, scratch


def copies_index(R):
    """{size: [paths]} of every file in the public clones, and {original SHA-256: [note paths]}."""
    private = set(sh('gh', 'repo', 'list', 'WardBeckSystems', '-L', '2000', '--visibility', 'private', '--json', 'name',
                     '-q', '.[].name').split())
    bysize, bysha = collections.defaultdict(list), collections.defaultdict(list)
    for repo, d in R.all.items():
        if repo in private or repo == 'DOCUMENTS' or os.path.relpath(d, wbs_home.HOME).split(os.sep)[0] in SKIP_TOP:
            continue
        for top, dirs, files in os.walk(d):
            dirs[:] = [x for x in dirs if x != '.git' and not os.path.exists(os.path.join(top, x, '.git'))]
            for f in files:
                p = os.path.join(top, f)
                if f.endswith('.md'):
                    m = re.search(r'SHA-256:\*\* `([0-9a-f]{64})', open(p, encoding='utf-8', errors='replace').read(4000))
                    if m:
                        bysha[m.group(1)].append(p)
                elif not os.path.islink(p):
                    bysize[os.path.getsize(p)].append(p)
    return bysize, bysha


def same_bytes(a, b):
    try:
        return filecmp.cmp(a, b, shallow=False)
    except OSError:
        return False


def pixels(p):
    try:
        from PIL import Image
        with Image.open(p) as im:
            return im.size[0] * im.size[1]
    except Exception:
        return 0


def copy_of(D, fs, bysize, bysha):
    """('same', path) / ('better', path) (DOCUMENTS' is bigger: it replaces path) / ('older', path) or None."""
    media = [f for f in fs if not f.endswith('.md') and '(traced)' not in f] or [f for f in fs if not f.endswith('.md')]
    for f in media:
        src = os.path.join(D, f)
        for x in bysize.get(os.path.getsize(src), []):
            if same_bytes(src, x):
                return 'same', x
    note = next((f for f in fs if f.endswith('.md')), None)
    if note and media:
        m = re.search(r'SHA-256:\*\* `([0-9a-f]{64})', open(os.path.join(D, note), encoding='utf-8', errors='replace').read())
        for n in bysha.get(m.group(1), []) if m else []:
            d, base = os.path.split(n)
            for c in (os.path.join(d, base[:-3]), os.path.join(os.path.dirname(d), '*', base[:-3])):
                hits = [c] if os.path.exists(c) else __import__('glob').glob(c.replace('[', '[[]'))
                for x in hits:
                    if os.path.splitext(x)[1].lower() == os.path.splitext(media[0])[1].lower():
                        mine, theirs = pixels(os.path.join(D, media[0])), pixels(x)
                        return ('better' if mine > theirs > 0 else 'older'), x
    return None


def group_key(name):
    k = name[:-3] if name.endswith('.md') else name
    k = re.sub(r' \(traced\)\.\w+$', '', k)
    return re.sub(r'\.\w{1,5}$', '', k)


def load_routes():
    out = []
    for ln in open(ROUTES, encoding='utf-8'):
        if ln.strip() and not ln.startswith('#'):
            a, b = ln.rstrip('\n').split('\t')
            out.append((a.strip(), b.strip()))
    return sorted(out, key=lambda x: -len(x[0]))


def plan(D, R, routes):
    files = [f for f in sh('git', 'ls-files', '-z', cwd=D).split('\0') if f and os.path.exists(os.path.join(D, f))]
    groups = collections.defaultdict(list)
    for f in files:
        if '/' not in f:
            continue   # README.md, .gitignore, index.html: the repo's own
        groups[(os.path.dirname(f), group_key(os.path.basename(f)))].append(f)
    rows, trash, gfs = [], [], {}
    for (d, _), fs in sorted(groups.items()):
        fs.sort(key=lambda f: (f.endswith('.md'), '(traced)' in f))
        if all(os.path.basename(f) == 'index.html' for f in fs):
            trash += fs
            continue
        fs = [f for f in fs if os.path.basename(f) != 'index.html']
        names = [os.path.basename(f) for f in fs]
        hit = None
        for n in names:
            hit = by_name(R, n)
            if hit:
                break
        if not hit:
            note = next((open(os.path.join(D, f), encoding='utf-8', errors='replace').read() for f in fs
                         if f.endswith('.md')), '')
            m = re.search(r'job number (\d{5,6})', note)
            if m and (R.job(pad(m.group(1))) or pad(m.group(1)) in R.job_names):
                j = pad(m.group(1))
                hit = (R.job(j), 'job ' + j + ' (note)')
            elif note:
                hit = by_name(R, note.split('## Text recovered')[0].split('## Full text')[0])
                hit = hit and (hit[0], hit[1] + ' (note)')
        sub = ''
        if hit and hit[0] is None:
            hit = (new_job_repo(R, hit[1].split()[1], D, fs), hit[1] + ' (new repo)')
        if not hit:
            for pre, tgt in routes:
                if d == pre or d.startswith(pre + '/'):
                    repo, _, sub = tgt.partition('/')
                    rest = d[len(pre):].strip('/')
                    sub = '/'.join(x for x in (sub, rest) if x)
                    hit = (repo, 'folder ' + pre)
                    break
        if not hit:
            raise SystemExit(f'no home for {d}/{names[0]}: add its folder to {ROUTES}')
        repo = hit[0]
        kinds = repo.startswith(('MODULES.', 'SUBASSEMBLY.'))
        main = next((n for n in names if not n.endswith('.md')), names[0])
        for f in fs:
            n = os.path.basename(f)
            if kinds:
                folder = 'OCR' if n.endswith('.md') else module_layout.kind_of(n, siblings=names) or ''
            else:
                folder = sub
            rows.append((f, repo, os.path.join(folder, n) if folder else n, hit[1], main))
        gfs[main_of(d, main)] = fs
    return rows, trash, gfs


def _clone_of(x):
    x = os.path.abspath(x)
    best = max((d for d in wbs_home.repos().values() if x.startswith(d + os.sep)), key=len)
    return best


def repo_name(x):
    d = _clone_of(x)
    return next(n for n, v in wbs_home.repos().items() if v == d)


def repo_path(x):
    return os.path.relpath(os.path.abspath(x), _clone_of(x))


def main_of(d, main):
    return os.path.join(d, main)


def new_job_repo(R, j, D, fs):
    if j in R.new:
        return R.new[j]
    name, _ = R.job_names.get(j, ('', ''))
    text = name + ' ' + ' '.join(os.path.basename(f) for f in fs)
    kind = 'INTERCOM' if len(ICOM.findall(text)) > len(CONS.findall(text)) else 'CONSOLE'
    slug = re.sub(r'-{2,}', '-', re.sub(r'[^A-Za-z0-9._-]+', '-', name.upper())).strip('-.')
    R.new[j] = f'{kind}.{j}' + (f'-{slug}' if slug else '')
    return R.new[j]


def fix_note(path):
    """A note's relative links to the site's wiki pages, made absolute (the note has moved)."""
    s = open(path, encoding='utf-8', errors='replace').read()
    t = re.sub(r'\]\((?:\.\./)+(PAGES/[^)]+?)\.md\)', lambda m: f']({SITE}{m.group(1)}.html)', s)
    if t != s:
        open(path, 'w', encoding='utf-8').write(t)


def commit_push(clone, paths, msg):
    """Commit these paths (only these) in chunks under 1.5 GB, pushing after each."""
    chunk, size, n = [], 0, 0
    def flush():
        nonlocal chunk, size, n
        if not chunk:
            return
        lst = os.path.join(clone, '.git', 'disperse_paths.txt')
        open(lst, 'w', encoding='utf-8').write('\n'.join(chunk) + '\n')
        sh('git', 'add', '--pathspec-from-file=' + lst, cwd=clone)
        sh('git', 'commit', '-q', '-m', msg + (f' (part {n + 1})' if n or size >= CHUNK else ''),
           '--pathspec-from-file=' + lst, cwd=clone)
        os.remove(lst)
        branch = sh('git', 'symbolic-ref', '--short', 'HEAD', cwd=clone).strip()
        if sh('git', 'remote', cwd=clone).strip():
            sh('git', 'push', '-q', 'origin', 'HEAD:' + branch, cwd=clone)
        chunk, size, n = [], 0, n + 1
    for p in paths:
        s = os.path.getsize(os.path.join(clone, p)) if os.path.exists(os.path.join(clone, p)) else 0
        if size + s > CHUNK:
            flush()
        chunk.append(p)
        size += s
    flush()


def init_repo(R, repo, j):
    clone = os.path.join(wbs_home.HOME, wbs_home.nest(repo))
    if not os.path.isdir(os.path.join(clone, '.git')):
        os.makedirs(clone, exist_ok=True)
        sh('git', 'init', '-q', '-b', 'main', clone)
        name, year = R.job_names.get(j, ('', ''))
        kind = 'intercom' if repo.startswith('INTERCOM.') else 'console'
        open(os.path.join(clone, 'README.md'), 'w', encoding='utf-8').write(
            f'# {repo}\n\nWard-Beck Systems job **{j}**' + (f', {year}|{int(year) - 1967}' if year.isdigit() else '') +
            f' ({kind})' + (f': {name}' if name else '') + '.\n\nThe drawings of this job, each with its note (`.md`: '
            'date, origin and the text read from it).\n\n---\n© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca) · '
            '[WBSps.ca](https://WBSps.ca)\n')
        open(os.path.join(clone, '.gitignore'), 'w').write('Thumbs.db\n.DS_Store\ndesktop.ini\n')
        sh('git', 'add', 'README.md', '.gitignore', cwd=clone)
        sh('git', 'commit', '-q', '-m', 'Job ' + j, cwd=clone)
    return clone


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='write the plan and the counts only')
    ap.add_argument('--plan', default=os.path.join(os.environ.get('TMPDIR', '/tmp'), 'documents_plan.tsv'))
    a = ap.parse_args()
    D = wbs_home.repo_dir('DOCUMENTS')
    R = Repos()
    rows, trash, gfs = plan(D, R, load_routes())
    print('indexing the public clones for copies ...', flush=True)
    bysize, bysha = copies_index(R)
    copies = {}   # group main -> (how, path)
    for g, fs in gfs.items():
        c = copy_of(D, fs, bysize, bysha)
        if c:
            copies[g] = c
    hows = collections.Counter(h for h, _ in copies.values())
    print(f'{len(copies)} of {len(gfs)} groups are already in a repo: {dict(hows)}')
    dup_rows = [r for r in rows if os.path.join(os.path.dirname(r[0]), r[4]) in copies]
    rows = [r for r in rows if os.path.join(os.path.dirname(r[0]), r[4]) not in copies]
    with open(a.plan, 'w', encoding='utf-8') as fh:
        for r in rows:
            fh.write('\t'.join(r) + '\n')
        for f, *_ in dup_rows:
            how, x = copies[os.path.join(os.path.dirname(f), _[3])]
            fh.write(f'{f}\t{repo_name(x)}\t{repo_path(x)}\tcopy ({how})\t-\n')
    per = collections.Counter(r[1] for r in rows if not r[0].endswith('.md'))
    print(f'{len(rows)} files ({sum(per.values())} without notes) to {len(per)} repos, {len(R.new)} of them new; '
          f'{len(trash)} folder pages to the Trash; plan in {a.plan}')
    for repo, c in per.most_common():
        print(f'  {c:5}  {repo}')
    clashes = []
    for f, repo, path, *_ in rows:
        dst = os.path.join(wbs_home.repo_dir(repo) or '', path) if repo not in R.new.values() else ''
        if dst and os.path.exists(dst) and not filecmp.cmp(dst, os.path.join(D, f), shallow=False):
            clashes.append((f, repo, path))
    print(f'{len(clashes)} clashes (another file of the same name already there)')
    for c in clashes[:20]:
        print('  ', *c)
    if a.dry_run or clashes:
        return
    # copies: the better picture replaces the repo's, then the group leaves DOCUMENTS
    moved = collections.defaultdict(list)
    removed = []
    for g, (how, x) in sorted(copies.items()):
        fs = gfs[g]
        if how == 'better':
            media = next(f for f in fs if not f.endswith('.md') and '(traced)' not in f)
            os.replace(os.path.join(D, media), x)
            moved[repo_name(x)].append(repo_path(x))
        for f in fs:
            if os.path.exists(os.path.join(D, f)):
                os.remove(os.path.join(D, f))
            removed.append(f)
    # move

    for f, repo, path, *_ in rows:
        clone = init_repo(R, repo, next(j for j, r in R.new.items() if r == repo)) if repo in R.new.values() \
            else wbs_home.repo_dir(repo)
        dst = os.path.join(clone, path)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        if os.path.exists(dst):
            os.remove(os.path.join(D, f))   # the same file is there already
        else:
            os.rename(os.path.join(D, f), dst)
            if dst.endswith('.md'):
                fix_note(dst)
            moved[repo].append(path)
    with open(DISPERSED, 'w', encoding='utf-8') as fh:
        fh.write('# DOCUMENTS (emptied 2026-12-06 by tools/disperse_documents.py): old path -> repo, path, why\n')
        for f, repo, path, why, _ in rows:
            fh.write(f'{f}\t{repo}\t{path}\t{why}\n')
        for f, *_ in dup_rows:
            how, x = copies[os.path.join(os.path.dirname(f), _[3])]
            fh.write(f'{f}\t{repo_name(x)}\t{repo_path(x)}\tcopy ({how}): removed\n')
    # the old folder pages: Trash
    with open(TRASH_LOG, 'a', encoding='utf-8', newline='') as fh:
        w = csv.writer(fh)
        for f in trash:
            p = os.path.join(D, f)
            if os.path.exists(p):
                sh('gio', 'trash', p)
                w.writerow([datetime.date.today().isoformat(), os.path.relpath(p, ROOT),
                            'DOCUMENTS folder page (old site build); its files dispersed to their repos', ''])
    # commit + push the existing repos; queue the new ones
    for repo, paths in sorted(moved.items()):
        clone = wbs_home.repo_dir(repo) if repo not in R.new.values() else os.path.join(wbs_home.HOME, wbs_home.nest(repo))
        print(f'commit {repo}: {len(paths)} files', flush=True)
        commit_push(clone, paths, f'From the DOCUMENTS repo: {len(paths)} files that belong here, with their notes')
    if R.new:
        q = json.load(open(QUEUE)) if os.path.exists(QUEUE) else []
        have = {e['name'] for e in q}
        for j, repo in sorted(R.new.items()):
            if repo not in have:
                name, year = R.job_names.get(j, ('', ''))
                q.append({'name': repo, 'path': os.path.relpath(os.path.join(wbs_home.HOME, wbs_home.nest(repo)), ROOT),
                          'visibility': 'public',
                          'description': f'Ward-Beck Systems job {j}' + (f' ({year})' if year else '') +
                                         (f': {name}' if name else '')})
        json.dump(q, open(QUEUE, 'w'), indent=1)
        print(f'{len(R.new)} new job repos queued: run tools/create_repos.py')
    # the viewer's map: DOCUMENTS/<old path> (and any old path that pointed into DOCUMENTS) -> the clone path
    sys.path.insert(0, HERE)
    from relink_media import fnv, MOVED
    new_of = {}
    for f, repo, path, *_ in rows:
        clone = wbs_home.repo_dir(repo, refresh=False) if repo not in R.new.values() else \
            os.path.join(wbs_home.HOME, wbs_home.nest(repo))
        new_of[f] = os.path.relpath(os.path.join(clone, path), ROOT)
    for f, *_ in dup_rows:
        how, x = copies[os.path.join(os.path.dirname(f), _[3])]
        new_of[f] = os.path.relpath(os.path.abspath(x), ROOT) if not f.endswith('.md') else ''
    new_of = {k: v for k, v in new_of.items() if v}
    docs_rel = os.path.relpath(D, ROOT) + '/'
    shards = collections.defaultdict(dict)
    for fn in os.listdir(MOVED):
        if fn.endswith('.json'):
            shards[fn[:-5]] = json.load(open(os.path.join(MOVED, fn), encoding='utf-8'))
    for k, v in shards.items():
        for old, new in list(v.items()):
            if new.startswith(docs_rel) and new[len(docs_rel):] in new_of:
                v[old] = new_of[new[len(docs_rel):]]
    for f, new in new_of.items():
        if not f.endswith('.md'):
            shards[fnv('DOCUMENTS/' + f)[0]]['DOCUMENTS/' + f] = new
    for k, v in shards.items():
        json.dump(dict(sorted(v.items())), open(os.path.join(MOVED, k + '.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, separators=(',', ':'))
    # the site's links to github.com/WardBeckSystems/DOCUMENTS/blob/main/<path>
    repo_of = {f: (repo, path) for f, repo, path, *_ in rows}
    for f, *_ in dup_rows:
        how, x = copies[os.path.join(os.path.dirname(f), _[3])]
        repo_of.setdefault(f, (repo_name(x), repo_path(x)))
    pat = re.compile(r'github\.com/WardBeckSystems/DOCUMENTS/(?:blob|tree|raw)/main/([^"\'\s)<>#?]+)')
    changed = 0
    for page in sh('git', 'ls-files', '*.html', '*.md', cwd=ROOT).splitlines():
        p = os.path.join(ROOT, page)
        if not os.path.exists(p):
            continue
        s = open(p, encoding='utf-8', errors='replace').read()
        if 'WardBeckSystems/DOCUMENTS/' not in s:
            continue
        def sub(m):
            hit = repo_of.get(unquote(m.group(1)))
            return f'github.com/WardBeckSystems/{hit[0]}/blob/main/{quote(hit[1])}' if hit else m.group(0)
        t = pat.sub(sub, s)
        if t != s:
            open(p, 'w', encoding='utf-8').write(t)
            changed += 1
    print(f'site: {changed} pages relinked; _catalog/moved/ and {os.path.relpath(DISPERSED, ROOT)} written')


if __name__ == '__main__':
    main()
