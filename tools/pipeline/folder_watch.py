"""Watches over the archive's folders: when a folder appears, changes (a file added, renamed or removed) or loses its
index.html, its page is written again (folder_index.py) and given the page chrome (page_chrome.py). Low priority,
looks every 30 s. Run it in the background beside stats_loop.sh:  nohup python3 -I folder_watch.py ROOT_2026 &
Stop with:  kill $(cat timelines/logs/folder_watch.pid)
"""
import os, subprocess, sys, time

ROOT = os.path.abspath(sys.argv[1])
HERE = os.path.dirname(os.path.abspath(__file__))
TREES = ('Consoles', 'Modules', 'Products', 'DOCUMENTS', 'PHOTOS', 'ADVERTISEMENTS', 'YOU_TUBE', 'PARTS', 'Engineering', 'PAGES')


def snapshot():
    """Each folder's own modification time, and whether it has its page."""
    out = {}
    for t in TREES:
        top = os.path.join(ROOT, t)
        for root, dirs, files in os.walk(top):
            dirs[:] = [d for d in dirs if not d.startswith(('.', '_old_'))]
            try:
                out[root] = (os.stat(root).st_mtime_ns, 'index.html' in files)
            except OSError:
                pass
    return out


def main():
    os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
    open(os.path.join(HERE, 'logs', 'folder_watch.pid'), 'w').write(str(os.getpid()))
    os.nice(19)
    seen = snapshot()
    while True:
        time.sleep(30)
        if any(n.startswith('_old_') for n in os.listdir(ROOT)):
            continue   # run_all is rebuilding the trees: it writes the pages itself at the end
        now = snapshot()
        changed = [d for d, v in now.items() if seen.get(d) != v]
        if changed:
            subprocess.run([sys.executable, '-I', os.path.join(HERE, 'folder_index.py'), ROOT], capture_output=True)
            subprocess.run([sys.executable, '-I', os.path.join(HERE, 'page_chrome.py'), ROOT], capture_output=True)
            with open(os.path.join(HERE, 'logs', 'folder_watch.log'), 'a') as f:
                f.write(time.strftime('%Y-%m-%d %H:%M:%S') + f'  {len(changed)} folder(s) changed: index pages written\n')
            now = snapshot()   # our own writes are not changes to answer
        seen = now


if __name__ == '__main__':
    main()
