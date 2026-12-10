#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Turn every Photoshop .psd into a .jpg of its flattened image, so the archive holds no PSDs.

Each X.psd under the PATHs becomes X.jpg (X (from psd).jpg when an X.jpg is already there): flattened, at most 4000 px
on the long side and about 1 MB, metadata stripped. The JPEG is checked (it opens and has the PSD's shape) before the
PSD is deleted. Its note X.psd.md is renamed X.jpg.md (git mv when git tracks it) and its text points at the JPEG;
--notes-root also renames the note's copy in another tree with the same layout. --git stages the change in the
file's repo (git rm --cached the PSD, git add the JPEG); the caller commits.

Reads:   every *.psd under each PATH (and its .psd.md note)
Writes:  X.jpg beside each X.psd; deletes X.psd; renames X.psd.md -> X.jpg.md; with --git, stages in the file's repo
Status:  active (called by tools/distribute_to_repo.py before moving PSDs, and by tools/psd_sweep.sh)
Rerun:   yes; a PATH with no PSD left does nothing (exit 1 when any conversion failed)
Needs:   ImageMagick (convert, identify); git for --git

Usage:
    python3 tools/psd_to_jpg.py --help
    python3 tools/psd_to_jpg.py PATH... --dry-run     # list the PSDs and their sizes, nothing written
    python3 tools/psd_to_jpg.py PATH... [--git] [--notes-root DIR]...

Tutorial:
    1. Run --dry-run on the folder or clone to see how many PSDs there are and how big.
    2. Run it (with --git inside a repo). Large PSDs take a while; ImageMagick's limits are raised for them.
    3. Read the last line: "converted N, failed M". A failed PSD is left as it was; open it by hand.
    4. Look at a few JPEGs against the PSD's layers before committing: a flatten can hide a layer that was off.

Related: tools/psd_sweep.sh, tools/distribute_to_repo.py, tools/shrink_jpegs.py
"""
import argparse
import os
import subprocess
import sys

ENV = dict(os.environ, MAGICK_AREA_LIMIT='4GP', MAGICK_MEMORY_LIMIT='6GiB', MAGICK_MAP_LIMIT='12GiB',
           MAGICK_DISK_LIMIT='60GiB')


def size_of(path):
    r = subprocess.run(['identify', '-format', '%wx%h', f'{path}[0]'], capture_output=True, text=True, env=ENV)
    return r.stdout.strip() if not r.returncode else None


def tracked(path):
    d = os.path.dirname(path) or '.'
    return not subprocess.run(['git', '-C', d, 'ls-files', '--error-unmatch', '--', os.path.basename(path)],
                              capture_output=True).returncode


def rename_note(old, new):
    if not os.path.isfile(old):
        return
    if tracked(old):
        subprocess.run(['git', '-C', os.path.dirname(old), 'mv', '-k', os.path.basename(old), os.path.basename(new)])
    if os.path.isfile(old):
        os.rename(old, new)
    psd, jpg = os.path.basename(old)[:-3], os.path.basename(new)[:-3]
    with open(new, encoding='utf-8', errors='surrogateescape') as fh:
        t = fh.read()
    if psd in t:
        with open(new, 'w', encoding='utf-8', errors='surrogateescape') as fh:
            fh.write(t.replace(psd, jpg) + f'\n- **Converted:** from `{psd}` (PSD, flattened) to JPEG, 2026-11-26\n')
    if tracked(new):
        subprocess.run(['git', '-C', os.path.dirname(new), 'add', '--', os.path.basename(new)])


def convert(psd, a):
    base = psd[:-4]
    jpg = base + '.jpg'
    if os.path.exists(jpg):
        jpg = base + ' (from psd).jpg'
    dims = size_of(psd)
    if a.dry_run:
        print(f'would convert {psd} ({dims})')
        return True
    tmp = jpg + '.part'
    # at most 4000 px on the long side and 1 MB (user: "those PSDs should be 1 MB"); the check is the shape, not the size
    r = subprocess.run(['convert', f'{psd}[0]', '-flatten', '-resize', '4000x4000>', '-strip', '-define', 'jpeg:extent=1000KB',
                        f'jpg:{tmp}'], capture_output=True, text=True, env=ENV)
    def shape(d):
        w, h = map(int, d.split('x'))
        return round(w / h, 2)
    if r.returncode or not os.path.isfile(tmp) or (dims and size_of(tmp) and shape(size_of(tmp)) != shape(dims)):
        print(f'FAILED {psd}: {r.stderr.strip()[:200]}', file=sys.stderr)
        if os.path.exists(tmp):
            os.remove(tmp)
        return False
    os.rename(tmp, jpg)
    was_tracked = a.git and tracked(psd)
    if was_tracked:
        subprocess.run(['git', '-C', os.path.dirname(psd), 'rm', '-q', '--cached', '--', os.path.basename(psd)])
    os.remove(psd)
    if a.git and subprocess.run(['git', '-C', os.path.dirname(jpg), 'rev-parse'], capture_output=True).returncode == 0:
        subprocess.run(['git', '-C', os.path.dirname(jpg), 'add', '-f', '--', os.path.basename(jpg)])
    rename_note(psd + '.md', jpg + '.md')
    for root in a.notes_root:          # the note's copy at the same place under ROOT (the site copy of a PATH)
        for top in map(os.path.abspath, a.paths):
            if os.path.abspath(psd).startswith(top + os.sep):
                cand = os.path.join(root, os.path.relpath(os.path.abspath(psd), top)) + '.md'
                if os.path.isfile(cand):
                    rename_note(cand, os.path.join(root, os.path.relpath(os.path.abspath(jpg), top)) + '.md')
    print(f'{os.path.getsize(jpg) / 1e6:6.1f} MB  {jpg}', flush=True)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('paths', nargs='+', metavar='PATH', help='folders searched (recursively) for .psd')
    ap.add_argument('--notes-root', action='append', default=[], metavar='DIR',
                    help="also rename the note's copy at the same place under DIR (repeatable)")
    ap.add_argument('--git', action='store_true', help="stage the change in the file's repo")
    ap.add_argument('--dry-run', action='store_true', help='list the PSDs, write nothing')
    a = ap.parse_args()
    ok = bad = 0
    for top in a.paths:
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if d != '.git']
            for f in sorted(files):
                if f.lower().endswith('.psd'):
                    if convert(os.path.join(root, f), a):
                        ok += 1
                    else:
                        bad += 1
    print(f'converted {ok}, failed {bad}')
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
