#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Keep old simulator.html links working: write the retired generic simulator as a page that forwards to the device simulations.

The old page drew one generic front panel and audio model for every model in the database. It was retired on
2026-11-13 in favour of siumulation.html, whose plugins are each built from the device's own artwork, firmware and
documents. The page written here sends old links on: ?m=<code> with a simulation -> siumulation.html?plugin=<id>
(data/sim_links.json, made by sim_links.py); ?m=<code> without one -> PAGES/<code>.html, the device's wiki page;
no ?m -> siumulation-index.html. The old generator is simulator_template.html plus this script's history.

The page is written in place at the site root (the WBSps.ca repo, which GitHub Pages serves), through the publishing
gate (make_site.publish) and with the page script and skin page_chrome.py gives it (page_chrome.stamp), so a later
page_chrome.py run changes nothing. Until 2026-12-06 it was written into 2026/ and only reached the site by copying.

Reads:   tools/pipeline/data/sim_links.json (2026/timelines/data; missing = every code goes to its wiki page);
         tools/pipeline/wbs_scan.js and wbs_skin.css (their version stamps)
Writes:  SITE/simulator.html (default SITE: the WBSps.ca repo root), only when it changed; nothing with --dry-run or --check
Status:  active (run_all.sh, after make_packages.py); root mode since 2026-12-06
Rerun:   safe; writes the same small page each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_sim.py --help
    python3 tools/pipeline/make_sim.py --dry-run             # say how many devices it forwards and whether the page changes
    python3 tools/pipeline/make_sim.py --check               # exit 1 when simulator.html differs from what it would write
    python3 tools/pipeline/make_sim.py [DB_PATH] [SITE]      # write SITE/simulator.html (default: the repo root)

Tutorial:
    1. Run sim_links.py first when simulations were added, so data/sim_links.json is current.
    2. Run --check: exit 0 means the live page is what the data makes. Exit 1: run --dry-run, then run it, and look at
       `git diff simulator.html` (never edit the page by hand: change the data or PAGE below).
    3. Open simulator.html?m=POD33 in a browser: it should land on the POD33 simulation.
    4. Commit simulator.html with an explicit path.

Related: tools/pipeline/sim_links.py, tools/pipeline/sim_pages.py, tools/sim_home.py, tools/pipeline/make_site.py,
         tools/pipeline/page_chrome.py
"""
import argparse, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Device simulations</title>
<meta name="description" content="The generic simulator was retired; this page forwards to the device simulations.">
<style>
:root{--bg:#f3f1ec;--ink:#1d1f22;--ink2:#55595f;--link:#0d5c8c}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#121416;--ink:#e7e9ea;--ink2:#a3a9ae;--link:#5aa9e6}}
:root[data-theme="dark"]{--bg:#121416;--ink:#e7e9ea;--ink2:#a3a9ae;--link:#5aa9e6}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif;padding:40px 16px}
main{max-width:620px;margin:0 auto} a{color:var(--link)} p{color:var(--ink2)}
</style></head>
<body><main>
<h1>Device simulations</h1>
<p id="msg">The old generic simulator has been retired. Each product now has its own simulation, built from its real
artwork, firmware and documents.</p>
<p><a id="go" href="siumulation-index.html">Open the device simulations →</a></p>
</main>
<script>
const SIMS = /*SIMS*/{};
const m = new URLSearchParams(location.search).get('m') || '';
const slug = m.replace(/[^A-Za-z0-9]+/g, '-').replace(/^-|-$/g, '');
const to = !m ? 'siumulation-index.html'
  : SIMS[slug] ? 'siumulation.html?plugin=' + encodeURIComponent(SIMS[slug][0])
  : 'PAGES/' + encodeURIComponent(slug) + '.html';
document.getElementById('go').href = to;
if (m) document.getElementById('go').textContent = (SIMS[slug] ? 'Open the ' + m + ' simulation' : 'Open the ' + m + ' page') + ' →';
location.replace(to);
</script>
</body></html>
"""


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'),
                    help='the timeline database (accepted for run_all.sh; not read)')
    ap.add_argument('site', nargs='?', default=os.path.join(TOP, 'WBSps.ca'), help='the site root the page is written in (default: the WBSps.ca repo)')
    ap.add_argument('--dry-run', action='store_true', help='write nothing; say whether the page would change')
    ap.add_argument('--check', action='store_true', help='write nothing; exit 1 when the page differs from what this would write')
    args = ap.parse_args()
    sys.path.insert(0, HERE)
    import make_site, page_chrome   # the publishing gate and the shared page chrome
    try:
        with open(os.path.join(HERE, 'data', 'sim_links.json'), encoding='utf-8') as f:
            sims = json.load(f)['pages']
    except (OSError, ValueError, KeyError):
        sims = {}
    page = page_chrome.stamp(PAGE.replace('/*SIMS*/{}', json.dumps(sims, separators=(',', ':')).replace('</', '<\\/')), 'simulator.html')
    state = make_site.publish('simulator.html', page, out=args.site, dry_run=args.dry_run or args.check)
    if args.check:
        print(f'simulator.html: {"up to date" if state == "same" else state or "not published"}')
        sys.exit(0 if state == 'same' else 1)
    if args.dry_run:
        print(f'dry run: simulator.html would forward {len(sims)} device pages to their simulations ({state}); nothing written')
        return
    print(f'simulator.html ({state}): retired; forwards to {len(sims)} device pages with simulations, the rest to their wiki pages')


if __name__ == '__main__':
    main()
