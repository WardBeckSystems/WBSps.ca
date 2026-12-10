#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Build the published site: WBSps.ca and every public submodule at its recorded commit, small files only.

GitHub Pages cannot take the whole archive (the module repos alone are 36 GB; a Pages site is ~1-10 GB). So the site
holds the pages and every file up to --max-bytes (pages, notes, SVG, traced JSON, KiCad, small pictures). A larger
file stays in its repository, and 404.html sends a link to it on to the file on GitHub. No submodule is checked out:
each is fetched at its gitlink's commit with --filter=blob:limit (big blobs never download), and its small blobs are
written straight from git (cat-file --batch). A local clone that already holds the commit is read instead (no
network). The projects of an index repo (Console, Intercom) are read through it; other nested submodules, symlinks and LFS pointers are skipped, and so are DXF drawings and Rust build output
(OFF_SITE). Repos registered only for their device simulations publish SIMULATION/ alone (SITE_PART). The site's own
code (html, js, css) is never capped.

Reads:   WBSps.ca HEAD (git ls-tree), .gitmodules, each submodule at its gitlink (local clone or GitHub fetch)
Writes:  OUT/ (the site tree, plus OUT/.nojekyll); prints the file count and size of the build
Status:  active (runs in CI: .github/workflows/pages.yml, `_site --max-bytes 1000000 --jobs 16`)
Rerun:   yes; writes over files in OUT, never deletes from it (start from an empty OUT for a clean build)
Needs:   git; network for submodules with no local clone

Usage:
    python3 tools/pages_build.py --help
    python3 tools/pages_build.py OUT --dry-run              # count WBSps.ca's own files and list the submodules
    python3 tools/pages_build.py OUT [--max-bytes 2000000] [--jobs 8] [--only SUBMODULE-PATH ...]

Tutorial:
    1. Commit first: the build reads HEAD and the recorded gitlinks, not the working tree.
    2. To test one repo, build into a scratch folder (`--only WBSps.ca/Github.WardBeckSystems/Engineering`) with the
       CI's --max-bytes 1000000, and open the files it wrote.
    3. Read the last line: the site's size must stay under the 10 GB Pages limit (a 10.70 GB site was refused).
    4. Every "LEFT OUT" line is a submodule that could not be read (private, gone, commit not pushed): fix it, or
       its pages are missing from the site.
    5. CI runs it on every push to main; the Actions log shows the same lines.

Related: tools/public_links.py (imports SITE_PART), tools/audit_site.py, 404.html, .github/workflows/pages.yml
"""
import argparse
import os
import re
import shutil
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The repo folder served as the site root (user, 2026-12-06): WBSps.ca/index.html is https://…/WBSps.ca/index.html.
# Files of this repo outside it (tools/, docker/, …) are not published; a submodule outside it (the app repos at the
# repo root: XTM, Tap, …) keeps its repo path as its URL.
SITE_ROOT = 'WBSps.ca/'


def site_path(path):
    """Where a repo path is served: inside the site root, without the root's name."""
    return path[len(SITE_ROOT):] if path.startswith(SITE_ROOT) else path


INDEXES = ('Console', 'Intercom')   # index repos: the one home of their projects (tools/wbs_home.py INDEXES)
LFS = b'version https://git-lfs.github.com/spec/'
PAGE = re.compile(rb'\.(html?|js|css|webmanifest)$', re.I)   # the site's code: never capped (data and pictures are)
PAGE_LIMIT = 100_000_000   # GitHub's own file limit
# Not on the site (the 10 GB limit), opened from GitHub by 404.html: DXF drawings (3.6 GB, no viewer draws them) and
# Rust build output committed with the module plugins (SOFTWARE/plugin/target/, 0.9 GB).
OFF_SITE = re.compile(rb'(\.dxf$|(^|/)target/(release|debug)/)', re.I)
# Repos registered for their device simulations (2026-12-04): only SIMULATION/ goes on the site; every other file opens
# from GitHub through 404.html. In full they add 26k files and 1.5 GB (OPENGEAR, AMS and DEMUX4 alone 7 GB), and Pages
# then spent over deploy-pages' 10-minute maximum syncing files: the deploy failed.
SITE_PART = {n: ('SIMULATION/',) for n in (
    'PRODUCTS.32ME', 'PRODUCTS.AMA', 'PRODUCTS.AMS', 'PRODUCTS.AMX', 'PRODUCTS.AV', 'PRODUCTS.BITBUDDY', 'PRODUCTS.BigVU',
    'PRODUCTS.CUSTOM-SYSTEMS', 'PRODUCTS.DEMUX4', 'PRODUCTS.DMS', 'PRODUCTS.IMP', 'PRODUCTS.M400', 'PRODUCTS.MF8200',
    'PRODUCTS.MICRO', 'PRODUCTS.MLC', 'PRODUCTS.MP-8100', 'PRODUCTS.OBSOLETE', 'PRODUCTS.OPENGEAR', 'PRODUCTS.PPM',
    'PRODUCTS.QTP', 'PRODUCTS.QUBE', 'PRODUCTS.RLM', 'PRODUCTS.SERIALBOX', 'PRODUCTS.SLM', 'PRODUCTS.XTM4')}


