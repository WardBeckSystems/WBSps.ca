#!/usr/bin/env node
// Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
/**
 * Preview pictures for siumulation-index.html: one PNG per ready plugin, its front panel as the simulator draws it.
 *
 * For each "ready" plugin in siumulation-plugins/plugins.js it opens siumulation.html?plugin=<id>#<tab> in headless
 * Chrome (DevTools protocol over Node's own WebSocket, a random debug port and a fresh profile, nothing to install),
 * seeks to mid-second so meters and displays are lit, hides the header, transport and tabs, and photographs the
 * largest panel drawing in the view (an <svg> or <img>, trying the first four tabs; failing those, a canvas or the
 * first card), at most 720 px wide. A preview newer than its plugin file is skipped unless --force.
 *
 * Reads:   siumulation-plugins/plugins.js; siumulation.html and each plugin <repo>/SIMULATION/<id>.js (by file://)
 * Writes:  <repo>/SIMULATION/<id>.png beside each plugin, in its device's repository
 * Status:  active (run after a plugin's drawing changes; the index shows the PNG on the product's card)
 * Rerun:   safe; only missing or stale previews are drawn unless --force
 * Needs:   Node 22+ (its own fetch and WebSocket); google-chrome or chromium
 *
 * Usage:
 *     node tools/simulation/make_previews.js --help
 *     node tools/simulation/make_previews.js --dry-run [id ...]   # list the previews it would draw, start nothing
 *     node tools/simulation/make_previews.js [id ...] [--force]   # no ids: every ready plugin
 *
 * Tutorial:
 *     1. Run node tools/simulation/build_catalog.js first, so plugins.js knows the plugin and its tabs.
 *     2. Run with --dry-run to see which previews are missing or stale.
 *     3. Run it (about 2-3 s a plugin). "with nothing to show" lists plugins with no panel drawing to photograph.
 *     4. Look at the PNGs, then commit them in each device repo (they sit in its SIMULATION/ folder).
 *
 * Related: tools/simulation/build_catalog.js, tools/sim_home.py
 */
const fs = require('fs'), path = require('path'), os = require('os'), { spawn } = require('child_process');

