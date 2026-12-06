#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Write tools/README.md: every script that builds the site, what it does and what it did.

    python3 tools/make_tools_readme.py

What it does: the script's own docstring (Python) or leading comment (shell, JavaScript), first paragraph.
What it did: its git history — how many commits, first and last date, the latest commit messages — followed across
renames, and for the scripts that moved here on 2026-12-06 also under their old homes (2026/timelines/ in this repo,
_tools/ in the Engineering repo). Run it again after adding or changing a tool.
"""
import ast
import datetime
import os
import re
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENG = os.path.join(ROOT, 'WBSps.ca', 'Github.WardBeckSystems', 'Engineering')
CODE = ('.py', '.sh', '.js', '.cjs', '.mjs')
GROUPS = [
    ('', 'tools/', 'Site, wiki, repo and archive tools: each reads the data (catalogues, the repos, the inventory) and '
         'writes pages, READMEs, symbols or repos. Most write in place and can be re-run.'),
    ('pipeline', 'tools/pipeline/', 'The archive pipeline (was 2026/timelines/): OCR, dates, traces, the timeline '
     'database and the wiki/site pages. `run_all.sh` runs it end to end. Its state stays in the archive working tree: '
     '`data/`, `logs/`, `drive/` and `wbs_timeline.db` here are links to `2026/timelines/` (not versioned).'),
    ('engineering', 'tools/engineering/', 'Engineering tools (was _tools/ in the Engineering repo): the archive index, '
     'the search catalogue, the RTO-144 sheets, Tango-PCB to KiCad conversion, KiCad libraries.'),
    ('simulation', 'tools/simulation/', 'Device simulator tools (was siumulation-plugins/tools/): the plugin catalogue, '
     'the previews, panel art extraction.'),
    ('shuffler_sidecars', 'tools/shuffler_sidecars/', 'The Data Shuffler collation: a `.md` sidecar beside every file '
     'of WBS - DATA SHUFFLER (hash pass, then write pass); its logs are what it did.'),
]
OLD = {'pipeline': [(ROOT, '2026/timelines/')], 'engineering': [(ENG, '_tools/'), (ROOT, '2026/Engineering/_tools/')],
       'simulation': [(ROOT, 'siumulation-plugins/tools/')], 'shuffler_sidecars': [(ROOT, 'shuffler_sidecars/')]}
ROOT_MOVED = {'render_cad_pdfs.py', 'merge_folders.py', 'run_suite.py', 'deploy.sh'}   # were in the archive root


def does(path):
    """The first paragraph of the script's own description."""
    s = open(path, encoding='utf-8', errors='replace').read()
    text = ''
    if path.endswith('.py'):
        try:
            text = ast.get_docstring(ast.parse(s)) or ''
        except SyntaxError:
            text = ''
    if not text:   # leading comment block (shell #, JS // or /* */)
        lines = []
        for ln in s.splitlines()[:40]:
            t = ln.strip()
            if t.startswith('#!') or (not lines and not t):
                continue
            if 'Copyright' in t:
                continue
            m = re.match(r'^(?:#+|//+|/\*+|\*+/?)\s?(.*)$', t)
            if not m:
                break
            lines.append(m.group(1).rstrip('*/ ').strip())
        text = '\n'.join(lines)
    para = re.split(r'\n\s*\n', text.strip())[0] if text.strip() else ''
    para = ' '.join(para.split())
    return para[:420] + ('…' if len(para) > 420 else '')


def history(repo, path, follow=True):
    out = subprocess.run(['git', '-C', repo, 'log'] + (['--follow'] if follow else []) +
                         ['--format=%ad\t%s', '--date=short', '--', path], capture_output=True, text=True).stdout
    return [ln.split('\t', 1) for ln in out.splitlines() if '\t' in ln]


def did(rel, group):
    name = os.path.basename(rel)
    log = history(ROOT, rel)
    for repo, old in OLD.get(group, []):
        log += history(repo, old + os.path.relpath(rel, os.path.join('tools', group)) if group else old + name, follow=False)
    if not group and name in ROOT_MOVED:
        log += history(ROOT, name, follow=False)
    seen, uniq = set(), []
    for d, msg in sorted(log, reverse=True):
        if (d, msg) not in seen:
            seen.add((d, msg)); uniq.append((d, msg))
    if not uniq:
        return pipeline_record(os.path.join(ROOT, rel)) if group == 'pipeline' else 'No commits recorded.'
    last = '; '.join(f'{d}: {m[:150]}' + ('…' if len(m) > 150 else '') for d, m in uniq[:2])
    return f'{len(uniq)} commit{"s" if len(uniq) != 1 else ""}, {uniq[-1][0]} to {uniq[0][0]}. Latest — {last}'