def _own_pages():
    """Each SITE_PART repo's own pages go on the site too (2026-12-06): its root index.html and the device pages
    tools/device_pages_home.py moved in from PAGES/ (tools/device_pages_home.tsv), where PAGES/<DEVICE>.html redirects."""
    try:
        rows = [l.rstrip('\n').split('\t') for l in open(os.path.join(TOP, 'tools', 'device_pages_home.tsv'), encoding='utf-8')
                if l.strip() and not l.startswith('#')]
    except OSError:
        rows = []
    for name in SITE_PART:
        own = [r[1].split('/' + name + '/', 1)[1] for r in rows if len(r) > 2 and r[2] == name and '/' + name + '/' in r[1]]
        SITE_PART[name] = ('SIMULATION/', 'index.html', *sorted(own))


_own_pages()


def git(d, *a, inp=None):
    r = subprocess.run(['git', '-C', d, *a], capture_output=True, input=inp)
    if r.returncode:
        raise RuntimeError(f'git {" ".join(a)} in {d}: {r.stderr.decode(errors="replace").strip()}')
    return r.stdout


def small_blobs(repo, rev, limit):
    """[(path, sha, size)] of the files at rev no bigger than limit (gitlinks, symlinks and LFS pointers left out)."""
    out = []
    for line in git(repo, 'ls-tree', '-r', '-l', '-z', rev).split(b'\0'):
        if not line:
            continue
        meta, path = line.split(b'\t', 1)
        mode, kind, sha, size = meta.split()
        if kind != b'blob' or mode == b'120000' or size == b'-' or OFF_SITE.search(path):
            continue
        if int(size) > limit and not (PAGE.search(path) and int(size) <= PAGE_LIMIT):   # the site's own pages always go
            continue
        out.append((path.decode(), sha.decode(), int(size)))
    return out