const PLUG = path.resolve(__dirname, '..', '..', 'siumulation-plugins'), ROOT = path.dirname(PLUG);   // this script: tools/simulation
const CHROME = ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/chromium'].find(f => fs.existsSync(f));
const PORT = 9333 + Math.floor(Math.random() * 500);
const args = process.argv.slice(2), force = args.includes('--force'), dry = args.includes('--dry-run'), ids = args.filter(a => !a.startsWith('-'));
if (args.includes('--help') || args.includes('-h')) {
  console.log(fs.readFileSync(__filename, 'utf8').match(/\/\*\*([\s\S]*?)\*\//)[1].replace(/^ \* ?/gm, ''));
  process.exit(0);
}

global.window = {};
eval(fs.readFileSync(path.join(PLUG, 'plugins.js'), 'utf8'));   // window.SIM_CATALOG
const cat = (window.SIM_CATALOG || []).filter(e => e.status === 'ready' && (!ids.length || ids.includes(e.id)));

const sleep = ms => new Promise(r => setTimeout(r, ms));

// what to photograph: the first sizeable panel drawing in the opened view
const PICK = `((canvasOk) => {
  try { if (window.SIM && SIM.seek && !window.__seeked) { window.__seeked = 1; SIM.seek(Math.min(0.5, (SIM.duration || 1) / 2)); } } catch (_) {}   // mid-second: meters and displays lit
  for (const sel of ['header.top', '#transport', '#tabs', '.footer']) { const x = document.querySelector(sel); if (x) x.style.display = 'none'; }
  const main = document.querySelector('#main');
  if (!main) return null;
  const ok = el => { const r = el.getBoundingClientRect(); return r.width >= 120 && r.height >= 50 && r.width * r.height >= 24000 && !el.parentElement.closest('svg'); };   // tall meter towers count too
  const area = el => { const r = el.getBoundingClientRect(); return r.width * Math.min(r.height, 900); };
  const big = list => list.filter(ok).sort((a, b) => area(b) - area(a))[0];   // the largest drawing: the card, not its DIP-switch key
  let el = big([...main.querySelectorAll('svg, img')])
        || (canvasOk && ([...main.querySelectorAll('canvas')].find(ok) || main.querySelector('.card')));
  if (!el) return null;
  el.scrollIntoView({block: 'start'});
  const r = el.getBoundingClientRect();
  return {x: r.left + scrollX, y: r.top + scrollY, w: r.width, h: Math.min(r.height, 900), tag: el.tagName};
})`;

// a preview is drawn when it is missing or older than its plugin (or always, with --force)
const stale = e => {
  const out = path.join(ROOT, e.dir, e.id + '.png'), src = path.join(ROOT, e.dir, e.file);
  return force || !fs.existsSync(out) || !fs.existsSync(src) || fs.statSync(out).mtimeMs <= fs.statSync(src).mtimeMs;
};

async function main() {
  if (dry) {
    const todo = cat.filter(stale);
    console.log(`${todo.length} of ${cat.length} previews to draw${todo.length ? ': ' + todo.map(e => e.id).join(', ') : ''} (dry run)`);
    return;
  }
  if (!CHROME) throw new Error('no Chrome found');
  const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'wbs-prev-'));
  const chrome = spawn(CHROME, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${prof}`, '--no-first-run',
    '--allow-file-access-from-files', '--hide-scrollbars', '--window-size=1400,1100', 'about:blank'], { stdio: 'ignore' });
  let ver;
  for (let i = 0; i < 50 && !ver; i++) { await sleep(200); ver = await fetch(`http://127.0.0.1:${PORT}/json/list`).then(r => r.json()).catch(() => null); }
  const page = ver.find(t => t.type === 'page');
  const ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise(r => ws.onopen = r);
  let n = 0; const wait = {}, events = [];
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id && wait[d.id]) { wait[d.id](d); delete wait[d.id]; } else if (d.method) events.push(d.method); };
  const send = (method, params = {}) => new Promise(r => { const id = ++n; wait[id] = r; ws.send(JSON.stringify({ id, method, params })); });
  await send('Page.enable');
  await send('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'light' }] });
  const done = [], failed = [];
  for (const e of cat) {
    const out = path.join(ROOT, e.dir, e.id + '.png');
    if (!stale(e)) continue;
    // the first tab with a panel drawing; a timeline canvas or the first card only if no tab has one
    const tabs = (e.tabs && e.tabs.length ? e.tabs : [{ id: 'sim' }]).map(t => t.id);
    let r2 = null;
    for (const pass of [false, true]) {
      for (const tab of pass ? tabs.slice(0, 1) : tabs.slice(0, 4)) {
        const url = 'file://' + path.join(ROOT, 'siumulation.html').split('/').map(encodeURIComponent).join('/') + `?plugin=${encodeURIComponent(e.id)}#${tab}`;
        events.length = 0;
        await send('Page.navigate', { url });
        for (let i = 0; i < 60 && !events.includes('Page.loadEventFired'); i++) await sleep(100);
        await sleep(1800);   // the plugin script loads after the page, then draws
        const ex = `${PICK}(${pass})`;
        if ((await send('Runtime.evaluate', { expression: ex, returnByValue: true })).result?.result?.value) {
          await sleep(250);
          r2 = (await send('Runtime.evaluate', { expression: ex, returnByValue: true })).result?.result?.value;
        }
        if (r2) break;
      }
      if (r2) break;
    }
    if (!r2) { failed.push(e.id); continue; }
    const scale = Math.min(1, 720 / r2.w);
    const shot = await send('Page.captureScreenshot', { format: 'png', captureBeyondViewport: true,
      clip: { x: r2.x, y: r2.y, width: r2.w, height: r2.h, scale } });
    if (!shot.result) { failed.push(e.id); continue; }
    fs.writeFileSync(out, Buffer.from(shot.result.data, 'base64'));
    done.push(`${e.id} (${r2.tag.toLowerCase()} ${Math.round(r2.w)}×${Math.round(r2.h)})`);
    process.stdout.write(`\r${done.length + failed.length}/${cat.length} ${e.id}            `);
  }
  ws.close(); chrome.kill();
  await sleep(800);
  try { fs.rmSync(prof, { recursive: true, force: true }); } catch (_) { /* Chrome still closing: the temp folder stays */ }
  console.log(`\npreviews: ${done.length} drawn, ${failed.length} with nothing to show${failed.length ? ': ' + failed.join(', ') : ''} -> <repo>/SIMULATION/`);
}
main().catch(e => { console.error(e); process.exit(1); });
