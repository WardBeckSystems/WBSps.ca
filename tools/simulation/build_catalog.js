#!/usr/bin/env node
// Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
/**
 * The device simulator's plugin catalogue, siumulation-plugins/plugins.js, rebuilt from _manifest.json and the plugins.
 *
 * For each product in siumulation-plugins/_manifest.json it finds the plugin in its device's repository (<dir><file>,
 * dir = that repo's SIMULATION/ folder as the site serves it; tools/sim_home.py writes it). A "ready" plugin is run
 * in a sandbox (node:vm, with a stand-in DOM and SIM API) to collect what it registers with SIM.register(): name,
 * product, year, summary, highlights, footnotes, depth and tabs. Errors (no register call, a crash, an id mismatch)
 * are recorded on the entry and printed.
 *
 * Reads:   siumulation-plugins/_manifest.json; each ready plugin <repo>/SIMULATION/<id>.js
 * Writes:  siumulation-plugins/plugins.js (window.SIM_CATALOG and window.SIM_PLUGIN_FILES)
 * Status:  active (run after tools/sim_home.py dirs, and after a plugin changes its name, summary or tabs)
 * Rerun:   safe, rewrites plugins.js
 * Needs:   Node 18+ (no packages)
 *
 * Usage:
 *     node tools/simulation/build_catalog.js --help
 *     node tools/simulation/build_catalog.js --dry-run     # load every plugin, print the counts and errors, write nothing
 *     node tools/simulation/build_catalog.js               # rewrite siumulation-plugins/plugins.js
 *
 * Tutorial:
 *     1. After adding a plugin: add its entry to _manifest.json (id, file, repo, folder, family, tier, status) and run
 *        python3 tools/sim_home.py dirs to fill in "dir".
 *     2. Run with --dry-run; fix any "ERROR <id>" line (usually a missing file or no SIM.register call).
 *     3. Run it, open siumulation-index.html and siumulation.html?plugin=<id>, then node tools/simulation/make_previews.js <id>.
 *
 * Related: tools/sim_home.py, tools/simulation/make_previews.js
 */
const fs = require('fs'), path = require('path'), vm = require('vm');
const dir = path.join(__dirname, '..', '..', 'WBSps.ca', 'siumulation-plugins'), ROOT = path.dirname(dir);   // this script: tools/simulation; the site root is WBSps.ca/
const args = process.argv.slice(2);
if (args.includes('--help') || args.includes('-h')) {
  console.log(require('fs').readFileSync(__filename, 'utf8').match(/\/\*\*([\s\S]*?)\*\//)[1].replace(/^ \* ?/gm, ''));
  process.exit(0);
}
const DRY = args.includes('--dry-run');
const M = JSON.parse(fs.readFileSync(path.join(dir, '_manifest.json'), 'utf8'));
const out = [];
for (const m of M) {
  const f = path.join(ROOT, m.dir, m.file);
  const e = { id: m.id, file: m.file, dir: m.dir, repo: m.repo, folder: m.folder, family: m.family, tier: m.tier, status: m.status, product: m.product || null };
  if (m.status === 'ready' && fs.existsSync(f)) {
    const reg = [];
    const noop = () => {};
    // permissive stand-in: any property is a callable that returns another stand-in
    const any = () => new Proxy(function(){}, { get: (t, k) => k === Symbol.toPrimitive ? (() => '') : k === 'length' ? 0 : k === Symbol.iterator ? function*(){} : k === 'then' ? undefined : any(), apply: () => any(), construct: () => any() });
    const el = () => any();
    const ctx = { console, Math, Date, JSON, Array, Object, String, Number, Promise, setTimeout: noop, setInterval: noop, clearInterval: noop, clearTimeout: noop, requestIdleCallback: noop, performance: { now: () => 0 },
      document: Object.assign(el(), { createElement: el, body: el(), documentElement: el() }), location: { search: '', hash: '' }, navigator: {}, localStorage: { getItem: () => null, setItem: noop },
      requestAnimationFrame: noop, getComputedStyle: () => ({ getPropertyValue: () => '' }), matchMedia: () => ({ matches: false }) };
    ctx.window = ctx; ctx.addEventListener = noop; ctx.removeEventListener = noop; ctx.innerWidth = 1400; ctx.devicePixelRatio = 1; ctx.Image = function(){ return any(); };
    ctx.SIM = ctx.window.SIM = { register: p => reg.push(p), on: noop, emit: noop, refresh: noop, seek: noop, css: () => '', year: y => y + '|' + (y - 1967), fmtT: String, fmtDur: String, el, canvas: noop, dotMatrix: () => '', drawLanes: noop, pulses: noop, window: () => [0, 1], niceStep: x => x, src: (p, l) => String(l || p), art: () => '' };
    try { vm.runInNewContext(fs.readFileSync(f, 'utf8'), ctx, { filename: m.file, timeout: 5000 }); } catch (err) { e.error = String(err).slice(0, 200); }
    const p = reg.find(r => r.id === m.id) || reg[0];
    if (p) {
      Object.assign(e, { status: 'ready', name: p.name, product: p.product || m.product || p.name, year: p.year || null, summary: p.summary || '', highlights: p.highlights || [], footnotes: (p.footnotes || []).map(n => typeof n === 'string' ? { text: n } : { text: n.text, src: n.src || undefined }), depth: p.depth || (m.tier === 'full' ? 'Full model' : 'Hardware model'), tabs: (p.tabs || []).map(t => ({ id: t.id, label: t.label })) });
      if (p.id !== m.id) e.idMismatch = p.id;
    } else if (!e.error) e.error = 'no SIM.register() call found';
  }
  out.push(e);
}
const ready = out.filter(e => e.status === 'ready').length;
if (!DRY) fs.writeFileSync(path.join(dir, 'plugins.js'),
  '/* WBS Device Simulator — plugin catalogue. GENERATED by tools/simulation/build_catalog.js from _manifest.json; do not edit by hand.\n' +
  '   Each entry is one product. status "ready" = its plugin file exists and registered; others are still to be built. */\n' +
  'window.SIM_CATALOG = ' + JSON.stringify(out, null, 1) + ';\n' +
  'window.SIM_PLUGIN_FILES = window.SIM_CATALOG.filter(e => e.status === "ready").map(e => e.dir + e.file);\n');
console.log(`catalogue: ${out.length} products, ${ready} ready${DRY ? ' (dry run, plugins.js not written)' : ''}` + out.filter(e => e.error).map(e => `\n  ERROR ${e.id}: ${e.error}`).join(''));
