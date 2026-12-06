#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Keep old simulator.html links working: write the retired generic simulator as a page that forwards to the device simulations.

The old page drew one generic front panel and audio model for every model in the database. It was retired on
2026-11-13 in favour of siumulation.html, whose plugins are each built from the device's own artwork, firmware and
documents. The page written here sends old links on: ?m=<code> with a simulation -> siumulation.html?plugin=<id>
(data/sim_links.json, made by sim_links.py); ?m=<code> without one -> PAGES/<code>.html, the device's wiki page;
no ?m -> siumulation-index.html. The old generator is simulator_template.html plus this script's history.

Reads:   tools/pipeline/data/sim_links.json (2026/timelines/data; missing = every code goes to its wiki page)
Writes:  ROOT_2026/simulator.html (one file, overwritten); ROOT_2026 is the archive working tree, WBSps.ca/2026
Status:  active (run_all.sh, after make_packages.py)
Rerun:   safe; writes the same small page each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_sim.py --help
    python3 tools/pipeline/make_sim.py --dry-run                 # say how many devices it forwards, nothing written
    python3 tools/pipeline/make_sim.py [DB_PATH] [ROOT_2026]     # write ROOT_2026/simulator.html

Tutorial:
    1. Run sim_links.py first when simulations were added, so data/sim_links.json is current.
    2. Run this; it prints how many device pages have a simulation to forward to.
    3. Open ROOT_2026/simulator.html?m=POD33 in a browser: it should land on the POD33 simulation.

Related: tools/pipeline/sim_links.py, tools/pipeline/sim_pages.py, tools/sim_home.py
"""
import argparse, json, os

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
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='write nothing')
    args = ap.parse_args()
    try:
        with open(os.path.join(HERE, 'data', 'sim_links.json'), encoding='utf-8') as f:
            sims = json.load(f)['pages']
    except (OSError, ValueError, KeyError):
        sims = {}
    out = os.path.join(os.path.abspath(args.root), 'simulator.html')
    if args.dry_run:
        print(f'dry run: {out} would forward {len(sims)} device pages to their simulations; nothing written')
        return
    with open(out, 'w', encoding='utf-8') as f:
        f.write(PAGE.replace('/*SIMS*/{}', json.dumps(sims, separators=(',', ':')).replace('</', '<\\/')))
    print(f'simulator.html: retired; forwards to {len(sims)} device pages with simulations, the rest to their wiki pages')


if __name__ == '__main__':
    main()
