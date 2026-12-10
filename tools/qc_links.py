#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""QC test for links: every link in the given HTML / Markdown pages leads somewhere real, or the test fails.

Generic: works on any static site or docs tree, not only WBSps.ca. Each page's links (href, src, srcset, Markdown
[text](url) and ![alt](url)) are resolved on disk against the page's folder, or against the site root for links that
start with "/" or with one of the site's own URLs (--site). A link fails when its target is missing, exists only in
another letter case (static hosts such as GitHub Pages are case-sensitive), or is on disk but not published (git
ignores or does not track it). A #fragment that names no id/name on the target page is a warning (--strict: a fail).
External links are skipped unless --external, which asks each host politely (HEAD, paced per host, one retry on 429).

Reads:   the pages given (files or folders), or the pages git sees changed (--changed / --since); git ls-files for
         what is published; the network only with --external
Writes:  nothing, unless --json FILE (every finding); prints a summary and each failure
Status:  active
Rerun:   safe: read-only
Needs:   standard library only; git for --changed / --since / the unpublished check (skipped outside a git repo)

Usage:
    python3 tools/qc_links.py --help
    python3 tools/qc_links.py --changed                         # pages changed in the working tree (the quick gate)
    python3 tools/qc_links.py --since origin/main               # pages changed since a commit (before a push)
    python3 tools/qc_links.py index.html PAGES/                 # given pages / folders
    python3 tools/qc_links.py PAGES/ --site https://wardbecksystems.github.io/WBSps.ca/ --site https://wbsps.ca/
    python3 tools/qc_links.py docs/ --root docs --external --json /tmp/links.json

Tutorial:
    1. After writing or moving pages, run it on what changed: `--changed` (or `--since origin/main` before pushing).
       Exit status 0 = every link resolves; 1 = failures (listed: page → link → why); 2 = bad arguments.
    2. Fix each failure at its source (the tool that wrote the page, or the data), regenerate, run again.
    3. Before a big push, run it on whole folders; add --external for a polite sample of outside links.
    4. For WBSps.ca the full audit (front doors, Pages build, live crawl) is tools/audit_site.py; this is the fast,
       local gate it can't be.
    5. In a hook or CI: `python3 tools/qc_links.py --since origin/main || exit 1`.

Related: tools/audit_site.py, tools/public_links.py, tools/relink_media.py
"""
import argparse
import html.parser
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict
from urllib.parse import unquote, urlsplit

PAGE_EXT = ('.html', '.htm', '.md')
MD_LINK = re.compile(r'!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)')
SKIP_SCHEMES = ('mailto:', 'tel:', 'javascript:', 'data:', 'blob:', 'about:')


class Links(html.parser.HTMLParser):
    """Collect a page's link targets and its own ids / names (for #fragments)."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.urls, self.ids = [], set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for k in ('id', 'name'):
            if a.get(k):
                self.ids.add(a[k])
        for k in ('href', 'src', 'poster', 'data'):
            if a.get(k) and not (tag == 'a' and k == 'data'):
                self.urls.append(a[k])
        if a.get('srcset'):
            self.urls += [p.strip().split()[0] for p in a['srcset'].split(',') if p.strip()]


