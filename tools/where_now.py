#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Where does a 2026 path live now: the answer for every file and folder the pipeline database still names by its
old place in the 2026/ working tree.

The timeline database (tools/pipeline/wbs_timeline.db) and the wiki generator think in 2026 paths: Modules/<CAT>/<M>/…,
Products/<SERIES>/<model>/…, Consoles/<decade>/<job folder>/…, Engineering/…, DOCUMENTS/…, PHOTOS/…, ADVERTISEMENTS/….
Those files have since moved into the WardBeckSystems repos (clones in WBSps.ca/Github.WardBeckSystems). where() answers
with the path below the site root (WBSps.ca/), as pages link it, trying in order:

  site       the path is still at the site root (_previews/, siumulation-plugins/, PAGES/ …)
  moved      _catalog/moved/*.json (tools/relink_media.py, tools/disperse_documents.py: old path -> repo path)
  dispersed  _catalog/engineering_dispersed.tsv (Engineering/…), _catalog/documents_dispersed.tsv (DOCUMENTS/…)
  module     Modules/<CAT>/<M>/<rest> -> the module's repo, whatever category its repo name has now
  console    Consoles/<decade>/<job folder>/… -> its CONSOLE.* / INTERCOM.* repo (tools/project_repos.json);
             Consoles/Models/<model>/… -> CONSOLE.MODEL.<model>
  product    Products/<SERIES>/<model>/… -> the PRODUCTS.* repo with a <model> folder
  repo       PHOTOS/…, ADVERTISEMENTS/…, DOCUMENTS/… -> the repo of that name
then, inside the repo found: the path as it was, the [DWG …] renames (tools/dwg_renames.tsv), the old repo homes
(tools/index_home_moves.tsv), and last the same file name anywhere in that repo (only when it is the one file of that
name there). A path found nowhere gives None: nothing is guessed across repos.

published() and public_url() say how a page reaches a repo path: on the site (a registered public submodule, a file of
at most 1 MB, inside a simulation repo's SIMULATION/), else on GitHub (raw for a picture, blob for a link, tree for a
folder; nothing for a private repo).

Reads:   WBSps.ca/_catalog/moved/*.json, _catalog/engineering_dispersed.tsv, _catalog/documents_dispersed.tsv,
         tools/project_repos.json, tools/index_home_moves.tsv, tools/dwg_renames.tsv, the clones (tools/wbs_home.py),
         the gitlinks of WBSps.ca, Console and Intercom (git ls-files -s), tools/pages_build.py SITE_PART
Writes:  nothing
Status:  library (tools/pipeline/make_wiki.py flink(), make_html.py); its command line answers paths
Rerun:   safe; read-only (everything is read on first use and cached)
Needs:   git; standard library only

Usage:
    python3 tools/where_now.py --help
    python3 tools/where_now.py "Modules/AMPLIFIERS/M124/PHOTOS/1968 - M124 - IMG_0183.jpg"   # where it lives now, and why
    python3 tools/where_now.py --db                 # how many of the database's files are found, by rule
    from where_now import where; where('Consoles/1980-1989/880851 - …/x.jpg')   # 'Github.WardBeckSystems/…' or None

Tutorial:
    1. A page generator that still reads 2026 paths from the database calls where(path) for each link and links the
       answer from the site root (PAGES/ pages: '../' + answer). None means the file is in no repo: say so, don't guess.
    2. Run --db after files move (a dispersal, a rename, a new repo): the "none" count is what pages would lose.
    3. A new kind of move: write its map (old path -> repo, path) where the mover ran, and add it to the rules here,
       rather than teaching a generator a special case.

Related: tools/wbs_home.py, tools/relink_media.py, tools/public_links.py, tools/pipeline/make_wiki.py,
         tools/pipeline/make_html.py, tools/disperse_engineering.py, tools/disperse_documents.py
"""
import argparse
import csv
import glob
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import wbs_home  # noqa: E402

TOP = wbs_home.TOP          # the WBSps.ca repo
SITE = wbs_home.SITE        # the site root (WBSps.ca/WBSps.ca)
HOME_URL = os.path.relpath(wbs_home.HOME, SITE).replace(os.sep, '/')   # Github.WardBeckSystems
MAX = 1_000_000             # the Pages build's --max-bytes (.github/workflows/pages.yml)
OWNER = 'WardBeckSystems'
PRIVATE = {'Engineering', 'ENGINEERING.RD-APK', 'ENGINEERING.RD-H-Drive', 'RECOVERY.WBSPS-Documents',
           'RECOVERY.WBSPS-Website-History', 'RECOVERY.WBSPS-RAW-Photos', 'RECOVERY.WBSPS-Not-Uploaded',
           'RECOVERY.APK-Archives', 'CONSOLES.UNPUBLISHED', 'Microcom', '50-year-plan', 'Public_Page',
           'Ward-Beck-Pro-Tools', 'WBSps.ca-Site-building-tools'}   # gh repo list WardBeckSystems, 2026-12-06
MODULE_NAME = re.compile(r'^MODULES\.([A-Z0-9-]+)\.(R?[A-Z]*\d+[A-Z0-9]*?)(?:-.+)?$')
_c = {}   # caches


def _slug(s):
    return re.sub(r'[^A-Za-z0-9]+', '-', s).strip('-')


def _site_rel(p):
    """'WBSps.ca/Github.WardBeckSystems/…' (a repo path) -> 'Github.WardBeckSystems/…' (a site path)."""
    return p[len('WBSps.ca/'):] if p.startswith('WBSps.ca/') else p


def _exists(site_path):
    """A file at the site root, or a folder holding at least one file (an emptied folder left behind is not a home)."""
    if not site_path:
        return False
    full = os.path.join(SITE, site_path)
    if os.path.isdir(full):
        return any(files for _, _, files in os.walk(full))
    return os.path.exists(full)


def _moved():
    if 'moved' not in _c:
        m = {}
        for f in sorted(glob.glob(os.path.join(SITE, '_catalog', 'moved', '*.json'))):
            with open(f, encoding='utf-8') as fh:
                for k, v in json.load(fh).items():
                    m[k.removeprefix('2026/')] = _site_rel(v)
        _c['moved'] = m
    return _c['moved']


def _tsv_map(name, prefix=''):
    """_catalog/<name>: old path -> (repo, path in it), comment lines skipped."""
    out = {}
    try:
        with open(os.path.join(SITE, '_catalog', name), encoding='utf-8') as fh:
            for row in csv.reader(fh, delimiter='\t', quoting=csv.QUOTE_NONE):
                if len(row) >= 3 and row[0] and not row[0].startswith('#') and row[1]:
                    out[prefix + row[0]] = (row[1], row[2])
    except OSError:
        pass
    return out


def _dispersed():
    if 'disp' not in _c:
        d = _tsv_map('engineering_dispersed.tsv')
        d.update(_tsv_map('documents_dispersed.tsv', 'DOCUMENTS/'))
        _c['disp'] = d
    return _c['disp']


def _repo_url(name):
    """The site path of a repo's clone ('.' for the site repo itself)."""
    if name == 'WBSps.ca':
        return ''
    return wbs_home.url(name)


def _join(base, rest):
    return f'{base}/{rest}' if base and rest else (base or rest)


def _projects():
    """Consoles/<decade>/<job folder> -> repo (tools/project_repos.json), longest first."""
    if 'proj' not in _c:
        try:
            with open(os.path.join(HERE, 'project_repos.json'), encoding='utf-8') as fh:
                pr = json.load(fh)
        except (OSError, ValueError):
            pr = {}
        pairs = [('Consoles/' + f, name) for name, v in pr.items() for f in v.get('folders', [])]
        _c['proj'] = sorted(pairs, key=lambda kv: -len(kv[0]))
    return _c['proj']


def _modules():
    """module code -> repo name, from the clones' names (MODULES.<CAT>.<M>[-Function])."""
    if 'mods' not in _c:
        out = {}
        for n in wbs_home.repos():
            m = MODULE_NAME.match(n)
            if m:
                out.setdefault(m.group(2), n)
        _c['mods'] = out
    return _c['mods']


def module_repo(code):
    """The repo of a module code (M124 -> MODULES.AMPLIFIERS.M124-Line-Amplifier), or None."""
    return _modules().get(code)


def module_category(code):
    """The category a module's repo name gives it now (MODULES.<CAT>.<M>…), or None."""
    r = module_repo(code)
    return MODULE_NAME.match(r).group(1) if r else None


def _product_dirs():
    """model folder name -> PRODUCTS.* repo (its top-level folders)."""
    if 'prod' not in _c:
        out = {}
        for n, d in sorted(wbs_home.repos().items()):
            if n.startswith('PRODUCTS.'):
                for e in sorted(os.listdir(d)):
                    if not e.startswith('.') and os.path.isdir(os.path.join(d, e)):
                        out.setdefault(e, n)
        _c['prod'] = out
    return _c['prod']


def _dwg():
    """(repo, old path in it) -> new path in it (tools/dwg_renames.tsv: the [DWG …] names)."""
    if 'dwg' not in _c:
        out = {}
        try:
            with open(os.path.join(HERE, 'dwg_renames.tsv'), encoding='utf-8') as fh:
                for row in csv.reader(fh, delimiter='\t', quoting=csv.QUOTE_NONE):
                    if len(row) >= 4 and row[0] == 'rename' and '/' in row[2]:
                        repo, rest = row[2].split('/', 1)
                        out[(repo, rest)] = _join(os.path.dirname(rest), row[3])
        except OSError:
            pass
        _c['dwg'] = out
        names = defaultdict(set)   # old file name -> new file names (for files that moved again since the rename)
        for (repo, rest), new in out.items():
            names[os.path.basename(rest)].add(os.path.basename(new))
        _c['dwg_names'] = {k: next(iter(v)) for k, v in names.items() if len(v) == 1}
    return _c['dwg']


def _home_moves():
    """old repo home -> new (tools/index_home_moves.tsv), as site paths, longest first."""
    if 'hm' not in _c:
        out = []
        try:
            with open(os.path.join(HERE, 'index_home_moves.tsv'), encoding='utf-8') as fh:
                for row in csv.reader(fh, delimiter='\t', quoting=csv.QUOTE_NONE):
                    if len(row) >= 2 and row[0].startswith('WBSps.ca/'):
                        out.append((_site_rel(row[0]), _site_rel(row[1])))
        except OSError:
            pass
        _c['hm'] = sorted(out, key=lambda kv: -len(kv[0]))
    return _c['hm']


def _names(repo):
    """file name -> [site paths] in a repo's clone (walked once)."""
    key = ('names', repo)
    if key not in _c:
        out = defaultdict(list)
        base = wbs_home.repo_dir(repo)
        for root, dirs, files in os.walk(base):
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ('node_modules', 'target')]
            for f in files:
                out[f].append(os.path.relpath(os.path.join(root, f), SITE).replace(os.sep, '/'))
        _c[key] = out
    return _c[key]


def _in_repo(repo, rest):
    """The site path of rest inside repo, through its renames; None when it is not there."""
    base = _repo_url(repo)
    p = _join(base, rest)
    if _exists(p):
        return p
    if rest.lower().endswith('.psd') and _exists(p[:-4] + '.jpg'):   # PSDs were made JPEGs (tools/psd_to_jpg.py)
        return p[:-4] + '.jpg'
    new = _dwg().get((repo, rest))
    if new and _exists(_join(base, new)):
        return _join(base, new)
    if rest and not rest.endswith('/'):
        name = os.path.basename(rest)
        _dwg()
        renamed = _c['dwg_names'].get(name)
        hits = _names(repo).get(name, []) or (_names(repo).get(name[:-4] + '.jpg', []) if name.lower().endswith('.psd') else []) \
            or (_names(repo).get(renamed, []) if renamed else [])
        if len(hits) == 1:
            return hits[0]
        num = re.search(r'(?<![\d-])(\d{2,6}-\d{2}-\d{3})(?![\d-])', name)
        if num:   # the same drawing number, the same kind of file, once in the repo (renamed from its title block)
            ext = os.path.splitext(name)[1].lower()
            same = [h for n, hs in _names(repo).items() if num.group(1) in n and n.lower().endswith(ext)
                    and not n.endswith(('.md', '.json')) for h in hs]
            if len(same) == 1:
                return same[0]
        dated = [h for n, hs in _names(repo).items() if re.fullmatch(r'(?:\d{4}|19xx) - (?:\S+ - )?' + re.escape(name), n) for h in hs]
        if len(dated) == 1:   # dated and coded since: "M450B - P03 - TOC.jpg" -> "1979 - M450B - P03 - TOC.jpg"
            return dated[0]
    return None


def _rehome(p):
    """A repo path written before an index repo took its projects in (tools/index_home_moves.tsv)."""
    for old, new in _home_moves():
        if p == old or p.startswith(old + '/'):
            return new + p[len(old):]
    return p


def _same_kind(a, b):
    """A move that is not into a build folder or onto a hidden file: the moved map holds a few bad pairs (empty files
    matched by their hash to a .cargo-lock under a plugin's target/)."""
    return not re.search(r'/(target|node_modules|\.git)/', b) and not os.path.basename(b.rstrip('/')).startswith('.')


def where_why(path):
    """(site path or None, the rule that found it). path: a 2026 path (with or without '2026/'), a folder with or
    without its trailing '/', or a repo path already (WBSps.ca/Github.WardBeckSystems/… or Github.WardBeckSystems/…)."""
    p = path.replace(os.sep, '/').strip()
    folder = p.endswith('/')
    p = p.strip('/').removeprefix('2026/')
    if p.startswith(('WBSps.ca/', HOME_URL + '/')):
        q = _rehome(_site_rel(p))
        return (q if _exists(q) else None), 'repo path'
    if _exists(p) and not p.startswith(('Modules/', 'Products/', 'Consoles/', '../')):   # 2026's link farms are not the site
        return p, 'site'
    mv = _moved().get(p)
    if mv and _same_kind(p, mv):
        mv = _rehome(mv)
        if _exists(mv):
            return mv, 'moved'
    dp = _dispersed().get(p)
    if dp:
        q = _in_repo(dp[0], dp[1])
        if q:
            return q, 'dispersed'
    parts = p.split('/')
    repo = rest = None
    if parts[0] == 'Modules' and len(parts) >= 3:
        repo, rest = module_repo(parts[2]), '/'.join(parts[3:])
        why = 'module'
    elif parts[0] == 'Consoles' and len(parts) >= 3 and parts[1] == 'Models':
        repo, rest, why = 'CONSOLE.MODEL.' + _slug(parts[2]), '/'.join(parts[3:]), 'console model'
        if repo not in wbs_home.repos():
            repo = None
    elif parts[0] == 'Consoles':
        for f, name in _projects():
            if p == f or p.startswith(f + '/'):
                repo, rest, why = name, p[len(f) + 1:], 'console'
                break
    elif parts[0] == 'Products' and len(parts) >= 3:
        repo, rest, why = _product_dirs().get(parts[2]), '/'.join(parts[2:]), 'product'
    elif parts[0] in ('PHOTOS', 'ADVERTISEMENTS', 'DOCUMENTS', 'timelines'):
        repo, rest, why = parts[0], '/'.join(parts[1:]), 'repo'
    if repo:
        q = _in_repo(repo, rest)
        if q:
            return q + ('/' if folder and not q.endswith('/') else ''), why
    if parts[0] == 'Consoles' and len(parts) >= 3 and not folder:   # a loose file of a decade folder: the one file of
        for idx in wbs_home.INDEXES:                                 # its name in the console / intercom index trees
            q = _in_repo(idx, '/' + parts[-1])
            if q:
                return q, 'console index'
    return None, 'none'


def _same_bytes():
    """2026 path -> the other 2026 paths of the same file (SHA-256, tools/pipeline/wbs_timeline.db)."""
    if 'sha' not in _c:
        import sqlite3
        by_sha, of = defaultdict(list), {}
        try:
            con = sqlite3.connect(f'file:{os.path.join(HERE, "pipeline", "wbs_timeline.db")}?mode=ro', uri=True)
            for d, h in con.execute('SELECT dest, sha256 FROM files'):
                if h:
                    by_sha[h].append(d)
                    of[d] = h
        except sqlite3.Error:
            pass
        _c['sha'] = (of, by_sha)
    return _c['sha']


def where_or_copy(path):
    """where(path), else where a copy of the same bytes (another 2026 path with its SHA-256) lives now: a picture
    filed twice whose first copy was cleared as a duplicate (tools/apply_audit.py)."""
    q = where(path)
    if q:
        return q
    of, by_sha = _same_bytes()
    for other in by_sha.get(of.get(path.removeprefix('2026/')), []):
        q = where(other) if other != path else None
        if q:
            return q
    return None


def where_folder(path):
    """where() for a folder, else the folder its files went to: the deepest folder holding all of its files the database
    knows (two or more, every one found by where()), inside one repo (a job folder taken into its index)."""
    q = where(path.rstrip('/') + '/')
    if q:
        return q
    d = path.strip('/').removeprefix('2026/') + '/'
    of, _ = _same_bytes()
    found = [where(f) for f in of if f.startswith(d)]
    if len(found) < 2 or None in found:   # only when every file of it is found (one stray file is not a home)
        return None
    homes = {os.path.dirname(h) for h in found}
    common = os.path.commonpath(sorted(homes)).replace(os.sep, '/')
    r = repo_of(common + '/x')
    return common + '/' if r and r[0] not in wbs_home.INDEXES and _exists(common) else None


def where(path):
    """The site path (below WBSps.ca/, as pages link it) where a 2026 path lives now, or None."""
    return where_why(path)[0]


# ---- how a page reaches a site path ---------------------------------------------------------------------------------
def _gitlinks():
    """Registered submodules (site paths): WBSps.ca's and those inside the index repos (Console, Intercom)."""
    if 'links' not in _c:
        out = set()
        def ls(repo_dir, prefix):
            r = subprocess.run(['git', '-C', repo_dir, 'ls-files', '-s'], capture_output=True, text=True).stdout
            return {prefix + l.split('\t', 1)[1] for l in r.splitlines() if l.startswith('160000 ')}
        out |= {_site_rel(x) for x in ls(TOP, '')}
        for idx in wbs_home.INDEXES:
            d = wbs_home.repo_dir(idx)
            if os.path.isdir(d):
                rel = os.path.relpath(d, SITE).replace(os.sep, '/')
                out |= ls(d, rel + '/')
        _c['links'] = out
    return _c['links']


def _site_part():
    if 'part' not in _c:
        try:
            import pages_build
            _c['part'] = pages_build.SITE_PART
        except ImportError:
            _c['part'] = {}
    return _c['part']


def repo_of(site_path):
    """(repo name, its clone's site path, the path inside it) for a path under Github.WardBeckSystems/, else None."""
    if not site_path.endswith('/') and os.path.isdir(os.path.join(SITE, site_path)):
        site_path += '/'   # a folder: a project's own folder is its repo, not its index's
    m = wbs_home.path_re().match(site_path)
    if not m:
        return None
    repo, rest = m.group(1), m.group(2)
    base = site_path[:len(site_path) - len(rest)].rstrip('/') if rest else site_path.rstrip('/')
    return repo, base, rest


def published(site_path, any_size=False):
    """True when the site itself serves this path (Pages build: registered public submodules, files ≤ 1 MB). any_size:
    a bigger file counts too (a link to it works: 404.html forwards it to its repo; a picture shown on a page does not)."""
    r = repo_of(site_path)
    if not r:
        return _exists(site_path)
    repo, base, rest = r
    if repo in PRIVATE or base not in _gitlinks():
        return False
    part = _site_part().get(repo)
    if part and not rest.startswith(part):
        return False
    full = os.path.join(SITE, site_path)
    return os.path.isdir(full) or (os.path.isfile(full) and (any_size or os.path.getsize(full) <= MAX))


def _branch(base):
    d = os.path.join(SITE, base)
    key = ('br', base)
    if key not in _c:
        r = subprocess.run(['git', '-C', d, 'rev-parse', '--abbrev-ref', 'HEAD'], capture_output=True, text=True)
        _c[key] = (r.stdout.strip() if r.returncode == 0 else '') or 'main'
    return _c[key]


SAFE = "/%:@&=+$,;!*~()'"


def github_url(site_path, embed=False):
    """The file (raw for a picture: embed=True; blob for a link) or folder (tree) on GitHub; None for a private repo or
    a path outside the repos."""
    r = repo_of(site_path)
    if not r or r[0] in PRIVATE:
        return None
    repo, base, rest = r
    br = _branch(base)
    rest_q = quote(rest.rstrip('/'), safe=SAFE)
    if not rest.rstrip('/'):
        return f'https://github.com/{OWNER}/{repo}'
    if os.path.isdir(os.path.join(SITE, site_path)):
        return f'https://github.com/{OWNER}/{repo}/tree/{br}/{rest_q}'
    if embed:
        return f'https://raw.githubusercontent.com/{OWNER}/{repo}/{br}/{rest_q}'
    return f'https://github.com/{OWNER}/{repo}/blob/{br}/{rest_q}'


def _db_report():
    import sqlite3
    db = os.path.join(HERE, 'pipeline', 'wbs_timeline.db')
    con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    by, miss = Counter(), Counter()
    for (d,) in con.execute('SELECT dest FROM files'):
        q, why = where_why(d)
        if q is None and where_or_copy(d):
            q, why = 'copy', 'same bytes'
        by[why] += 1
        if q is None:
            miss['/'.join(d.split('/')[:2])] += 1
    print('database files by rule:', ', '.join(f'{v} {k}' for k, v in by.most_common()))
    if miss:
        print('not found, by folder:')
        for k, v in miss.most_common(20):
            print(f'  {v:6}  {k}')


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('paths', nargs='*', help='2026 paths (or old repo paths) to look up')
    ap.add_argument('--db', action='store_true', help="count the database's files found, by rule, and the folders not found")
    ap.add_argument('--dry-run', action='store_true', help='(read-only anyway) the same as without it')
    a = ap.parse_args()
    if a.db:
        _db_report()
    for p in a.paths:
        q, why = where_why(p)
        print(f'{p}\n  -> {q or "(not found)"}  [{why}]' + (f'  published: {published(q)}' if q else ''))
    if not a.db and not a.paths:
        ap.print_help()


if __name__ == '__main__':
    main()