PIPE = os.path.join(HERE, 'pipeline')
_logs = None


def logs():
    """Every line of the pipeline's logs (its state, 2026/timelines/logs), newest log first: [(date, line)]."""
    global _logs
    if _logs is None:
        _logs, d = [], os.path.join(PIPE, 'logs')
        fs = sorted((os.path.join(d, f) for f in os.listdir(d) if f.endswith(('.log', '.out'))) if os.path.isdir(d) else [],
                    key=os.path.getmtime, reverse=True)
        for f in fs:
            day = datetime.date.fromtimestamp(os.path.getmtime(f)).isoformat()
            try:
                _logs += [(day, ln.strip()) for ln in open(f, encoding='utf-8', errors='replace') if ln.strip()]
            except OSError:
                pass
    return _logs


def pipeline_record(path):
    """What a never-committed pipeline script did: its step in run_all.sh, the newest result line it logged (found by
    the text of its own print / echo lines), and when it was last changed."""
    name, out = os.path.basename(path), []
    run_all = open(os.path.join(PIPE, 'run_all.sh'), encoding='utf-8').read()
    step = next((m.group(1).strip() for m in re.finditer(r'^.*\$HERE/' + re.escape(name) + r'\b.*?#\s*(.+)$', run_all, re.M)), '')
    if step:
        out.append(f'run_all.sh: {step}')
    src = open(path, encoding='utf-8', errors='replace').read()
    heads = set()
    for m in re.finditer(r"""(?:print|echo)\s*\(?\s*f?(['"])(.*?)\1""", src):
        head = re.split(r'\{|%|\$', m.group(2))[0].strip()
        if len(head) >= 5 and not head.startswith(('usage', 'Usage', '  ')):
            heads.add(head)
    hit = next(((d, ln) for d, ln in logs() if any(ln.startswith(h) for h in heads)), None)
    if hit:
        out.append(f'last logged {hit[0]}: "{hit[1][:160]}"')
    out.append('changed ' + datetime.date.fromtimestamp(os.path.getmtime(path)).isoformat() + ' (not in git before 2026-12-06)')
    return '; '.join(out)


def cell(t):
    return t.replace('|', '\\|').replace('\n', ' ')


def main():
    md = ['# tools', '', 'Everything that builds the WBSps.ca site and its repositories lives here (user, 2026-12-06: '
          '"anything used to build the site needs to be there with a readme about what it does and what it did"). '
          'This README is written by `tools/make_tools_readme.py`: **does** is each script\'s own description, **did** '
          'is its git history. Run that again after adding or changing a tool.', '',
          'The site is the repository root (GitHub Pages). The rules for where things live and how outputs are made are in '
          '[RULEBOOK.md](../RULEBOOK.md); the reorganisation plan is [REORGANIZE.md](REORGANIZE.md).', '',
          '## Contents', '']
    md += [f'- [{title}](#{re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")})' for _, title, _ in GROUPS] + ['']
    total = 0
    for group, title, blurb in GROUPS:
        d = os.path.normpath(os.path.join(HERE, group))
        files = []
        for root, dirs, fs in os.walk(d):
            dirs[:] = [x for x in dirs if x not in ('__pycache__', 'node_modules') and not os.path.islink(os.path.join(root, x))
                       and not (group == '' and root == HERE and x in {g for g, _, _ in GROUPS})]
            files += [os.path.join(root, f) for f in fs if f.endswith(CODE) and not os.path.islink(os.path.join(root, f))]
        files.sort(key=lambda p: os.path.relpath(p, d).lower())
        md += [f'## {title}', '', blurb, '', '| Script | Does | Did |', '|---|---|---|']
        for p in files:
            rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
            md.append(f'| [`{os.path.relpath(p, d)}`]({os.path.relpath(p, HERE).replace(os.sep, "/")}) | '
                      f'{cell(does(p)) or "—"} | {cell(did(rel, group))} |')
        md.append('')
        total += len(files)
        notes = sorted(f for f in os.listdir(d) if f.endswith('.md') and f != 'README.md')
        if notes:
            md += ['Notes here: ' + ', '.join(f'[{n}]({(group + "/") if group else ""}{n})' for n in notes) + '.', '']
    md += ['---', '', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)', '']
    open(os.path.join(HERE, 'README.md'), 'w', encoding='utf-8').write('\n'.join(md))
    print(f'tools/README.md: {total} scripts')


if __name__ == '__main__':
    main()
