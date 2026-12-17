#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Rumblings from the factory: the Beck family's answers to the archive's questions, on every module they touch.

The user (2026-12-17): "add an oral history to each modules 'Rumblings from the factory'". The answers are kept once,
in tools/pipeline/oral_history.json: each entry a topic, the question, the answer and the modules it speaks of
(regular expressions on the module code, e.g. "M466.*"; "M4\\d\\d.*" for the whole L series). For each module repo the
entries match, this writes RUMBLINGS.md (the entries about that module first, then the ones about the whole factory),
puts its line in the README's module-data block (tools/make_module_readmes.py rumblings_line) and the same section in
the repo's wiki page index.html (between rumblings markers, before the first heading). Every entry, with the questions
still open, goes on the wiki page PAGES/Oral-History at the site root (made_by: factory_rumblings, so make_wiki.py
leaves it).

Reads:   tools/pipeline/oral_history.json; the module clones (tools/modules_home.py)
Writes:  <module>/RUMBLINGS.md, <module>/README.md (data block), <module>/index.html (rumblings block);
         WBSps.ca/PAGES/Oral-History.md + .html (through make_site.publish); with --commit a commit in each changed
         clone, pushed unless --no-push
Status:  active (first run 2026-12-17|59)
Rerun:   safe: every file is rewritten from the JSON; a module no entry matches loses its RUMBLINGS.md and blocks
Needs:   python markdown package; git with push rights to the module repos for --commit

Usage:
    python3 tools/factory_rumblings.py --help
    python3 tools/factory_rumblings.py --dry-run              # modules and entry counts; nothing written
    python3 tools/factory_rumblings.py M466 M460              # those modules (and the Oral History page)
    python3 tools/factory_rumblings.py --commit               # every module, commit and push each clone

