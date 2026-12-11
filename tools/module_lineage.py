#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Write the XTM's module pages' data: every module's back end, its repo, and the consoles and series it came from.

Holding a module's model number in the XTM opens its Module page (user, 2026-12-10: "Any and all modules should have a
click and hold Module page that shows the back end of the module", "each and every named module linked to the module
and the series it came from if it came from a console, a set of links of the module console on the wbsps.ca sites").
This writes what that page shows, one entry per module code of tools/module_names.tsv:

  function, category  from module_names.tsv and the module repo's folder (MODULES/<CAT>/MODULES.<CAT>.<code>-<Function>)
  the back end        the repo's RTO.json: card-edge connector, contacts, rails, straps, pins (tools/pinout_build.py)
  back photo          a PHOTOS/ picture named back / rear, if the repo has one
  consoles            every console (and intercom) repo whose file names or .md text (OCR sidecars, READMEs) name the
                      code as a word; "(model)" folders are the series, the rest jobs; a job whose name carries a
                      model's code (880651 - TVO M1204B) puts the module in that series too
  links               the module's page on the archive site (wardbecksystems.github.io/WBSps.ca/...) and repo; each
                      console's own page (PAGES/Job-<n>, PAGES/<model>, Series-, Project-; its repo folder has only a
                      README, which the site does not serve) else its GitHub repo, and its repo

Reads:   tools/module_names.tsv; WBSps.ca/PAGES/*.html (which exist); WBSps.ca/Github.WardBeckSystems/MODULES/**/RTO.json, PHOTOS/;
         WBSps.ca/Github.WardBeckSystems/CONSOLE/Console/*/ and INTERCOM/Intercom/*/ (file names, *.md), their .gitmodules
Writes:  XTM.WBSps.ca/public/module-lineage.json
Status:  active (first run 2026-12-10)
Rerun:   safe: the file is rewritten whole; run after module or console repos change, then deploy the XTM
Needs:   standard library only

Usage:
    python3 tools/module_lineage.py --help
    python3 tools/module_lineage.py --dry-run     # counts only
    python3 tools/module_lineage.py

Tutorial:
    1. Run it; it prints how many modules have a back end, a photo and consoles.
    2. Look at one entry (jq '.modules.M402B' XTM.WBSps.ca/public/module-lineage.json).
    3. Commit the JSON in XTM.WBSps.ca and deploy (xtm-deploy).

Related: tools/pinout_build.py (RTO.json), tools/make_project_repos.py (console repos), XTM src/modules/module-page.ts
"""
import argparse
import json
import re
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / 'WBSps.ca'
GH = SITE / 'Github.WardBeckSystems'
OUT = ROOT / 'XTM.WBSps.ca' / 'public' / 'module-lineage.json'
SITE_URL = 'https://wardbecksystems.github.io/WBSps.ca/'
INDEXES = [('console', GH / 'CONSOLE' / 'Console'), ('intercom', GH / 'INTERCOM' / 'Intercom')]
TEXT_MAX = 400_000
# private repos (github-accounts memory: Premote / Microcom): not linked from a public page
PRIVATE = {'Microcom'}


def site_url(p: Path) -> str:
    return SITE_URL + quote(str(p.relative_to(SITE)).replace('\\', '/')) + ('/' if p.is_dir() else '')


PAGES = SITE / 'PAGES'


def slug(t: str) -> str:
    return re.sub(r'-+', '-', re.sub(r'[^A-Za-z0-9]+', '-', t)).strip('-')


def page_of(name: str, model: bool):
    """The console's own page on the archive site (PAGES/Job-<n>, PAGES/<model>, Series-, Project-), if it has one."""
    tries = []
    if model:
        code = name.split()[0]
        if 'Renaissance' in name:
            tries.append('Series-Renaissance')
        tries += [code, f'Series-{code}', f'Project-{code}']
    for n in re.findall(r'(?<!\d)(\d{5,6})(?!\d)', name):
        tries += [f'Job-{n}'] + ([f'Job-{n[:2]}{n[3:]}'] if len(n) == 6 and n[2] == '0' else [])
    bare = re.sub(r'^(\d{4}\s*-\s*)|^WBS\s+', '', name)
    tries += [f'Project-{slug(name)}', f'Project-{slug(bare)}']
    for t in tries:
        if (PAGES / f'{t}.html').exists():
            return SITE_URL + 'PAGES/' + quote(t) + '.html'
    return None


def submodule_urls(index: Path) -> dict:
    """path → GitHub URL from the index repo's .gitmodules."""
    out, path = {}, None
    gm = index / '.gitmodules'
    if not gm.exists():
        return out
    for line in gm.read_text(errors='replace').splitlines():
        line = line.strip()
        if line.startswith('path = '):
            path = line[7:]
        elif line.startswith('url = ') and path:
            out[path] = line[6:].removesuffix('.git')
    return out