def git(root, *args):
    r = subprocess.run(['git', '-C', root, *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def parse_page(path):
    text = open(path, encoding='utf-8', errors='replace').read()
    if path.endswith('.md'):
        ids = {re.sub(r'[^\w\- ]', '', h.strip().lower()).replace(' ', '-') for h in re.findall(r'^#+\s+(.+)$', text, re.M)}
        p = Links()
        p.feed(text)   # raw HTML inside Markdown
        return [u for u in MD_LINK.findall(text)] + p.urls, ids | p.ids
    p = Links()
    p.feed(text)
    return p.urls, p.ids


class Checker:
    def __init__(self, root, sites, strict):
        self.root, self.sites, self.strict = root, [s.rstrip('/') + '/' for s in sites], strict
        tracked = git(root, 'ls-files', '-z')
        self.tracked = set(tracked.split('\0')) if tracked is not None else None
        self.ids_cache, self.dir_cache, self.repo_cache = {}, {}, {}

    def page_ids(self, path):
        if path not in self.ids_cache:
            self.ids_cache[path] = parse_page(path)[1] if os.path.isfile(path) else set()
        return self.ids_cache[path]

    def case_ok(self, path):
        """True when every part of the path exists in exactly this case."""
        rel = os.path.relpath(path, self.root)
        cur = self.root
        for part in rel.split(os.sep):
            if part in ('.', ''):
                continue
            if part == '..':
                cur = os.path.dirname(cur)
                continue
            names = self.dir_cache.get(cur)
            if names is None:
                try:
                    names = self.dir_cache[cur] = set(os.listdir(cur))
                except OSError:
                    return False
            if part not in names:
                return False
            cur = os.path.join(cur, part)
        return True

    def _repo_files(self, repo):
        """(tracked files, gitlink paths) of a checkout, cached."""
        if repo not in self.repo_cache:
            out = git(repo, 'ls-files', '-z', '-s')
            files, links = set(), set()
            for line in (out or '').split('\0'):
                if '\t' in line:
                    meta, f = line.split('\t', 1)
                    (links if meta.startswith('160000') else files).add(f)
            self.repo_cache[repo] = (files, links)
        return self.repo_cache[repo]

    def _in(self, repo, rel, is_dir):
        files, links = self._repo_files(repo)
        if is_dir:
            return rel in links or any(t.startswith(rel.rstrip('/') + '/') for t in files)
        return rel in files

    def published(self, path):
        """Tracked by the site's repo, or by a submodule checked out inside it that is registered at every level
        (a module repo, an index repo's project): what a Pages build of the repo and its submodules publishes."""
        if self.tracked is None:
            return True
        path = os.path.abspath(path)
        is_dir = os.path.isdir(path)
        # the nearest checkout holding the path, then each parent up to the root must register the one below
        d = path if is_dir else os.path.dirname(path)
        chain = []
        while d.startswith(self.root) and d != self.root:
            if os.path.exists(os.path.join(d, '.git')):
                chain.append(d)
            d = os.path.dirname(d)
        chain.append(self.root)
        repo = chain[0]
        if not self._in(repo, os.path.relpath(path, repo).replace(os.sep, '/'), is_dir) and \
                not (is_dir and path == repo):
            return False
        for child, parent in zip(chain, chain[1:]):
            if os.path.relpath(child, parent).replace(os.sep, '/') not in self._repo_files(parent)[1]:
                return False   # a checkout nobody registers is not published
        return True

    def check(self, page, url):
        """None when fine, else (level, why)."""
        u = url.strip()
        if not u or u.startswith(SKIP_SCHEMES) or u.startswith('{{') or '${' in u:
            return None
        for s in self.sites:
            if u.startswith(s):
                u = '/' + u[len(s):]
                break
        parts = urlsplit(u)
        if parts.scheme or u.startswith('//'):
            return 'external'
        target = unquote(parts.path)
        if not target:   # a fragment on the same page
            path = page
        elif target.startswith('/'):
            path = os.path.join(self.root, target.lstrip('/'))
        else:
            path = os.path.normpath(os.path.join(os.path.dirname(page), target))
        if not os.path.abspath(path).startswith(self.root):
            return ('fail', 'leaves the site root')
        if os.path.isdir(path):
            for idx in ('index.html', 'index.htm', 'README.md'):
                if os.path.isfile(os.path.join(path, idx)):
                    path = os.path.join(path, idx)
                    break
            else:
                return ('fail', 'folder with no index.html')
        if not os.path.exists(path):
            low = path.lower()
            d = os.path.dirname(path)
            if os.path.isdir(d) and any(os.path.join(d, n).lower() == low for n in os.listdir(d)):
                return ('fail', 'wrong letter case')
            return ('fail', 'missing')
        if not self.case_ok(path):
            return ('fail', 'wrong letter case')
        if not self.published(path):
            return ('fail', 'not published (git does not track it)')
        if parts.fragment and path.endswith(PAGE_EXT):
            frag = unquote(parts.fragment)
            if frag not in self.page_ids(path) and not frag.startswith((':~:', '/')):
                return ('fail' if self.strict else 'warn', f'no #{frag} on the target page')
        return None


def external(urls, limit, pause=1.0):
    """HEAD each URL (GET when HEAD is refused), paced per host; [(url, status or error)] for the bad ones."""
    last, bad = defaultdict(float), []
    for url in sorted(urls)[:limit]:
        host = urlsplit(url).netloc
        wait = last[host] + pause - time.time()
        if wait > 0:
            time.sleep(wait)
        status = None
        for attempt in range(2):
            for method in ('HEAD', 'GET'):
                try:
                    req = urllib.request.Request(url, method=method, headers={'User-Agent': 'link-qc/1.0'})
                    with urllib.request.urlopen(req, timeout=20) as r:
                        status = r.status
                    break
                except urllib.error.HTTPError as e:
                    status = e.code
                    if e.code not in (403, 405):
                        break
                except (urllib.error.URLError, OSError) as e:
                    status = str(getattr(e, 'reason', e))
                    break
            if status == 429 and attempt == 0:
                time.sleep(10)
                continue
            break
        last[host] = time.time()
        if not (isinstance(status, int) and status < 400):
            bad.append((url, status))
    return bad


def pages_from(args, root):
    found = []
    if args.changed or args.since:
        out = git(root, 'diff', '--name-only', args.since or 'HEAD', '--') or ''
        if args.changed:
            out += git(root, 'ls-files', '--others', '--exclude-standard') or ''
        found += [os.path.join(root, f) for f in out.splitlines() if f.endswith(PAGE_EXT)]
    for p in args.paths:
        p = os.path.abspath(p)
        if os.path.isdir(p):
            for r, ds, fs in os.walk(p):
                ds[:] = [d for d in ds if not d.startswith('.') and d not in ('node_modules', '__pycache__')]
                found += [os.path.join(r, f) for f in fs if f.endswith(PAGE_EXT)]
        elif p.endswith(PAGE_EXT):
            found.append(p)
    return sorted({f for f in found if os.path.isfile(f)})


def main():
    ap = argparse.ArgumentParser(description='QC test: every link in the pages resolves (exit 1 if not).')
    ap.add_argument('paths', nargs='*', help='pages or folders to check')
    ap.add_argument('--root', help='site root (default: the git top level of the current folder, else the current folder)')
    ap.add_argument('--site', action='append', default=[], help="the site's own URL, read as the root (repeatable)")
    ap.add_argument('--changed', action='store_true', help='pages changed or new in the working tree')
    ap.add_argument('--since', metavar='REV', help='pages changed since this commit (e.g. origin/main)')
    ap.add_argument('--strict', action='store_true', help='a missing #fragment fails instead of warning')
    ap.add_argument('--external', action='store_true', help='also ask external hosts (network, paced)')
    ap.add_argument('--external-limit', type=int, default=200, help='at most this many external links (default 200)')
    ap.add_argument('--json', metavar='FILE', help='write every finding here')
    ap.add_argument('-q', '--quiet', action='store_true', help='summary only')
    args = ap.parse_args()
    root = os.path.abspath(args.root or (git('.', 'rev-parse', '--show-toplevel') or '.').strip())
    if not (args.paths or args.changed or args.since):
        ap.error('give pages / folders, or --changed, or --since REV')
    pages = pages_from(args, root)
    ck = Checker(root, args.site, args.strict)
    fails, warns, ext, n_links = [], [], set(), 0
    for page in pages:
        urls, _ = parse_page(page)
        for url in dict.fromkeys(urls):
            n_links += 1
            r = ck.check(page, url)
            if r == 'external':
                ext.add(url.strip())
            elif r:
                (fails if r[0] == 'fail' else warns).append((os.path.relpath(page, root), url, r[1]))
    bad_ext = external(ext, args.external_limit) if args.external else []
    fails += [('(external)', u, f'answered {s}') for u, s in bad_ext if s != 429]
    warns += [('(external)', u, 'rate-limited (429): try later') for u, s in bad_ext if s == 429]
    if not args.quiet:
        for kind, rows in (('FAIL', fails), ('warn', warns)):
            for page, url, why in rows:
                print(f'{kind}  {page}  →  {url}  ({why})')
    print(f'{len(pages)} pages, {n_links} links: {len(fails)} failed, {len(warns)} warnings, '
          f'{len(ext)} external ' + ('checked' if args.external else 'skipped'))
    if args.json:
        json.dump({'root': root, 'pages': len(pages), 'links': n_links,
                   'fail': [dict(zip(('page', 'url', 'why'), r)) for r in fails],
                   'warn': [dict(zip(('page', 'url', 'why'), r)) for r in warns]}, open(args.json, 'w'), indent=1)
    sys.exit(1 if fails else 0)


if __name__ == '__main__':
    main()
