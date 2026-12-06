#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Fill the ADVERTISEMENTS repo clone with the ads, brochures and press, each picture with its note beside it.

Walks the archive's 2026/ADVERTISEMENTS folder (the pipeline's working tree) for pictures and PDFs. A file the site's
build bans, or that is private (make_site.py's is_banned and PRIVATE_SRC), is left out. Each kept file is hard-linked
into the clone (copied when a hard link is not possible; one already there is kept), and its note is written beside it
as <file>.md, scrubbed of logins and e-mail addresses by make_site.scrub. Then the repo's README.md and .gitignore
(tools/module.gitignore) are written.

Reads:   2026/ADVERTISEMENTS/** (pictures, PDFs and their .md notes); tools/pipeline/make_site.py (ban list, scrub)
Writes:  the ADVERTISEMENTS clone (wbs_home.repo_dir('ADVERTISEMENTS')): the pictures (hard links), <file>.md notes,
         README.md, .gitignore
Status:  one-off (done 2026-11-27: built WardBeckSystems/ADVERTISEMENTS from the archive)
Rerun:   safe: existing pictures are kept, notes, README and .gitignore are overwritten with the same content
Needs:   standard library only (imports tools/pipeline/make_site.py)

Usage:
    python3 -I tools/make_advertisements_repo.py --help
    python3 -I tools/make_advertisements_repo.py --dry-run    # count what it would file and leave out, nothing written
    python3 -I tools/make_advertisements_repo.py              # file the pictures and notes into the clone

Tutorial:
    1. Only needed again when new ads or press are added to 2026/ADVERTISEMENTS by the pipeline.
    2. Run --dry-run and compare the counts with the clone (`git -C <clone> ls-files | wc -l`).
    3. Run it, then `git -C <clone> status` to see the new pictures and notes; check a note has no e-mail address.
    4. Commit and push in the clone (as WardBeckSystems), then record its gitlink in WBSps.ca with an explicit path.

Related: tools/pipeline/make_site.py, tools/pipeline/make_ad_timeline.py, tools/wbs_home.py
"""
import argparse
import os
import shutil
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOP, 'tools'))   # run with -I: the script's folder is not on sys.path
import wbs_home  # noqa: E402

SRC = os.path.join(TOP, '2026', 'ADVERTISEMENTS')
PIC = {'.jpg', '.jpeg', '.png', '.pdf', '.gif', '.tif', '.tiff'}
README = ('# Ward-Beck Systems advertisements\n\nThe ads, brochures and press coverage of Ward-Beck Systems, each picture '
          'with its note (date, where it ran, the text read from it). The timeline of them is on '
          '[WBSps.ca](https://wardbecksystems.github.io/WBSps.ca/ADVERTISEMENTS/).\n\n---\n'
          '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca) · archive by Anthony Peter Kuzub · '
          '[WBSps.ca](https://WBSps.ca)\n')


def make_site():
    """tools/pipeline/make_site.py as a module (it reads its archive and site folders from sys.argv at import)."""
    argv = sys.argv
    sys.argv = ['make_site.py', os.path.join(TOP, '2026'), os.path.join(TOP, 'site')]
    sys.path.insert(0, os.path.join(TOP, 'tools', 'pipeline'))
    try:
        import make_site
    finally:
        sys.argv = argv
    return make_site


def main():
    ap = argparse.ArgumentParser(description='File the ads, brochures and press into the ADVERTISEMENTS repo clone.')
    ap.add_argument('--dry-run', action='store_true', help='count what would be filed, write nothing')
    dry = ap.parse_args().dry_run
    M = make_site()
    out = wbs_home.repo_dir('ADVERTISEMENTS')
    n = skipped = 0
    for dp, _dn, fn in os.walk(SRC):
        for f in fn:
            if os.path.splitext(f)[1].lower() not in PIC:
                continue
            rel = os.path.relpath(os.path.join(dp, f), os.path.join(TOP, '2026'))
            if M.is_banned(rel) or M.PRIVATE_SRC.search(rel):
                skipped += 1
                continue
            n += 1
            if dry:
                continue
            dst = os.path.join(out, os.path.relpath(os.path.join(dp, f), SRC))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if not os.path.exists(dst):
                try:
                    os.link(os.path.join(dp, f), dst)
                except OSError:
                    shutil.copy2(os.path.join(dp, f), dst)
            for note in (os.path.join(TOP, rel + '.md'), os.path.join(TOP, '2026', rel + '.md')):
                if os.path.isfile(note):
                    with open(note, encoding='utf-8', errors='replace') as fh:
                        t = M.scrub(fh.read())
                    with open(dst + '.md', 'w', encoding='utf-8') as fh:
                        fh.write(t)
                    break
    if not dry:
        with open(os.path.join(out, 'README.md'), 'w', encoding='utf-8') as fh:
            fh.write(README)
        shutil.copy2(os.path.join(TOP, 'tools', 'module.gitignore'), os.path.join(out, '.gitignore'))
    print(f'{n} pictures with their notes, {skipped} banned/private left out -> {out}' + (' (dry run)' if dry else ''))


if __name__ == '__main__':
    main()
