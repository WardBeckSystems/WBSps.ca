#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Where each WardBeckSystems repository lives in the official local copy, WBSps.ca/Github.WardBeckSystems.

Every tool that needs a clone asks here instead of building the path by hand. It scans the home folder (three levels
down) for folders holding .git, and knows the nesting rule (user, 2026-11-28): a family of ten or more repos sharing the
part of the name before the first dot gets a folder of that name, and inside it a group of ten or more sharing the next
part gets one too. The repo's own folder keeps its full GitHub name:

    MODULES/AMPLIFIERS/MODULES.AMPLIFIERS.M124-Line-Amplifier     (MODULES: 349; MODULES.AMPLIFIERS: 62)
    MODULES/MODULES.COMPUTERS.M5200-…                             (MODULES.COMPUTERS: 5, under ten)
    CONSOLE/MODEL/CONSOLE.MODEL.L1202A                            CONSOLE/CONSOLE.730050
    SUBASSEMBLY/SUBASSEMBLY.SA14-293      INTERCOM/INTERCOM.…     PRODUCTS/PRODUCTS.PODS
    CONSOLE/Console, INTERCOM/Intercom    a family's index repo goes in its family's folder (Console and CONSOLE would
                                          clash where case does not count: macOS, Windows)
    Engineering, PHOTOS, Premote.WBSps.ca …  everything else at the top

Reads:   the folders under WBSps.ca/Github.WardBeckSystems (only names and .git markers; scanned on first use, cached)
Writes:  nothing
Status:  library (imported by most tools: symbol_synth, sim_home, verify_repos, sort_rd_drive, nest_home, pinout_build,
         relink_media, distribute_to_repo, make_project_repos, audit_images, …)
Rerun:   safe; repos(refresh=True) rescans after clones move
Needs:   standard library only

Usage:
    python3 -c "import sys; sys.path.insert(0, 'tools'); import wbs_home; print(wbs_home.repo_dir('Engineering'))"

    from wbs_home import HOME, repo_dir, nest, repos
    HOME                                                -> WBSps.ca/Github.WardBeckSystems (absolute)
    repos()                                             -> {repo name: absolute folder} of every clone
    repo_dir('MODULES.AMPLIFIERS.M124-Line-Amplifier')  -> its folder (absolute), wherever it is now
    nest(name)                                          -> where a repo of that name belongs (relative to HOME)
    rel(name)                                           -> its path from the WBSps.ca root (WBSps.ca/Github.WardBeckSystems/…)
    families()                                          -> the family folders (MODULES, CONSOLE, …)
    path_re()                                           -> regex: group 1 the repo, group 2 the path in it

Tutorial:
    1. In a tool in tools/: put tools/ on sys.path (sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))))
       and `import wbs_home`. Never join HOME and a repo name yourself: the clone may sit in a family folder.
    2. For a repo not cloned yet, repo_dir() returns where it belongs (nest), so a tool can clone or git init there.
    3. After tools/nest_home.py re-files clones in the same run, call repos(refresh=True).
    4. To read a repo name out of a stored path or link, use path_re().match(...) instead of splitting on '/'.

Related: tools/nest_home.py, tools/modules_home.py, tools/module_layout.py, tools/sim_home.py
"""
import os, re
from collections import Counter

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(TOP, 'WBSps.ca')   # the folder GitHub Pages serves as the site root (user, 2026-12-06)
HOME = os.path.join(SITE, 'Github.WardBeckSystems')
REPEAT = 10
_index = None
_homes = {}
# a family's index repo: the one home of the family's project repos (user, 2026-12-06: "the index repositories
# are the home for the submodules"); WBSps.ca registers only the index
INDEXES = {'Console': 'CONSOLE', 'Intercom': 'INTERCOM'}


def _origin(p):
    """The repo name from a checkout's origin URL (reads .git/config directly: fast), or None."""
    g = os.path.join(p, '.git')
    if os.path.isfile(g):   # a gitfile: "gitdir: <path>"
        try:
            d = open(g).read().split('gitdir:', 1)[1].strip()
        except (OSError, IndexError):
            return None
        g = d if os.path.isabs(d) else os.path.normpath(os.path.join(p, d))
    try:
        cfg = open(os.path.join(g, 'config')).read()
    except OSError:
        return None
    m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', cfg)
    return re.sub(r'\.git$', '', m.group(1).rstrip('/')).rsplit('/', 1)[-1].rsplit(':', 1)[-1] if m else None


def _submodule_paths(repo):
    """{path: repo name} that an index repo's .gitmodules lists."""
    try:
        text = open(os.path.join(repo, '.gitmodules'), encoding='utf-8').read()
    except OSError:
        return {}
    out = {}
    for block in re.split(r'^\[submodule ', text, flags=re.M)[1:]:
        path = re.search(r'^\s*path\s*=\s*(.+?)\s*$', block, re.M)
        url = re.search(r'^\s*url\s*=\s*(\S+)', block, re.M)
        if path and url:
            out[path.group(1)] = re.sub(r'\.git$', '', url.group(1).rstrip('/')).rsplit('/', 1)[-1]
    return out


