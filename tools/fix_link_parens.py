#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Encode ( ) and ' again in markdown links: move_relink.py once wrote them literally, which breaks the links.

Every markdown and HTML page git knows in the site (tracked, or untracked and not ignored) is read. A markdown link
](path) whose path holds a balanced ( ) group, and looks like a file or folder (it has a / or a %20; web and
javascript: links are left alone), gets ( ) ' written as %28 %29 %27. A page is written only when something changed.
(The HREF pattern for href= / src= attributes is defined but was never used: only markdown links are changed.)

Reads:   every *.md and *.html of the WBSps.ca checkout (git ls-files)
Writes:  those pages, in place, where a markdown link was re-encoded
Status:  one-off (done 2026-11-27: after tools/move_relink.py pointed 147,661 links at Products/Modules)
Rerun:   safe and idempotent: a link already encoded has no literal ( ) left, so a second run changes nothing
Needs:   standard library only; git

Usage:
    python3 tools/fix_link_parens.py --help
    python3 tools/fix_link_parens.py --dry-run          # count the pages and links it would change, nothing written
    python3 tools/fix_link_parens.py                    # re-encode them in place

Tutorial:
    1. Run it only after a mass relink that may have written raw ( ) into markdown link targets.
    2. Run --dry-run first and read the counts; 0 pages means there is nothing to do.
    3. Run it for real, then `git diff --stat` and look at a few changed links in a markdown viewer.
    4. Commit only the changed pages, with explicit paths (other sessions share the index).

Related: tools/move_relink.py, tools/relink_media.py
"""
import argparse
import os
import re
import subprocess

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# ](path) where path has no spaces and holds balanced (...) groups; only paths that look like files or folders
MD = re.compile(r"\]\(((?:[^\s()]|\([^\s()]*\))*\([^\s()]*\)(?:[^\s()]|\([^\s()]*\))*)\)")
HREF = re.compile(r'''((?:href|src)=")([^"]*[()'][^"]*)(")''')


def enc(s):
    return s.replace('(', '%28').replace(')', '%29').replace("'", '%27')


def main():
    ap = argparse.ArgumentParser(description="Re-encode ( ) ' in markdown link paths across the site's pages.")
    ap.add_argument('--dry-run', action='store_true', help='count what would change, write nothing')
    dry = ap.parse_args().dry_run
    files = subprocess.run(['git', '-C', TOP, 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--',
                            '*.md', '*.html'], capture_output=True, text=True).stdout.split('\0')
    n = links = 0
    for rel in filter(None, files):
        p = os.path.join(TOP, rel)
        if not os.path.isfile(p):
            continue
        with open(p, encoding='utf-8', errors='surrogateescape') as fh:
            t = fh.read()

        def md(m):
            nonlocal links
            u = m.group(1)
            if u.startswith(('http', 'javascript:')) or '%20' not in u and '/' not in u:
                return m.group(0)
            links += 1
            return '](' + enc(u) + ')'
        s = MD.sub(md, t)
        if s != t:
            n += 1
            if not dry:
                with open(p, 'w', encoding='utf-8', errors='surrogateescape') as fh:
                    fh.write(s)
    print(f'{n} pages, {links} markdown links re-encoded' + (' (dry run)' if dry else ''))


if __name__ == '__main__':
    main()
