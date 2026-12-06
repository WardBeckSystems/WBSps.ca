#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Take web thumbnails ('<name>_small.jpg') off the wiki pages when the full-size '<name>' is on the same page.

The _small copies were the old website's thumbnails of the pictures beside them. For each page it lists the picture
file names linked there, and drops every '<stem>_small.<ext>' whose '<stem>' (any extension) is linked on the same
page. On .html pages it removes the gallery tile and the file-table row; on .md pages the table row. A thumbnail that
is the only copy of its picture stays.

Reads:   PAGES/*.html and PAGES/*.md at the WBSps.ca root (or the pages named on the command line)
Writes:  the same pages, rewritten in place without the thumbnail entries
Status:  one-off (done 2026-11-27: 668 thumbnail entries removed from 146 wiki pages)
Rerun:   yes; idempotent, a page with no thumbnail beside its picture is not touched
Needs:   standard library only

Usage:
    python3 tools/drop_thumbnails.py --help
    python3 tools/drop_thumbnails.py --dry-run                # count what it would remove, nothing written
    python3 tools/drop_thumbnails.py                          # every PAGES/*.html and *.md
    python3 tools/drop_thumbnails.py PAGES/M466.html ...      # only these pages

Tutorial:
    1. Run it after a page generator has put _small thumbnails back on the wiki pages.
    2. Start with --dry-run: it prints how many entries would go from how many pages.
    3. Run it, then look at a rewritten page in the browser: each gallery keeps its full-size picture.
    4. Commit the changed pages with explicit paths (git commit -- PAGES/...).

Related: tools/make_module_readmes.py (leaves the thumbnails out of the module READMEs), tools/audit_images.py
"""
import argparse
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = r'\.(?:jpe?g|png|gif|webp|tiff?|bmp)'
NAME = re.compile(r'>([^<>]+?' + EXT + r')</a>', re.I)            # link text of a file
MDNAME = re.compile(r'\[([^\]]+?' + EXT + r')\]\(', re.I)
SMALL = re.compile(r'^(.*)_small(' + EXT + r')$', re.I)


def thumbs(names):
    """The _small names whose full-size picture (any extension) is also listed."""
    stems = {os.path.splitext(n)[0].lower() for n in names}
    return {n for n in names if (m := SMALL.match(n)) and m.group(1).lower() in stems}


def clean_html(s):
    drop = thumbs(set(NAME.findall(s)))
    if not drop:
        return s, 0
    alt = '|'.join(re.escape(n) for n in sorted(drop, key=len, reverse=True))
    tile = re.compile(r'<a href="[^"]*"><img [^>]*>(?:' + alt + r')</a>')
    row = re.compile(r'<tr>\n(?:<td>[^\n]*</td>\n)*?<td><a href="[^"]*">(?:' + alt + r')</a></td>\n(?:<td>[^\n]*</td>\n)*</tr>\n')
    s, a = tile.subn('', s)
    s, b = row.subn('', s)
    return s, a + b


def clean_md(s):
    drop = thumbs(set(MDNAME.findall(s)))
    if not drop:
        return s, 0
    out, n = [], 0
    for line in s.split('\n'):
        m = MDNAME.search(line) if line.startswith('|') else None
        if m and m.group(1) in drop:
            n += 1
            continue
        out.append(line)
    return '\n'.join(out), n


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('pages', nargs='*', help='pages to clean (default: every PAGES/*.html and *.md)')
    ap.add_argument('--dry-run', action='store_true', help='count what would be removed; nothing written')
    a = ap.parse_args()
    files = a.pages or sorted(glob.glob(os.path.join(ROOT, 'PAGES', '*.html')) + glob.glob(os.path.join(ROOT, 'PAGES', '*.md')))
    pages = total = 0
    for f in files:
        with open(f, encoding='utf-8') as fh:
            s = fh.read()
        t, n = (clean_md if f.endswith('.md') else clean_html)(s)
        if n:
            if not a.dry_run:
                with open(f, 'w', encoding='utf-8') as fh:
                    fh.write(t)
            pages += 1
            total += n
    print(f'{total} thumbnail entries {"to remove" if a.dry_run else "removed"} from {pages} pages')


if __name__ == '__main__':
    main()
