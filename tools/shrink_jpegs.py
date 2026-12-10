#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Bring JPEGs that are too big down to about 1 MB each (the user: "they should be 1 MB").

For each path in a list file, a JPEG over 1,000,000 bytes is resized to at most 4000 px on its long side, its metadata
stripped, and ImageMagick picks the quality so the file is at most 1 MB (jpeg:extent). The new file replaces the old one
only if it came out under 1.05 MB. Then each repo the files belong to gets one commit of just those files, and is pulled
(rebase) and pushed.

Reads:   LIST.txt (one JPEG path per line); the JPEGs; each file's git repo
Writes:  the JPEGs in place (a .shrink.jpg temp beside each while it works); a commit in every repo touched, pushed
         unless --no-push
Status:  active (first run 2026-11-28: big drawings in the repos)
Rerun:   safe; a file already at 1 MB or less is skipped. The originals are overwritten: keep original scans out of the
         list unless the user asked for them to be shrunk (RULEBOOK 5.1)
Needs:   ImageMagick (convert), git; push rights to the repos (as WardBeckSystems)

Usage:
    python3 tools/shrink_jpegs.py --help
    python3 tools/shrink_jpegs.py LIST.txt --dry-run       # which files are over 1 MB, nothing written
    python3 tools/shrink_jpegs.py LIST.txt --no-push       # shrink and commit in each repo, do not push
    python3 tools/shrink_jpegs.py LIST.txt                 # shrink, commit, pull --rebase and push each repo

Tutorial:
    1. Make the list, e.g. find <repo> -iname '*.jpg' -size +1000k > /tmp/big.txt (tools/audit_images.py finds them too).
    2. Check each repo in the list has no staged work of someone else's: the commit takes only the listed files, but
       git add stages them in that repo's index.
    3. Run --dry-run, then --no-push, and look at a few results (sharp enough? still readable?) before pushing.
    4. A line FAILED means convert could not reach 1 MB; that file is left as it was.

Related: tools/psd_to_jpg.py, tools/audit_images.py, tools/apply_audit.py
"""
import argparse
import os
import subprocess
from collections import defaultdict

LIMIT, SIDE = 1_000_000, 4000
TRAILER = 'Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>'


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)


def shrink(p):
    """Shrink one file in place; its size before, or None when it failed."""
    tmp = p + '.shrink.jpg'
    r = sh('convert', p, '-resize', f'{SIDE}x{SIDE}>', '-strip', '-define', f'jpeg:extent={LIMIT // 1000}KB', tmp)
    if r.returncode or not os.path.exists(tmp) or os.path.getsize(tmp) > LIMIT * 1.05:
        print('FAILED', p, r.stderr[:200])
        if os.path.exists(tmp):
            os.remove(tmp)
        return None
    before = os.path.getsize(p)
    os.replace(tmp, p)
    return before


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('list', help='a text file, one JPEG path per line')
    ap.add_argument('--no-push', action='store_true', help='commit in each repo, do not pull or push')
    ap.add_argument('--dry-run', action='store_true', help='list the files over 1 MB, write nothing')
    a = ap.parse_args()
    with open(a.list, encoding='utf-8') as fh:
        paths = [ln.strip() for ln in fh if ln.strip()]

    by_repo = defaultdict(list)
    for p in paths:
        if not os.path.isfile(p) or os.path.getsize(p) <= LIMIT:
            continue
        if a.dry_run:
            print(f'would shrink {os.path.getsize(p) / 1e6:6.1f} MB  {p}')
            continue
        before = shrink(p)
        if before is None:
            continue
        repo = sh('git', '-C', os.path.dirname(p), 'rev-parse', '--show-toplevel').stdout.strip()
        by_repo[repo].append((p, before))

    for repo, files in by_repo.items():
        sh('git', '-C', repo, 'add', '--', *[os.path.relpath(p, repo) for p, _ in files])
        mb = sum(b for _, b in files) / 1e6
        c = sh('git', '-C', repo, 'commit', '-qm',
               f'{len(files)} drawings resized to 1 MB each (were {mb:.0f} MB in all; at most 4000 px)', '-m', TRAILER,
               '--', *[os.path.relpath(p, repo) for p, _ in files])
        if c.returncode == 0 and not a.no_push:
            sh('git', '-C', repo, 'pull', '-q', '--rebase')
            if sh('git', '-C', repo, 'push', '-q').returncode:
                print('PUSH FAILED', repo)
        after = sum(os.path.getsize(p) for p, _ in files) / 1e6
        print(os.path.basename(repo), len(files), f'{mb:.0f} MB ->', f'{after:.0f} MB')


if __name__ == '__main__':
    main()
