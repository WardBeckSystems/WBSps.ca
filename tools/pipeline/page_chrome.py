"""Every page of the archive gets the shared page script (_catalog/wbs_scan.js): the scanner bar as you scroll, the
LIKE.AUDIO link in the bottom right corner and the coffee cup in the top right; and the shared look (_catalog/wbs_skin.css,
the Ward-Beck front panel), with the page's family marked on <html data-skin="..."> so the skin knows what it is dressing.

Adds <script src="…/_catalog/wbs_scan.js"> before </body> of every .html under 2026 that does not have it yet (the
extractor suite, previews made by other tools and the old run_all trees are left alone). Run last, after every page
is written.
usage: python3 -I page_chrome.py ROOT_2026 [--skip DIR ...] [--skin-only]
  --skip DIR    leave folders of that name alone (e.g. Modules while it is being split into submodules)
  --skin-only   only (re)link the skin, no page script: to restyle an already built site/ in place
"""
import os, re, shutil, sys

ROOT = os.path.abspath(sys.argv[1])
SKIP = {'extractors', 'node_modules', '_packages', '.git', 'Scans', 'venv'}
SKIN_ONLY = '--skin-only' in sys.argv
SKIP |= {sys.argv[i + 1] for i, a in enumerate(sys.argv[:-1]) if a == '--skip'}
HERE = os.path.dirname(os.path.abspath(__file__))
SKIN_RE = re.compile(r'<link rel="stylesheet" href="[^"]*_catalog/wbs_skin\.css[^"]*" data-wbs-skin>')


def family(s):
    """Which look a page was written in, read from its own stylesheet; None leaves the page as it is (the tools,
    the style guides, the PCB viewers)."""
    head = s[:30000]
    if 'B-size drawing sheet' in head or 'drawing-sheet grid' in head:
        return 'drawing'
    if '--desk' in head:
        return 'wiki'
    if '--vinyl' in head:
        return 'binder'
    if '--dev:' in head and '--panel2:' in head:
        return 'sim'
    if '--logo-filter' in head:
        return 'viewer'
    return None


def skin(s, href):
    """Link the skin in the head (after the page's own styles in source order) and mark the family on <html>."""
    s = SKIN_RE.sub('', s)
    s = re.sub(r'(<html\b[^>]*?)\s+data-skin="[^"]*"', r'\1', s, count=1)
    fam = family(s)
    if not fam or '</head>' not in s:
        return s
    i = s.index('</head>')
    s = s[:i] + f'<link rel="stylesheet" href="{href}" data-wbs-skin>' + s[i:]
    return re.sub(r'<html\b', f'<html data-skin="{fam}"', s, count=1) if re.search(r'<html\b', s) else s


def main():
    os.makedirs(os.path.join(ROOT, '_catalog'), exist_ok=True)
    shutil.copy(os.path.join(HERE, 'wbs_scan.js'), os.path.join(ROOT, '_catalog', 'wbs_scan.js'))
    shutil.copy(os.path.join(HERE, 'wbs_skin.css'), os.path.join(ROOT, '_catalog', 'wbs_skin.css'))
    import hashlib
    ver = hashlib.sha1(open(os.path.join(HERE, 'wbs_scan.js'), 'rb').read()).hexdigest()[:8]   # a changed script loads fresh
    sver = hashlib.sha1(open(os.path.join(HERE, 'wbs_skin.css'), 'rb').read()).hexdigest()[:8]
    n = 0
    for root, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith('_old_')]
        for f in files:
            if not f.endswith('.html') or f.endswith('_template.html'):   # the templates are filled in by other scripts
                continue
            p = os.path.join(root, f)
            try:
                s = open(p, encoding='utf-8').read()
            except (OSError, UnicodeDecodeError):
                continue
            if '</body>' not in s or 'data-no-chrome' in s[:400]:   # pages that opt out (the video editor: a tool, not a page)
                continue
            back = os.path.relpath(ROOT, root).replace(os.sep, '/')
            up = '' if back == '.' else back + '/'
            if SKIN_ONLY:
                t = s
            elif 'wbs_scan.js' in s:   # already there: bring its version stamp up to date
                t = re.sub(r'(_catalog/wbs_scan\.js)(\?v=[0-9a-f]+)?"', rf'\1?v={ver}"', s)
            else:
                i = s.rindex('</body>')
                t = s[:i] + f'<script src="{up}_catalog/wbs_scan.js?v={ver}"></script>' + s[i:]
            t = skin(t, f'{up}_catalog/wbs_skin.css?v={sver}')
            if t != s:
                open(p, 'w', encoding='utf-8').write(t)
                n += 1
    print(f'page chrome added to {n} pages')


if __name__ == '__main__':
    main()