def _scan():
    """{repo name: absolute folder} of every clone under HOME, up to three levels down, and every project checked out
    inside a family's index repo (CONSOLE/Console/<job folder>, INTERCOM/Intercom/<job folder>). Also fills _homes:
    {repo name: folder} for every repo an index lists, checked out or not (where it belongs)."""
    out = {}
    _homes.clear()
    def walk(d, depth):
        try:
            names = sorted(os.listdir(d))
        except OSError:
            return
        for n in names:
            p = os.path.join(d, n)
            if n.startswith('.') or not os.path.isdir(p) or os.path.islink(p):
                continue
            if os.path.exists(os.path.join(p, '.git')):
                out.setdefault(_origin(p) or n, p)
                if n in INDEXES:   # an index repo: the home of its family's projects
                    for sp, name in _submodule_paths(p).items():
                        q = os.path.join(p, sp)
                        _homes.setdefault(name, q)
                        if os.path.exists(os.path.join(q, '.git')):
                            out.setdefault(name, q)
            elif depth < 3:
                walk(p, depth + 1)
    walk(HOME, 1)
    return out


def repos(refresh=False):
    """{repo name: absolute folder} of every clone (cached; refresh=True rescans)."""
    global _index
    if _index is None or refresh:
        _index = _scan()
    return _index


def repo_dir(name, refresh=False):
    """The folder of the repo called name (absolute); where it belongs (nest) when it is not cloned yet."""
    d = repos(refresh).get(name) or _homes.get(name)
    return d or os.path.join(HOME, nest(name))


def nest(name, names=None):
    """Where a repo called name belongs, relative to HOME (names: every repo name; default: the clones present)."""
    if names is None and name in (repos() and _homes):
        return os.path.relpath(_homes[name], HOME)
    names = list(names if names is not None else repos())
    if name not in names:
        names.append(name)
    fam = Counter(n.split('.')[0] for n in names if '.' in n)
    parts = name.split('.')
    if '.' not in name:   # a family's index repo (Console, Intercom) goes in its family's folder
        f = next((k for k, v in fam.items() if v >= REPEAT and k.lower() == name.lower()), None)
        return f'{f}/{name}' if f else name
    idx = next((i for i, f in INDEXES.items() if f == parts[0]), None)
    if idx and os.path.isdir(os.path.join(HOME, f'{parts[0]}/{idx}')):
        return f'{parts[0]}/{idx}/{name}'   # a new project: inside its family's index (its maker picks the path)
    if fam[parts[0]] < REPEAT:
        return name
    sub = Counter(n.split('.')[1] for n in names if n.split('.')[0] == parts[0] and n.count('.') >= 2)
    if len(parts) >= 3 and sub[parts[1]] >= REPEAT:
        return f'{parts[0]}/{parts[1]}/{name}'
    return f'{parts[0]}/{name}'


def rel(name):
    """The repo's path from the WBSps.ca root, as the site and .gitmodules write it: WBSps.ca/Github.WardBeckSystems/…"""
    return os.path.relpath(repo_dir(name), TOP).replace(os.sep, '/')


def url(name):
    """The repo's path from the site root, as pages link it: Github.WardBeckSystems/…"""
    return os.path.relpath(repo_dir(name), SITE).replace(os.sep, '/')


def families(names=None):
    """The family folders (the names before the first dot repeated ten or more times)."""
    names = list(names if names is not None else repos())
    fam = Counter(n.split('.')[0] for n in names if '.' in n)
    return sorted(k for k, v in fam.items() if v >= REPEAT)


class _PathRx:
    """path_re(): .search / .match on a path holding 'Github.WardBeckSystems/<clone>/<rest>'. Group 1 is the repo name
    (from the clone's GitHub URL, so a project inside an index folder reads as its own repo), group 2 the path in it."""
    class _M:
        def __init__(self, repo, rest, start):
            self._g, self._start = (None, repo, rest), start
        def group(self, i=0):
            return self._g[i] if i else f'Github.WardBeckSystems/{self._g[2]}'
        def groups(self):
            return self._g[1:]
        def start(self, i=0):
            return self._start

    def __init__(self):
        rels = {os.path.relpath(p, HOME).replace(os.sep, '/'): n for n, p in repos().items()}
        rels.update({os.path.relpath(p, HOME).replace(os.sep, '/'): n for n, p in _homes.items()})
        self._rels = sorted(rels.items(), key=lambda kv: -len(kv[0]))   # longest first: a project before its index

    def _find(self, text, anchored):
        key = 'Github.WardBeckSystems/'
        i = text.find(key)
        if i < 0 or (anchored and i):
            return None
        tail = text[i + len(key):]
        for rel, name in self._rels:
            if tail.startswith(rel + '/'):
                return self._M(name, tail[len(rel) + 1:], i)
        return None

    def search(self, text):
        return self._find(text, False)

    def match(self, text):
        return self._find(text, True)


def path_re(fams=None):
    """A matcher for code that reads paths: .search / .match give group(1) the repo and group(2) the path in it, for
    clones in family folders (MODULES/<CAT>/…) and projects inside an index repo (CONSOLE/Console/<job folder>/…).
    (fams is ignored; kept for old callers.)"""
    return _PathRx()