def write_blobs(repo, blobs, dest):
    """Write blobs (cat-file --batch: one process for the whole repo)."""
    if not blobs:
        return 0, 0
    proc = subprocess.Popen(['git', '-C', repo, 'cat-file', '--batch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def feed():   # in its own thread: written all at once it deadlocks when cat-file's output pipe fills
        proc.stdin.write(''.join(f'{sha}\n' for _, sha, _ in blobs).encode())
        proc.stdin.close()
    threading.Thread(target=feed, daemon=True).start()
    n = total = 0
    for path, sha, size in blobs:
        head = proc.stdout.readline().split()
        if len(head) < 3 or head[1] == b'missing':
            continue
        data = proc.stdout.read(int(head[2]))
        proc.stdout.read(1)
        if data.startswith(LFS):
            continue
        p = os.path.join(dest, path)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as fh:
            fh.write(data)
        n += 1
        total += size
    proc.wait()
    return n, total


def _gitmodules_urls(text):
    """{path: url} from .gitmodules text."""
    return {p.strip(): u.strip() for p, u in re.findall(r'^\s*path\s*=\s*(.*)\n\s*url\s*=\s*(.*)$', text, re.M)}


def _gitlinks(repo, rev):
    """{path: sha} of the gitlinks in repo at rev."""
    out = {}
    for line in git(repo, 'ls-tree', '-r', '-z', rev).split(b'\0'):
        if line.startswith(b'160000'):
            meta, path = line.split(b'\t', 1)
            out[path.decode()] = meta.split()[2].decode()
    return out


def index_projects(path, url, sha, work):
    """The projects an index repo (Console, Intercom: wbs_home.INDEXES) holds at sha, as [(path, url, sha)] with paths
    inside the index folder: the index is their one home, so WBSps.ca reaches them through it."""
    local = os.path.join(TOP, path)
    if os.path.exists(os.path.join(local, '.git')):
        src = local
    else:   # CI: no clones; fetch the index's tree only (no blobs but .gitmodules is read by cat-file on demand)
        src = os.path.join(work, 'index_' + re.sub(r'[^A-Za-z0-9._-]', '_', path))
        os.makedirs(src, exist_ok=True)
        git(src, 'init', '-q')
        git(src, 'fetch', '-q', '--depth', '1', url, sha)
    urls = _gitmodules_urls(git(src, 'show', f'{sha}:.gitmodules').decode('utf-8', 'replace'))
    return [(f'{path}/{p}', urls[p], s) for p, s in sorted(_gitlinks(src, sha).items()) if p in urls]


def submodules(work=None):
    """[(path, url, sha)] for every gitlink of HEAD that .gitmodules names, and every project of an index repo
    (Console, Intercom) at its gitlink, inside the index's folder."""
    urls = _gitmodules_urls(open(os.path.join(TOP, '.gitmodules')).read())
    out = []
    for path, sha in _gitlinks(TOP, 'HEAD').items():
        if path not in urls:
            continue
        out.append((path, urls[path], sha))
        if os.path.basename(path) in INDEXES:
            try:
                out += index_projects(path, urls[path], sha, work or tempfile.gettempdir())
            except Exception as e:   # an index that cannot be read: its projects are left out, reported
                print(f'LEFT OUT the projects of {path}: {str(e)[:200]}')
    return out


def fetch_one(sub, out, limit, work):
    path, url, sha = sub
    d = os.path.join(work, re.sub(r'[^A-Za-z0-9._-]', '_', path))
    try:
        if os.path.isdir(os.path.join(TOP, path, '.git')) or os.path.isfile(os.path.join(TOP, path, '.git')):
            src = os.path.join(TOP, path)   # a local clone has the commit: no network
            git(src, 'cat-file', '-e', sha + '^{commit}')
        else:
            os.makedirs(d, exist_ok=True)
            git(d, 'init', '-q')
            git(d, 'fetch', '-q', '--depth', '1', f'--filter=blob:limit={limit}', url, sha)
            src = d
        blobs = small_blobs(src, sha, limit)
        part = SITE_PART.get(os.path.basename(path))
        if part:
            blobs = [b for b in blobs if b[0].startswith(part)]
        n, total = write_blobs(src, blobs, os.path.join(out, site_path(path)))
        return path, n, total, None
    except Exception as e:   # a submodule that cannot be read is left out, the rest still publishes
        return path, 0, 0, str(e)[:200]
    finally:
        shutil.rmtree(d, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                 epilog='CI: python3 tools/pages_build.py _site --max-bytes 1000000 --jobs 16')
    ap.add_argument('out', help='folder to write the site into (created when missing)')
    ap.add_argument('--max-bytes', type=int, default=2_000_000, help='largest data file published (default 2000000)')
    ap.add_argument('--jobs', type=int, default=8, help='submodules fetched at once (default 8)')
    ap.add_argument('--only', action='append', default=[], metavar='SUBMODULE-PATH',
                    help='testing: only the submodules whose path starts with this (repeatable)')
    ap.add_argument('--dry-run', action='store_true', help='count and list; fetch and write nothing')
    a = ap.parse_args()
    out = os.path.abspath(a.out)
    limit, jobs = a.max_bytes, a.jobs
    blobs = [(site_path(b[0]),) + b[1:] for b in small_blobs(TOP, 'HEAD', limit) if b[0].startswith(SITE_ROOT)]
    work_root = tempfile.mkdtemp(prefix='pages_build_')
    subs = submodules(work_root)
    if a.only:
        subs = [x for x in subs if any(x[0].startswith(o) for o in a.only)]
    if a.dry_run:
        print(f'WBSps.ca: {len(blobs)} files, {sum(b[2] for b in blobs) / 1e6:.0f} MB (LFS pointers not yet left out)')
        for path, url, sha in subs:
            print(f'  {sha[:9]} {path}  {url}')
        print(f'{len(subs)} submodules would be read into {out} (dry run: nothing written)')
        shutil.rmtree(work_root, ignore_errors=True)
        return
    os.makedirs(out, exist_ok=True)
    n, total = write_blobs(TOP, blobs, out)
    print(f'WBSps.ca: {n} files, {total / 1e6:.0f} MB')
    open(os.path.join(out, '.nojekyll'), 'w').close()
    with tempfile.TemporaryDirectory() as work, ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(lambda s: fetch_one(s, out, limit, work), subs))
    files = sum(r[1] for r in results) + n
    size = sum(r[2] for r in results) + total
    for path, _, _, err in results:
        if err:
            print(f'LEFT OUT {path}: {err}')
    shutil.rmtree(work_root, ignore_errors=True)
    print(f'{len(subs)} submodules; site: {files} files, {size / 1e9:.2f} GB (files over {limit / 1e6:.1f} MB stay in their repos)')


if __name__ == '__main__':
    main()
