"""Write 2026/simulator.html: the retired generic simulator, now a forwarding page to the device simulations.

The old page drew one generic front panel and audio model for every model in the database. It was retired on 2026-11-13
in favour of siumulation.html, whose 230 plugins are each built from the device's own artwork, firmware and documents.
Old links (simulator.html?m=POD33, from pages, packages and bookmarks) still work:
  ?m=<code> with a simulation  -> siumulation.html?plugin=<id>          (timelines/data/sim_links.json, sim_links.py)
  ?m=<code> without one        -> PAGES/<code>.html, the device's wiki page
  no ?m                        -> siumulation-index.html
The old generator is simulator_template.html + the previous version of this script in the archive's history.

usage: python3 make_sim.py DB_PATH ROOT_2026
"""
import json, os, sys

DB, ROOT = sys.argv[1], os.path.abspath(sys.argv[2])
HERE = os.path.dirname(os.path.abspath(__file__))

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
    try:
        sims = json.load(open(os.path.join(HERE, 'data', 'sim_links.json'), encoding='utf-8'))['pages']
    except (OSError, ValueError, KeyError):
        sims = {}
    with open(os.path.join(ROOT, 'simulator.html'), 'w', encoding='utf-8') as f:
        f.write(PAGE.replace('/*SIMS*/{}', json.dumps(sims, separators=(',', ':')).replace('</', '<\\/')))
    print(f'simulator.html: retired; forwards to {len(sims)} device pages with simulations, the rest to their wiki pages')


if __name__ == '__main__':
    main()
