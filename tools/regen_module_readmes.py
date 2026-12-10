#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Rebuild every module repo's README from its files, then commit and push each clone.

For each module (tools/modules_home.py module_dirs(), or only the CODEs given): pull the clone, rebuild README.md with
tools/make_module_readmes.py readme() (only folders that hold something, real file counts, no Drive to-do lines), put
its 3-D model section back from MECHANICAL/<code>.model.json (tools/module_models.py readme_section), and git rm the
kind-folder READMEs that only said "The pictures are on Google Drive". A clone whose README changed is committed and
pushed; one already ahead of origin is pushed. A module merged into another (its clone gone) is skipped.

Reads:   every module clone (via the 2026/Modules/<CAT>/<M> links), MECHANICAL/<code>.model.json, the Drive catalogue
         (make_module_readmes.load_drive)
Writes:  README.md in each module clone (drive-only kind READMEs removed), a commit in each changed clone, pushed
Status:  active (first run 2026-11-27; run after changing make_module_readmes.py or module_models.py)
Rerun:   yes; a README that comes out the same is not committed
Needs:   git with push rights to the WardBeckSystems module repos (network)

Usage:
    python3 tools/regen_module_readmes.py --help
    python3 tools/regen_module_readmes.py --dry-run [CODE ...]    # count drive-only READMEs; no git (2026/Modules links
                                                                  # are still refreshed by modules_home)
    python3 tools/regen_module_readmes.py --no-push M424 M462     # rebuild and commit, push nothing
    python3 tools/regen_module_readmes.py                         # every module: rebuild, commit, push

Tutorial:
    1. Make sure no other session has uncommitted work in the module clones (it stages README.md and commits).
    2. Try one module with --no-push and read its README on disk and in `git -C <clone> show`.
    3. Run for all; "PUSH FAILED" lines are clones to pull and push by hand. The last line counts the repos changed.
    4. Then record the new gitlinks in WBSps.ca (git commit -- <paths>) once every clone is pushed.

Related: tools/make_module_readmes.py, tools/module_models.py, tools/modules_home.py, tools/pinout_build.py
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import modules_home, make_module_readmes as R, module_models as MM  # noqa: E402

DRIVE_ONLY = re.compile(r"(?s)^# \w+\n\n.*\n\nThe pictures are on Google Drive: see the module's README one folder up\.\n?$")


def sh(*a):
    return subprocess.run(a, capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('codes', nargs='*', metavar='CODE', help='only these modules (e.g. M424)')
    ap.add_argument('--dry-run', action='store_true', help='count the drive-only READMEs; no pull, write or commit')
    ap.add_argument('--no-push', action='store_true', help='commit in each clone but push nothing')
    a = ap.parse_args()
    dry, push, want = a.dry_run, not a.no_push, set(a.codes)
    drive = R.load_drive()
    done = 0
    for d in modules_home.module_dirs():
        code = os.path.basename(d)
        if want and code not in want:
            continue
        real = os.path.realpath(d)
        if not os.path.isdir(real):   # merged into another module and archived
            continue
        if not dry:
            sh('git', '-C', real, 'pull', '-q', '--rebase')
        drop = []
        for k in os.listdir(real):
            f = os.path.join(real, k, 'README.md')
            if os.path.isfile(f):
                with open(f, encoding='utf-8') as fh:
                    if DRIVE_ONLY.match(fh.read()):
                        drop.append(os.path.join(k, 'README.md'))
        if dry:
            print(code, 'drive-only READMEs', len(drop))
            continue
        for f in drop:
            sh('git', '-C', real, 'rm', '-q', '--', f)
        R.readme(d, drive)
        mj = os.path.join(real, 'MECHANICAL', f'{code}.model.json')
        if os.path.exists(mj):
            with open(mj, encoding='utf-8') as fh:
                MM.readme_section(real, json.load(fh))
        sh('git', '-C', real, 'add', 'README.md')
        if sh('git', '-C', real, 'diff', '--cached', '--quiet').returncode:
            sh('git', '-C', real, 'commit', '-qm', 'README: rebuilt from the files (only folders that hold something, real file counts, '
               'no Drive to-do lines); kind READMEs that only pointed to Google Drive removed', '-m',
               'Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>')
            if push and sh('git', '-C', real, 'push', '-q').returncode:
                print('PUSH FAILED', code)
            done += 1
        elif push and 'ahead' in sh('git', '-C', real, 'status', '-sb').stdout.split('\n')[0]:
            sh('git', '-C', real, 'pull', '-q', '--rebase')
            if sh('git', '-C', real, 'push', '-q').returncode:
                print('PUSH FAILED', code)
    print(done, 'repos changed')


if __name__ == '__main__':
    main()
