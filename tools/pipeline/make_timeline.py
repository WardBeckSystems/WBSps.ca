#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Export the timeline database as data files and build the self-contained timeline page.

Dumps modules, jobs, job_modules, files and the dates found in documents as CSV. Then gathers every dated thing into
one list: modules and console models, jobs, projects (table projects and projects.json), company events
(projects.json), console lives (make_consoles.py), firmware releases (data/software.json, software_listings.py) and the
device simulations (siumulation-plugins/plugins.js: a mark on the devices that have one, a chip of their own for
the rest). Each item gets the page it opens (its folder's index.html, else its wiki page). The list is written as
timeline.json and baked into timeline_template.html.

Reads:   DB tables modules, jobs, job_modules, files, dates, documents, projects, consoles, console_life;
         tools/pipeline/projects.json, timeline_template.html; OUT_DIR/data/software.json;
         ROOT_2026/siumulation-plugins/plugins.js and the pages under ROOT_2026 (ROOT_2026 = WBSps.ca/2026)
Writes:  root mode (--root): the timelines repo clone (Github.WardBeckSystems/timelines, its own public repo and site):
         data/modules.csv, jobs.csv, job_modules.csv, files.csv, dates.csv, timeline.json and timeline.html, through
         make_site.publish (only what differs; the CSVs lose their rows about private and banned files), links out of
         the repo to https://wardbecksystems.github.io/WBSps.ca/. Without --root: OUT_DIR as before (2026/timelines)
Status:  active, root mode (tools/REORGANIZE.md step 6, 2026-12-06|59; run_all.sh, after make_html.py). Commit and
         push the timelines repo, then record its gitlink in WBSps.ca
Rerun:   safe; everything is rewritten from the database
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_timeline.py --help
    python3 tools/pipeline/make_timeline.py --dry-run                 # count the items, nothing written
    python3 tools/pipeline/make_timeline.py --root                    # write the timelines repo clone (root mode)
    python3 tools/pipeline/make_timeline.py --check                   # root mode, nothing written; exit 1 on drift
    python3 tools/pipeline/make_timeline.py [DB_PATH] [OUT_DIR]        # default OUT_DIR: tools/pipeline (-> 2026/timelines)

Tutorial:
    1. Add a company event or a project without a job number to projects.json if needed.
    2. Run this; it prints items (dated), firmware releases and simulations.
    3. Open Github.WardBeckSystems/timelines/timeline.html in a browser; commit and push the timelines repo, then
       record its gitlink in WBSps.ca (git commit -- WBSps.ca/Github.WardBeckSystems/timelines).

Related: tools/pipeline/timeline_template.html, tools/pipeline/make_consoles.py, tools/pipeline/software_listings.py,
         tools/pipeline/make_site.py
"""
import argparse, csv, io, json, os, re, sqlite3, sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
DB = OUT = None   # set by main() from the command line
SITE_URL = 'https://wardbecksystems.github.io/WBSps.ca/'   # the timelines repo is a site of its own: links out of it go here
WANT = {}   # root mode: path in the timelines repo -> text, written through the publishing gate at the end


def state_dir(out):
    """The real folder behind OUT: tools/pipeline's data/ is a link into 2026/timelines (the pipeline's state since the
    2026-12-06 move), so OUT = tools/pipeline means 2026/timelines; any other folder is itself."""
    data = os.path.join(out, 'data')
    return os.path.dirname(os.path.realpath(data)) if os.path.islink(data) else os.path.abspath(out)


def dump(con, name, sql):
    cur = con.execute(sql)
    cols = [c[0] for c in cur.description]
    rows = cur.fetchall()
    f = io.StringIO(newline='')
    w = csv.writer(f, **({'lineterminator': '\n'} if OUT is None else {}))   # the repo's CSVs: \n line ends
    w.writerow(cols)
    w.writerows(rows)
    if OUT is None:   # root mode
        WANT['data/' + name] = f.getvalue()
    else:
        with open(os.path.join(OUT, 'data', name), 'w', newline='', encoding='utf-8') as fh:
            fh.write(f.getvalue())
    return cols, rows


def main():
    global DB, OUT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('out', nargs='?', default=HERE, help='where data/ and timeline.html go (default: tools/pipeline, '
                    'which is 2026/timelines through its data/ link)')
    ap.add_argument('--dry-run', action='store_true', help='count the items, write nothing')
    ap.add_argument('--root', action='store_true',
                    help='root mode: write timeline.html and data/ into the timelines repo clone, through the publishing gate')
    ap.add_argument('--check', action='store_true', help='root mode: write nothing; exit 1 when a file differs')
    args = ap.parse_args()
    root_mode = args.root or args.check
    DB = args.db
    state = state_dir(args.out)   # the pipeline's state (data/software.json is read from it)
    OUT = None if root_mode else state
    site = None
    if root_mode:
        sys.path.insert(0, os.path.join(TOP, 'tools'))
        sys.path.insert(0, HERE)
        import wbs_home, where_now
        site = wbs_home.SITE
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)   # it only reads the database
    if not args.dry_run:
        if OUT:
            os.makedirs(os.path.join(OUT, 'data'), exist_ok=True)
        dump(con, 'modules.csv', 'SELECT * FROM modules ORDER BY category, code')
        dump(con, 'jobs.csv', 'SELECT * FROM jobs ORDER BY year, job')
        dump(con, 'job_modules.csv', 'SELECT * FROM job_modules ORDER BY job, code')
        dump(con, 'files.csv', 'SELECT * FROM files ORDER BY dest')
        dump(con, 'dates.csv', '''SELECT d.path AS document, t.page, t.kind, t.score, t.year, t.month, t.raw, t.context
                                  FROM dates t JOIN documents d ON d.id = t.doc_id ORDER BY t.year, d.path''')

    files_by = defaultdict(list)
    for dest, kind, item, year in con.execute('SELECT dest, kind, item, year FROM files'):
        for key in [k.strip() for k in (item or '').split(',') if k.strip()]:
            files_by[key].append((dest, kind, year))
    jobs_for = defaultdict(list)
    mods_for = defaultdict(list)
    for job, code in con.execute('SELECT job, code FROM job_modules'):
        jobs_for[code].append(job)
        mods_for[job].append(code)

    def folder_of(key, prefer):
        own = [d for d, k, _ in files_by.get(key, []) if k == prefer]
        return os.path.dirname(own[0]) if own else ''

    def ads_of(key):
        return sorted({d for d, k, _ in files_by.get(key, []) if k == 'ad' and not d.startswith('ADVERTISEMENTS')})

    items = []
    has_name = 'name' in [r[1] for r in con.execute('PRAGMA table_info(modules)')]
    for code, cat, year, src, detail, conf, years, name in con.execute(
            'SELECT code, category, year, year_source, year_detail, confidence, all_years, '
            + ('name' if has_name else "''") + ' FROM modules'):
        items.append({'id': code, 'type': 'model' if cat == 'CONSOLE' else 'module', 'label': code,
                      'name': name or '', 'category': 'CONSOLE MODELS' if cat == 'CONSOLE' else cat, 'year': year,
                      'confidence': conf or '', 'source': src or '', 'detail': detail or '',
                      'years': [int(y) for y in (years or '').split(',') if y], 'jobs': sorted(jobs_for.get(code, [])),
                      'files': len(files_by.get(code, [])), 'folder': folder_of(code, 'module'), 'ads': ads_of(code)})
    for job, year, name, n in con.execute('SELECT * FROM jobs'):
        items.append({'id': job, 'type': 'job', 'label': job, 'name': name or '', 'category': 'CONSOLES & JOBS',
                      'year': year, 'confidence': 'certain', 'source': 'job number', 'detail':
                      f'first two digits of {job} = 19{job[:2]}', 'years': [year], 'jobs': [],
                      'modules': sorted(mods_for.get(job, [])), 'files': len(files_by.get(job, [])),
                      'folder': folder_of(job, 'job'), 'ads': ads_of(job)})
    # projects without a job number, and company events (projects.json)
    have = {r[0] for r in con.execute("SELECT name FROM sqlite_master")}
    if 'projects' in have:
        for name, y0, y1, n, mods_s, _ in con.execute('SELECT * FROM projects'):
            items.append({'id': 'P:' + name, 'type': 'project', 'label': name, 'name': f'{y0}–{y1}' if y0 and y1 and y1 != y0 else '',
                          'category': 'CONSOLES & JOBS', 'year': y0, 'confidence': 'medium' if y0 else '',
                          'source': 'dated files in the project', 'detail': f'{n} files', 'years': [y for y in (y0, y1) if y],
                          'jobs': [], 'modules': [m for m in (mods_s or '').split(', ') if m], 'files': n, 'folder': '', 'ads': []})
    reg = os.path.join(HERE, 'projects.json')
    if os.path.exists(reg):
        with open(reg, encoding='utf-8') as f:
            events = json.load(f).get('events', {})
        for y, evs in events.items():
            for i, ev in enumerate(evs):
                items.append({'id': f'E:{y}:{i}', 'type': 'event', 'label': ev['what'], 'name': '', 'category': 'EVENTS',
                              'year': int(y), 'confidence': 'certain', 'source': ev.get('source', ''), 'detail': '',
                              'years': [int(y)], 'jobs': [], 'files': 0, 'folder': '', 'ads': []})
    # console lives (make_consoles.py): one entry per dated event, joined into a lifeline as the console is re-homed
    if 'consoles' in have:
        cmods = {n: json.loads(m or '[]') for n, m in con.execute('SELECT name, modules FROM consoles')}
        for n, seq, y, what, place, src in con.execute('SELECT name, seq, year, what, place, source FROM console_life WHERE year IS NOT NULL ORDER BY name, seq'):
            items.append({'id': f'C:{n}:{seq}', 'type': 'project', 'label': n, 'name': what + (f' — {place}' if place else ''),
                          'category': 'CONSOLES & JOBS', 'year': y, 'confidence': 'certain', 'source': src or 'console life',
                          'detail': what, 'years': [y], 'jobs': [], 'modules': cmods.get(n, []), 'files': 0, 'folder': '', 'ads': [],
                          'life': n, 'page': 'PAGES/Console-' + re.sub(r'[^A-Za-z0-9]+', '-', n).strip('-') + '.html'})
    # where each item's page is (folder index.html when it exists, else the wiki page)
    root2026 = os.path.dirname(state) if os.path.basename(state) == 'timelines' else os.path.dirname(os.path.abspath(state))
    look = site or root2026   # root mode: the pages at the site root, the folders where they live now (the repos)
    for it in items:
        slug = re.sub(r'[^A-Za-z0-9]+', '-', it['id'].split(':', 1)[-1]).strip('-')
        folder = it['folder']
        if root_mode and folder:
            folder = (where_now.where_folder(folder) or '').rstrip('/')
        cand = [os.path.join(folder, 'index.html')] if folder else []
        cand += ['PAGES/' + ('Job-' if it['type'] == 'job' else 'Project-' if it['type'] == 'project' else '') + slug + '.html']
        it['page'] = it.get('page') or next((c for c in cand if os.path.exists(os.path.join(look, c))), '')
    # firmware releases (software_listings.py -> data/software.json): every dated version, by device
    releases = []
    swp = os.path.join(state, 'data', 'software.json')
    if os.path.exists(swp):
        with open(swp, encoding='utf-8') as f:
            sw, seen = json.load(f), set()
        for code, v in sw['devices'].items():
            rows = [(p['date'], p['version'] or p['unreleased'] or p['label'], p['label'] + (f" · {p['chip']}" if p['chip'] else ''), p['note'])
                    for p in v['parts']]
            rows += [(r['date'], r['rev'], t['title'], ' · '.join(r['notes'])) for t in v['tables'] for r in t['rows']]
            for date, ver, where, note in rows:
                if date and (code, date, ver) not in seen:
                    seen.add((code, date, ver))
                    releases.append({'dev': code, 'date': date, 'year': int(date[:4]), 'v': ver, 'where': where, 'note': note or '',
                                     'page': 'PAGES/' + re.sub(r'[^A-Za-z0-9]+', '-', code).strip('-') + '.html'})
        releases.sort(key=lambda r: (r['date'], r['dev']))
    # device simulations (siumulation-plugins/plugins.js): a ▶ on the devices that have one, the rest as their own chips
    sims = {}
    cat_js = os.path.join(look, 'siumulation-plugins', 'plugins.js')
    if os.path.exists(cat_js):
        with open(cat_js, encoding='utf-8') as f:
            body = f.read()
        start = body.index('=', body.index('window.SIM_CATALOG'))
        cat, _ = json.JSONDecoder().raw_decode(body[start + 1:].lstrip())   # the array; SIM_PLUGIN_FILES follows it
        norm = lambda s: re.sub(r'[^A-Z0-9]', '', (s or '').upper())
        by_label = {}
        for it in items:
            if it['type'] in ('module', 'model'):
                by_label.setdefault(norm(it['label']), it)
        for e in cat:
            if e.get('status') != 'ready':
                continue
            prev = f"{e.get('dir') or 'siumulation-plugins/previews/'}{e['id']}.png"   # beside the plugin in its device repo
            sims[e['id']] = {'id': e['id'], 'name': e.get('name') or e.get('product') or e['id'], 'product': e.get('product') or '',
                             'year': e.get('year'), 'family': e.get('family') or '', 'summary': e.get('summary') or '',
                             'depth': e.get('depth') or '', 'tabs': [[t['id'], t['label']] for t in e.get('tabs') or []],
                             'preview': prev if os.path.exists(os.path.join(look, prev)) else ''}
            key = norm(re.split(r'[ (/]', (e.get('product') or e['id']).strip())[0])
            it = by_label.get(key)
            if it:
                it.setdefault('sims', []).append(e['id'])
            elif e.get('year'):
                items.append({'id': 'S:' + e['id'], 'type': 'sim', 'label': e.get('product') or e['id'], 'name': e.get('summary', '')[:140],
                              'category': 'SIMULATIONS', 'year': e['year'], 'confidence': 'certain', 'source': 'simulation catalogue',
                              'detail': e.get('family', ''), 'years': [e['year']], 'jobs': [], 'files': 0, 'folder': '', 'ads': [],
                              'page': '', 'sims': [e['id']]})
    data = {'items': items, 'releases': releases, 'sims': sims, 'generated_from': os.path.basename(DB)}
    if args.dry_run:
        print(f'dry run: {len(items)} items ({sum(1 for i in items if i["year"])} dated), {len(releases)} firmware releases, '
              f'{len(sims)} simulations -> {OUT or "the timelines repo"}/timeline.html + data/; nothing written')
        return
    with open(os.path.join(HERE, 'timeline_template.html'), encoding='utf-8') as f:
        page = f.read()
    page = page.replace('/*DATA*/null', json.dumps(data).replace('</', '<\\/'))
    dated = sum(1 for i in items if i['year'])
    if root_mode:
        import make_site, page_chrome
        page = page_chrome.stamp(page.replace('{{UP}}', SITE_URL), 'timeline.html')
        page = page.replace('"_catalog/', f'"{SITE_URL}_catalog/')   # the page script and skin, from the site
        WANT['data/timeline.json'] = json.dumps(data, indent=1)
        WANT['timeline.html'] = page
        repo = wbs_home.repo_dir('timelines')
        make_site.configure(root2026, site)
        states = Counter()
        for rel, text in sorted(WANT.items()):   # publish() checks 'timelines/...' as the site layout had it
            st = make_site.publish('timelines/' + rel, text, out=os.path.dirname(repo), dry_run=args.check)
            states[st or 'not published'] += 1
            if st in ('new', 'changed'):
                print(f'{"would write" if args.check else "wrote"} {os.path.relpath(os.path.join(repo, rel), TOP)} ({st})')
        print(f'{len(items)} items ({dated} dated), {len(releases)} firmware releases, {len(sims)} simulations -> '
              f'{os.path.relpath(repo, TOP)}: ' + ', '.join(f'{v} {k}' for k, v in sorted(states.items())))
        if args.check:
            sys.exit(0 if set(states) <= {'same', 'not published'} else 1)
        return
    with open(os.path.join(OUT, 'data', 'timeline.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1)
    with open(os.path.join(OUT, 'timeline.html'), 'w', encoding='utf-8') as f:
        f.write(page.replace('{{UP}}', '../'))
    print(f'{len(items)} items ({dated} dated), {len(releases)} firmware releases, {len(sims)} simulations -> timeline.html + data/')


if __name__ == '__main__':
    main()