Tutorial:
    1. Add or correct an answer in tools/pipeline/oral_history.json (keep the speaker's words; years as YYYY|n).
    2. Run --dry-run: each module and how many entries it gets.
    3. Run for one module and read its RUMBLINGS.md, README and index.html.
    4. Run --commit for all, then record the gitlinks in WBSps.ca with explicit paths, and commit PAGES/Oral-History.*.

Related: tools/make_module_readmes.py, tools/forum_quotes.py, tools/pipeline/make_wiki.py, tools/pipeline/people.json
"""
import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'pipeline'))
import modules_home  # noqa: E402
import make_module_readmes  # noqa: E402

DATA = os.path.join(HERE, 'pipeline', 'oral_history.json')
SITE = os.path.join(TOP, 'WBSps.ca')
PAGE_URL = 'https://wardbecksystems.github.io/WBSps.ca/PAGES/Oral-History.html'
GENERIC = {r'M4\d\d.*', r'M5\d\d.*', r'M6\d\d.*'}   # the whole series: "about the factory", not about this module
BEGIN, END = '<!-- rumblings: tools/factory_rumblings.py -->', '<!-- /rumblings -->'


def entry_md(e, level='###'):
    a = '\n'.join('> ' + l for l in e['a'].split('\n'))
    return [f'{level} {e["topic"]}', '', f'**Asked:** {e["q"]}', '', a, '']


def for_module(code, entries):
    """(about this module, about the whole factory): the entries whose patterns match the code."""
    own, gen = [], []
    for e in entries:
        hit = [p for p in e['modules'] if re.fullmatch(p, code)]
        if hit:
            (gen if all(p in GENERIC for p in hit) else own).append(e)
    return own, gen


def rumblings_md(code, own, gen, source):
    out = [f'# {code} — Rumblings from the factory', '',
           f'_{source}. "Dad" is Rodger Beck; "Ron" is Ron Ward. Every answer, and the questions still open: '
           f'[Oral History]({PAGE_URL})._', '']
    if own:
        out += [f'## About the {code}', '']
        for e in own:
            out += entry_md(e)
    if gen:
        out += ['## About the whole factory', '']
        for e in gen:
            out += entry_md(e)
    return '\n'.join(out)


def html_block(code, own, gen):
    import markdown
    md = lambda t: markdown.markdown(t, extensions=['extra'])
    body = ''.join(md('\n'.join(entry_md(e, '####'))) for e in own)
    if gen:
        body += (f'<details><summary>About the whole factory ({len(gen)})</summary>'
                 + ''.join(md('\n'.join(entry_md(e, '####'))) for e in gen) + '</details>')
    return (f'{BEGIN}<h2 id="rumblings">Rumblings from the factory</h2>'
            f'<p><em>The Beck family answered the archive\'s questions. <a href="RUMBLINGS.md">RUMBLINGS.md</a> · '
            f'<a href="{PAGE_URL}">Oral History</a></em></p>{body}{END}\n')


def put_index(moddir, block):
    f = os.path.join(moddir, 'index.html')
    if not os.path.exists(f):
        return False
    t = open(f, encoding='utf-8').read()
    new = re.sub(re.escape(BEGIN) + r'.*?' + re.escape(END) + r'\n?', '', t, flags=re.S)
    if block:
        i = new.find('<h2')
        i = i if i >= 0 else new.rfind('</body>')
        new = new[:i] + block + new[i:]
    if new != t:
        open(f, 'w', encoding='utf-8').write(new)
        return True
    return False


def oral_history_page(data):
    out = ['---', 'type: "index"', 'title: "Oral History"', 'made_by: "factory_rumblings"', 'tags: ["history", "people"]', '---', '',
           '# Oral History — Rumblings from the factory', '', '[← People](People.md)', '',
           f'_{data["source"]}. "Dad" is Rodger Beck, co-founder with Ron Ward; "Father Ward" is Ron Ward\'s father. '
           'Spellings marked (sp?) were uncertain to the person answering. Each module repo the answers touch carries them '
           'in its own RUMBLINGS.md. Kept in `tools/pipeline/oral_history.json`; written by `tools/factory_rumblings.py`._', '']
    for e in data['entries']:
        out += entry_md(e, '##')
    if data.get('open'):
        out += ['## Still to ask', '', ', '.join(data['open']) + '.', '']
    return '\n'.join(out)


def git(d, *a):
    return subprocess.run(['git', '-C', d, *a], capture_output=True, text=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('codes', nargs='*', help='only these modules (default: every module repo)')
    ap.add_argument('--dry-run', action='store_true', help='list the modules and their entry counts; write nothing')
    ap.add_argument('--commit', action='store_true', help='commit RUMBLINGS.md, README.md and index.html in each changed clone')
    ap.add_argument('--no-push', action='store_true', help='with --commit: push nothing')
    a = ap.parse_args()
    data = json.load(open(DATA, encoding='utf-8'))
    want = set(a.codes)
    changed = 0
    for link in modules_home.module_dirs():
        code = os.path.basename(link)
        if want and code not in want:
            continue
        moddir = os.path.realpath(link)
        if not os.path.isdir(moddir):
            continue
        own, gen = for_module(code, data['entries'])
        if a.dry_run:
            if own or gen:
                print(f'{code}: {len(own)} own, {len(gen)} factory')
            continue
        f = os.path.join(moddir, 'RUMBLINGS.md')
        before = open(f, encoding='utf-8').read() if os.path.exists(f) else None
        if own or gen:
            text = rumblings_md(code, own, gen, data['source'])
            if text != before:
                open(f, 'w', encoding='utf-8').write(text)
        elif before is not None:
            os.remove(f)
        make_module_readmes.insert_data(moddir)
        put_index(moddir, html_block(code, own, gen) if own or gen else '')
        st = git(moddir, 'status', '--porcelain', '--', 'RUMBLINGS.md', 'README.md', 'index.html').stdout.strip()
        if st:
            changed += 1
            print(f'{code}: {len(own)} own, {len(gen)} factory — {moddir}')
            if a.commit:   # only paths there or tracked: a repo with no index.html must still commit
                paths = [p for p in ('RUMBLINGS.md', 'README.md', 'index.html') if os.path.exists(os.path.join(moddir, p))
                         or not git(moddir, 'ls-files', '--error-unmatch', '--', p).returncode]
                git(moddir, 'add', '-A', '--', *paths)
                git(moddir, 'commit', '-qm', 'Rumblings from the factory: the Beck family\'s answers about this module '
                    '(RUMBLINGS.md, README line, index.html section; tools/factory_rumblings.py)\n\n'
                    'Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>', '--', *paths)
                if not a.no_push:
                    git(moddir, 'pull', '-q', '--rebase', '--autostash')
                    if git(moddir, 'push', '-q').returncode:
                        print(f'  PUSH FAILED {code}')
    if a.dry_run:
        return
    import make_site
    make_site.configure(os.path.join(TOP, '2026'), SITE)
    argv, sys.argv = sys.argv, ['make_html']
    import make_html
    sys.argv = argv
    make_html.configure(SITE, site_mode=True)
    text = oral_history_page(data)
    for ext, d in (('.md', text), ('.html', make_html.site_page('PAGES/Oral-History', text))):
        print('PAGES/Oral-History' + ext, make_site.publish('PAGES/Oral-History' + ext, d, out=SITE))
    print(f'{changed} module repos changed')


if __name__ == '__main__':
    main()