def modules() -> dict:
    names = {}
    for line in (ROOT / 'tools' / 'module_names.tsv').read_text().splitlines():
        if line.startswith('#') or '\t' not in line:
            continue
        code, fn = line.split('\t', 1)
        names[code.strip()] = fn.strip()
    repos = {}
    for d in sorted(GH.glob('MODULES/**/MODULES.*')):
        m = re.match(r'MODULES\.([^.]+)\.([A-Z]*\d+[A-Z0-9]*)(?:-|$)', d.name)
        if d.is_dir() and m and m.group(2) not in repos:
            repos[m.group(2)] = (m.group(1), d)
    out = {}
    for code in sorted(set(names) | set(repos)):
        e = {'function': names.get(code, '')}
        if code in repos:
            cat, d = repos[code]
            e['category'] = cat
            e['site'] = site_url(d)
            e['github'] = f'https://github.com/WardBeckSystems/{d.name}'
            rto = d / 'RTO.json'
            if rto.exists():
                r = json.loads(rto.read_text())
                e['back'] = {k: r.get(k) for k in ('connector', 'contacts', 'type', 'series', 'verified', 'variant_of')}
                e['back']['power'] = [{k: p.get(k) for k in ('rail', 'volts', 'max_a', 'supply', 'ground')} for p in r.get('power') or []]
                e['back']['straps'] = [{k: s.get(k) for k in ('function', 'from', 'to')} for s in r.get('straps') or []]
                e['back']['pins'] = [{k: p.get(k) for k in ('pin', 'signal', 'kind', 'polarity')} for p in r.get('pins') or []]
            photos = d / 'PHOTOS'
            if photos.is_dir():
                backs = sorted((p for p in photos.iterdir() if p.is_file() and re.search(r'\b(back|rear)\b', p.stem, re.I)
                                and p.suffix.lower() in ('.jpg', '.jpeg', '.png')), key=lambda p: ('_small' not in p.stem, p.name))
                if backs:
                    e['photo'] = site_url(backs[0])
        out[code] = e
    return out


def consoles(codes: set) -> tuple[list, dict]:
    """The console and intercom repos, and code → {console index: mentions}."""
    word = re.compile(r'(?<![A-Za-z0-9])(' + '|'.join(sorted(map(re.escape, codes), key=len, reverse=True)) + r')(?![A-Za-z0-9])')
    found, hits = [], defaultdict(dict)
    for kind, index in INDEXES:
        if not index.is_dir():
            continue
        urls = submodule_urls(index)
        for d in sorted(p for p in index.iterdir() if p.is_dir() and not p.name.startswith('.') and p.name not in PRIVATE):
            model = d.name.endswith('(model)')
            name = d.name.removesuffix('(model)').strip()
            y = re.match(r'(\d{4})\b', name)
            i = len(found)
            gh = urls.get(d.name, '')
            found.append({'name': name, 'kind': 'series' if model else kind, 'year': int(y.group(1)) if y else None,
                          'site': page_of(name, model) or gh, 'github': gh})
            counts = defaultdict(int)
            for f in d.rglob('*'):
                if '.git' in f.parts:
                    continue
                for m in word.findall(f.name):
                    counts[m] += 1
                if f.suffix == '.md' and f.is_file():
                    try:
                        for m in word.findall(f.read_text(errors='replace')[:TEXT_MAX]):
                            counts[m] += 1
                    except OSError:
                        pass
            for c, n in counts.items():
                hits[c][i] = n
    # a job named for a model (880651 - TVO M1204B) is of that series
    series_by_code = {}
    for i, c in enumerate(found):
        if c['kind'] == 'series':
            series_by_code[c['name'].split()[0]] = i
    for c in found:
        if c['kind'] != 'series':
            ms = [series_by_code[w] for w in re.findall(r'[A-Z]+\d+[A-Z]?', c['name']) if w in series_by_code]
            if ms:
                c['series'] = ms
    return found, hits


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--dry-run', action='store_true', help='count only, write nothing')
    a = ap.parse_args()
    mods = modules()
    cons, hits = consoles(set(mods))
    series_codes = {c['name'].split()[0] for c in cons if c['kind'] == 'series'}
    for code, e in mods.items():
        h = hits.get(code, {})
        e['consoles'] = sorted(h, key=lambda i: (-h[i], cons[i]['name']))
        e['mentions'] = [h[i] for i in e['consoles']]
        # the series: those it is named in, and those of the jobs it is in
        ser = {i for i in h if cons[i]['kind'] == 'series'} | {s for i in h for s in cons[i].get('series', [])}
        e['series'] = sorted(ser, key=lambda i: cons[i]['name'])
        if code in series_codes:
            e['is_console'] = True
    n = lambda k: sum(1 for e in mods.values() if e.get(k))
    print(f"{sum(c['site'].startswith(SITE_URL) for c in cons)} of {len(cons)} consoles have a page on the site")
    print(f"{len(mods)} modules: {n('back')} back ends, {n('photo')} back photos, {n('consoles')} in consoles, "
          f"{n('series')} in a series; {len(cons)} consoles ({sum(c['kind'] == 'series' for c in cons)} series)")
    if a.dry_run:
        return
    OUT.write_text(json.dumps({'site': SITE_URL, 'consoles': cons, 'modules': mods}, separators=(',', ':'), ensure_ascii=False))
    print(f'wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB)')


if __name__ == '__main__':
    main()
