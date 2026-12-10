#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Keep the folder pages up to date while the archive is being worked on, without running the whole pipeline.

A background watcher. Every 30 s (at the lowest priority, nice 19) it takes each archive folder's own modification
time and whether it has an index.html, in the trees Consoles, Modules, Products, DOCUMENTS, PHOTOS, ADVERTISEMENTS,
YOU_TUBE, PARTS, Engineering and PAGES under ROOT. When a folder appears, changes (a file added, renamed or removed)
or loses its index.html, it runs folder_index.py ROOT and then page_chrome.py ROOT, so the pages are rewritten and
get their skin and page script back. While run_all.sh is rebuilding (an _old_* folder sits in ROOT) it waits, since
run_all.sh writes the pages itself at the end.

Reads:   the folder tree under ROOT (modification times only)
Writes:  through folder_index.py and page_chrome.py: the folder pages under ROOT; logs/folder_watch.pid and
         logs/folder_watch.log (one line per round that rewrote pages)
Status:  active (started by hand in the background; not part of run_all.sh)
Rerun:   runs until killed; starting a second copy overwrites the pid file, so stop the first one before
Needs:   standard library only; tools/pipeline/folder_index.py and page_chrome.py

ROOT is the archive working tree, WBSps.ca/2026 (the same root run_all.sh uses). Do not point it at the WBSps.ca repo
root: each round runs folder_index.py and page_chrome.py over the WHOLE root, unscoped (see folder_index.py: on
2026-12-06 a run on the repo root rewrote every folder page there).

Usage:
    python3 tools/pipeline/folder_watch.py --help
    nohup python3 -I tools/pipeline/folder_watch.py 2026 &        # watch 2026/ in the background
    kill "$(cat tools/pipeline/logs/folder_watch.pid)"             # stop it

Tutorial:
    1. Start it from the WBSps.ca repo root with nohup (above) when you will be adding or moving files in 2026/ for a
       while and want the folder pages to follow.
    2. Watch tools/pipeline/logs/folder_watch.log: a line per round that found changed folders.
    3. Stop it with the kill line before a big move or a run_all.sh you do not want it to race with (it already
       pauses while _old_* folders exist, but only from the moment they appear).

Related: tools/pipeline/folder_index.py, tools/pipeline/page_chrome.py, tools/pipeline/run_all.sh
"""
import argparse
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TREES = ('Consoles', 'Modules', 'Products', 'DOCUMENTS', 'PHOTOS', 'ADVERTISEMENTS', 'YOU_TUBE', 'PARTS', 'Engineering', 'PAGES')


def snapshot(root_dir):
    """Each folder's own modification time, and whether it has its page."""
    out = {}
    for t in TREES:
        top = os.path.join(root_dir, t)
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if not d.startswith(('.', '_old_'))]
            try:
                out[root] = (os.stat(root).st_mtime_ns, 'index.html' in files)
            except OSError:
                pass
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root', help='the archive working tree to watch: WBSps.ca/2026')
    ap.add_argument('--interval', type=float, default=30, help='seconds between looks (default 30)')
    a = ap.parse_args()
    root_dir = os.path.abspath(a.root)
    os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
    with open(os.path.join(HERE, 'logs', 'folder_watch.pid'), 'w') as f:
        f.write(str(os.getpid()))
    os.nice(19)
    seen = snapshot(root_dir)
    while True:
        time.sleep(a.interval)
        if any(n.startswith('_old_') for n in os.listdir(root_dir)):
            continue   # run_all is rebuilding the trees: it writes the pages itself at the end
        now = snapshot(root_dir)
        changed = [d for d, v in now.items() if seen.get(d) != v]
        if changed:
            subprocess.run([sys.executable, '-I', os.path.join(HERE, 'folder_index.py'), root_dir], capture_output=True)
            subprocess.run([sys.executable, '-I', os.path.join(HERE, 'page_chrome.py'), root_dir], capture_output=True)
            with open(os.path.join(HERE, 'logs', 'folder_watch.log'), 'a') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M:%S') + f'  {len(changed)} folder(s) changed: index pages written\n')
            now = snapshot(root_dir)   # our own writes are not changes to answer
        seen = now


if __name__ == '__main__':
    main()
