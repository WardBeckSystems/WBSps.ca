#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Write tools/README.md: the catalogue of every tool that builds the site, with a tutorial for each.

Each tool documents itself in one shape (a purpose line, a function paragraph, the labelled lines Reads / Writes /
Status / Rerun / Needs / Related, then Usage and Tutorial blocks); this reads those docstrings (Python) or leading
comment blocks (shell, JavaScript) and adds what git says each tool did, followed across the 2026-12-06 move from
2026/timelines/, the Engineering repo's _tools/ and siumulation-plugins/tools/. The README gets a table per folder
(status, purpose, result, history) and a folding tutorial per tool.

Reads:   every .py .sh .js .cjs .mjs under tools/ (not node_modules, not the pipeline's state links); git log of this
         repo and the Engineering repo; tools/pipeline/logs and run_all.sh for pipeline scripts never committed
Writes:  tools/README.md (only that file)
Status:  active
Rerun:   safe: the README is written fresh each time from the tools themselves
Needs:   standard library only; git

Usage:
    python3 tools/make_tools_readme.py --help
    python3 tools/make_tools_readme.py --dry-run     # the counts by status, nothing written
    python3 tools/make_tools_readme.py               # rewrite tools/README.md

Tutorial:
    1. Add or change a tool; give it the tutorial docstring (copy the shape from any tool here, e.g. wbs_home.py).
    2. Run this with --dry-run: a tool counted under "—" has no Status line yet.
    3. Run it for real, look at the tool's row and its tutorial in tools/README.md, commit both with explicit paths.

Related: tools/wbs_home.py, RULEBOOK.md
"""
import ast
import datetime
import os
import re
import subprocess
import textwrap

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
    ('stl', 'tools/stl/', '3D models: STL files made from the archive\'s drawings (Node, its own package.json).'),
]
OLD = {'pipeline': [(ROOT, '2026/timelines/')], 'engineering': [(ENG, '_tools/'), (ROOT, '2026/Engineering/_tools/')],
       'simulation': [(ROOT, 'siumulation-plugins/tools/')], 'shuffler_sidecars': [(ROOT, 'shuffler_sidecars/')]}
ROOT_MOVED = {'render_cad_pdfs.py', 'merge_folders.py', 'run_suite.py', 'deploy.sh'}   # were in the archive root


def doc_text(path):
    """The script's own description: its docstring (Python) or leading comment block (shell #, JS // or /* */)."""
    s = open(path, encoding='utf-8', errors='replace').read()
    text = ''
    if path.endswith('.py'):
        try:
            text = ast.get_docstring(ast.parse(s)) or ''
        except SyntaxError:
            text = ''
    if not text:
        lines, started = [], False
        for ln in s.splitlines()[:160]:
            t = ln.rstrip()
            if t.startswith('#!') or (not started and not t.strip()):
                continue
            if 'Copyright' in t:
                continue
            m = re.match(r'^\s*(?:#+|//+|/\*+|\*+(?!/))\s?(.*)$', t)
            if not m:
                if t.strip().startswith('*/') or (started and t.strip() == ''):
                    if t.strip().startswith('*/'):
                        break
                    lines.append('')
                    continue
                break
            started = True
            lines.append(m.group(1).rstrip().removesuffix('*/').rstrip())
        text = '\n'.join(lines)
    return text.strip()


LABELS = ('Reads', 'Writes', 'Status', 'Rerun', 'Needs', 'Related')
BLOCKS = ('Usage', 'Tutorial')


def fields(path):
    """{purpose, function, Reads, Writes, Status, Rerun, Needs, Related, Usage, Tutorial} from the tutorial docstring:
    a purpose line, a function paragraph, labelled lines at the margin (a wrapped one continues indented), then the
    indented Usage and Tutorial blocks. An older free-form description still gives purpose and function."""
    text = doc_text(path)
    out = {k: '' for k in ('purpose', 'function') + LABELS + BLOCKS}
    first, _, rest = text.partition('\n\n')
    out['purpose'] = ' '.join(first.split())
    label = re.compile(r'^(%s):\s*(.*)$' % '|'.join(LABELS + BLOCKS))
    cur, prose = None, []
    for ln in rest.splitlines():
        m = label.match(ln)
        if m:
            cur, out[m.group(1)] = m.group(1), m.group(2).strip()
        elif cur in BLOCKS:
            out[cur] += '\n' + ln
        elif cur and ln[:1] in (' ', '\t') and ln.strip():
            out[cur] += ' ' + ln.strip()
        elif ln.strip() and (cur is None or ln[:1] not in (' ', '\t')):
            prose.append(ln)
    out['function'] = ' '.join(' '.join(prose).split())
    for k in BLOCKS:
        out[k] = textwrap.dedent(out[k]).strip('\n')
    return out


def does(path):
    """The purpose line (kept for callers of the old name)."""
    return fields(path)['purpose']


_hist = {}


def history(repo, path, follow=True):
    """[(date, subject)] of the commits that touched `path` in `repo`, from one batched log per repo (renames
    followed), instead of a slow `git log --follow` per file. `follow` is kept for callers; renames are always followed."""
    if repo not in _hist:
        out = subprocess.run(['git', '-C', repo, 'log', '-M', '--name-status', '--format=%x01%ad%x09%s', '--date=short',
                              '--', 'tools', '2026/timelines', '2026/Engineering/_tools', '_tools', 'siumulation-plugins/tools',
                              'shuffler_sidecars', *sorted(ROOT_MOVED)],
                             capture_output=True, text=True).stdout
        by, alias = {}, {}

        def now(n):   # the file's latest name, following renames seen so far (newest first)
            seen = set()
            while n in alias and n not in seen:
                seen.add(n)
                n = alias[n]
            return n
        for block in out.split('\x01')[1:]:
            head, *files = block.strip('\n').split('\n')
            date, _, subj = head.partition('\t')
            for ln in files:
                parts = ln.split('\t')
                if len(parts) < 2:
                    continue
                if parts[0].startswith('R') and len(parts) == 3:
                    alias[parts[1]] = now(parts[2])
                    name = now(parts[2])
                else:
                    name = now(parts[-1])
                by.setdefault(name, []).append((date, subj))
        _hist[repo] = (by, alias)
    by, alias = _hist[repo]
    return list(by.get(path, []))


def did(rel, group, short=False):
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
        return pipeline_record(os.path.join(ROOT, rel)) if group == 'pipeline' and not short else 'not in git history'
    if short:
        return f'{len(uniq)} commit{"s" if len(uniq) != 1 else ""}, {uniq[-1][0]} – {uniq[0][0]}'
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


def anchor(rel):
    return 't-' + re.sub(r'[^a-z0-9]+', '-', rel.lower()).strip('-')


def status_word(st):
    w = (st.split()[0].rstrip(':;,(') if st else '').lower()
    return w if w in ('active', 'one-off', 'library', 'runtime', 'broken') else ('—' if not st else w)


INTRO = """# tools

Everything that builds the WBSps.ca site and its repositories lives here (user, 2026-12-06: "anything used to build the
site needs to be there with a readme about what it does and what it did"). This README is written by
`tools/make_tools_readme.py` from each tool's own tutorial docstring and its git history: run it again after adding or
changing a tool (`python3 tools/make_tools_readme.py`).

## Start here

- **The site is the repository root** (GitHub Pages serves `main`). Rules for where things live and how outputs are made:
  [RULEBOOK.md](../RULEBOOK.md); the reorganisation plan: [REORGANIZE.md](REORGANIZE.md).
- **Every repository's clone** is under `WBSps.ca/Github.WardBeckSystems/`, nested by family (`MODULES/<CAT>/…`,
  `CONSOLE/…`, `SUBASSEMBLY/…`). Tools find a clone with [`wbs_home.py`](wbs_home.py) (`repo_dir(name)`), never by a
  hand-built path. A module's folders: [`module_layout.py`](module_layout.py).
- **The pipeline** ([tools/pipeline/](#tools-pipeline)) keeps its state in the untracked `2026/timelines/` (its
  `data/`, `logs/`, `drive/` and `wbs_timeline.db` here are links there); `run_all.sh` runs it end to end.
- **Every tool answers `--help`.** Anything that writes says so under *Writes*; most take `--dry-run` first.
  Commit with explicit paths only (other sessions share the index).
- **Status:** *active* — use it; *library* — imported by other tools; *runtime* — served on the site;
  *one-off* — a finished migration, kept as the record of what was done; *broken* — needs work before use.

"""


def main():
    import argparse
    ap = argparse.ArgumentParser(description='Write tools/README.md from the tools\' own tutorial docstrings.')
    ap.add_argument('--dry-run', action='store_true', help='count the tools by status, write nothing')
    args = ap.parse_args()
    md = [INTRO, '## Contents', '']
    md += [f'- [{title}](#{re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")})' for _, title, _ in GROUPS]
    md += ['- [Retired](#retired): tools whose work is done, and how to restore one',
           '- [Tutorials](#tutorials): every tool, how to use it', '']
    total, counts, tutorials = 0, {}, []
    for group, title, blurb in GROUPS:
        d = os.path.normpath(os.path.join(HERE, group))
        if not os.path.isdir(d):
            continue
        files = []
        for root, dirs, fs in os.walk(d):
            dirs[:] = [x for x in dirs if x not in ('__pycache__', 'node_modules') and not os.path.islink(os.path.join(root, x))
                       and not (group == '' and root == HERE and x in {g for g, _, _ in GROUPS})]
            files += [os.path.join(root, f) for f in fs if f.endswith(CODE) and not os.path.islink(os.path.join(root, f))]
        files.sort(key=lambda p: os.path.relpath(p, d).lower())
        md += [f'## {title}', '', blurb, '', '| Tool | Status | Purpose | Result | History |', '|---|---|---|---|---|']
        tutorials += [f'### {title}', '']
        for p in files:
            rel = os.path.relpath(p, ROOT).replace(os.sep, '/')
            link = os.path.relpath(p, HERE).replace(os.sep, '/')
            f = fields(p)
            st = status_word(f['Status'])
            counts[st] = counts.get(st, 0) + 1
            md.append(f'| [`{os.path.relpath(p, d)}`](#{anchor(rel)}) | {st} | {cell(f["purpose"]) or "—"} | '
                      f'{cell(f["Writes"]) or "—"} | {cell(did(rel, group, short=True))} |')
            t = [f'<details id="{anchor(rel)}"><summary><code>{link}</code> — {cell(f["purpose"]) or "no description yet"}</summary>', '']
            if f['function']:
                t += [f['function'], '']
            for k in LABELS:
                if f[k]:
                    t.append(f'- **{k}:** {f[k]}')
            t += ['', f'- **Did:** {did(rel, group)}', '']
            if f['Usage']:
                t += ['Usage:', '', '```sh', f['Usage'], '```', '']
            if f['Tutorial']:
                t += ['Tutorial:', '', f['Tutorial'], '']
            t += [f'Source: [{link}]({link})', '', '</details>', '']
            tutorials += t
        md.append('')
        total += len(files)
        notes = sorted(f for f in os.listdir(d) if f.endswith('.md') and f != 'README.md')
        if notes:
            md += ['Notes here: ' + ', '.join(f'[{n}]({(group + "/") if group else ""}{n})' for n in notes) + '.', '']
    summary = ' · '.join(f'{v} {k}' for k, v in sorted(counts.items(), key=lambda kv: -kv[1]))
    md.insert(1, f'{total} tools: {summary}.\n')
    retired = []
    rpath = os.path.join(HERE, 'RETIRED.tsv')
    if os.path.isfile(rpath):
        rows = [l.rstrip('\n').split('\t') for l in open(rpath, encoding='utf-8') if l.strip() and not l.startswith('#')]
        retired = [r for r in rows[1:] if len(r) >= 4]
    if retired:
        md += ['## Retired', '', f'{len(retired)} tools whose work is done and whose inputs are gone, removed 2026-12-06 '
               '(user: "retire what is retireable"). Each is still in git: restore one with '
               '`git show <commit>:<path> > <path>` (also in the private tools repo). Listed in [RETIRED.tsv](RETIRED.tsv).',
               '', '| Tool | Commit | Purpose | What it did |', '|---|---|---|---|']
        md += [f'| `{r[0].removeprefix("tools/")}` | {r[1]} | {r[2]} | {r[3].removeprefix("one-off ").strip("()")} |'
               for r in retired]
        md.append('')
    md += ['## Tutorials', '', 'Click a tool for its function, inputs, result, whether it is safe to rerun, how to use '
           'it and what it did.', ''] + tutorials
    md += ['---', '', '© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)', '']
    if args.dry_run:
        print(f'would write tools/README.md: {total} tools ({summary})')
        return
    open(os.path.join(HERE, 'README.md'), 'w', encoding='utf-8').write('\n'.join(md))
    print(f'tools/README.md: {total} tools ({summary})')


if __name__ == '__main__':
    main()
