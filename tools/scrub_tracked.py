#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Scrub the text files WBSps.ca still tracks under 2026/, the way the site build scrubs the site copy.

It borrows the ban list and scrub() of tools/pipeline/make_site.py. Every file git tracks under 2026/ is checked: a
banned or private file is untracked (git rm --cached; the file stays on disk and gets a /path line in .gitignore), and
every other text file is rewritten without e-mail addresses, logins or passwords.

Reads:   git ls-files -- 2026 in WBSps.ca; the ban list and private-file rules of tools/pipeline/make_site.py
Writes:  the scrubbed text files in place; .gitignore (banned paths appended); the git index (git rm --cached)
Status:  one-off (done 2026-11-27: 90 files scrubbed, 86 banned/private files untracked; 2026/ is no longer tracked,
         so a rerun finds nothing)
Rerun:   safe; a scrubbed file scrubs to itself, an untracked file is no longer listed
Needs:   git; tools/pipeline/make_site.py (imported)

Usage:
    python3 tools/scrub_tracked.py --help
    python3 tools/scrub_tracked.py --dry-run          # what it would scrub and untrack, nothing written
    python3 tools/scrub_tracked.py                    # scrub in place, untrack banned files, extend .gitignore

Tutorial:
    1. Only useful if files under 2026/ are tracked again (git ls-files -- 2026). Today there are none.
    2. Run --dry-run first and read the scrub / untrack lists (the first 15 of each are printed).
    3. Run it, then look at git diff and the new lines at the end of .gitignore before committing those paths
       (git commit -- <paths>: other sessions share the index).

Related: tools/pipeline/make_site.py
"""
import argparse
import os
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load_make_site():
    """tools/pipeline/make_site.py as a module (it reads its source and site folders from sys.argv at import)."""
    saved = sys.argv
    sys.argv = ['make_site.py', os.path.join(TOP, '2026'), os.path.join(TOP, 'site')]
    sys.path.insert(0, os.path.join(TOP, 'tools', 'pipeline'))
    try:
        import make_site
    finally:
        sys.argv = saved
    return make_site


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='list what would change, write nothing')
    dry = ap.parse_args().dry_run
    M = load_make_site()

    out = subprocess.run(['git', '-C', TOP, 'ls-files', '-z', '--', '2026'], capture_output=True, text=True).stdout
    changed, banned = [], []
    for rel in filter(None, out.split('\0')):
        key = rel[len('2026/'):]
        p = os.path.join(TOP, rel)
        if not os.path.isfile(p):
            continue
        if M.is_banned(key) or M.PRIVATE_SRC.search(key):
            banned.append(rel)
            continue
        if os.path.splitext(rel)[1].lower() not in M.TEXT:
            continue
        with open(p, encoding='utf-8', errors='surrogateescape') as fh:
            t = fh.read()
        s = M.scrub(t)
        if s != t:
            changed.append(rel)
            if not dry:
                with open(p, 'w', encoding='utf-8', errors='surrogateescape') as fh:
                    fh.write(s)
    print(f'{len(changed)} files scrubbed, {len(banned)} banned/private files untracked' + (' (dry run)' if dry else ''))
    for r in changed[:15]:
        print('  scrub', r)
    for r in banned[:15]:
        print('  untrack', r)
    if banned and not dry:
        subprocess.run(['git', '-C', TOP, 'rm', '-q', '--cached', '--', *banned], check=False)
        with open(os.path.join(TOP, '.gitignore'), 'a', encoding='utf-8') as fh:
            fh.write('\n# banned / private (tools/scrub_tracked.py)\n'
                     + ''.join('/' + r.replace(' ', '\\ ') + '\n' for r in banned))


if __name__ == '__main__':
    main()
