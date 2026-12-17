#!/usr/bin/env node
// Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
/**
 * Screenshot a page in headless Chrome, safely next to other sessions: look at what you built before calling it done.
 *
 * Starts its own Chrome on a random DevTools port with a fresh profile (so no shared port, no cached service worker,
 * no other session clicking your page), optionally serves a folder on a random local port, loads the URL, waits,
 * and writes a PNG — the whole page area or a clipped region, at any pixel scale. Chrome and the server stop after, also
 * when this process is killed. The page never reaches the live Audio Tap of this machine: its ports are always shut.
 *
 * Reads:   the URL (http(s)://, or a path inside --serve DIR), the network only if the page asks for it
 * Writes:  the PNG given by --out (default ./screenshot.png); a temporary profile, removed afterwards
 * Status:  active
 * Rerun:   safe: writes only the PNG
 * Needs:   Node 22+ (built-in fetch / WebSocket); google-chrome or chromium (or CHROME=/path); python3 for --serve
 *
 * Usage:
 *     node tools/screenshot.mjs --help
 *     node tools/screenshot.mjs https://wbsps.ca/ --out /tmp/home.png
 *     node tools/screenshot.mjs index.html#p51 --serve . --size 1500x1000 --out /tmp/p51.png
 *     node tools/screenshot.mjs dist/#filters --serve /tmp/build --scale 2 --clip 800,780,1220,1300 --wait 6000
 *     node tools/screenshot.mjs '#data' --serve /tmp/build --block '*://wbsps.ca/*'   # the page without a service (the Tap: always)
 *
 * Tutorial:
 *     1. Build to a scratch folder (never share another session's dev server or port), then --serve it.
 *     2. Pick a window --size like the user's screen; --scale 2 or 3 with --clip to read small text.
 *     3. Open the PNG (an image viewer, or Claude's Read tool) and look: alignment, overlaps, clipping, colours.
 *     4. Pages that poll or animate never go idle: --wait is a fixed delay, not "network idle".
 *     5. Apps that drive hardware or a local daemon (e.g. the XTM talking to the Audio Tap) still talk to it from
 *        headless Chrome: don't script clicks that switch real things on.
 *
 * Related: tools/qc_links.py, tools/audit_site.py
 */
import { spawn, execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { parseArgs } from 'node:util';

const HELP = `usage: screenshot.mjs URL|PATH [--out FILE] [--serve DIR] [--size WxH] [--scale N] [--clip X,Y,W,H] [--wait MS]
  URL|PATH        a full URL, or a path under --serve DIR (query and #fragment allowed)
  --out FILE      PNG to write (default ./screenshot.png)
  --serve DIR     serve this folder on a random local port and load PATH from it
  --size WxH      window size in CSS pixels (default 1600x1000)
  --scale N       device pixel ratio (default 1); 2-3 to read small text
  --clip X,Y,W,H  only this region (CSS pixels)
  --full          the whole page height, not just the window
  --wait MS       wait after load before the shot (default 4000)
  --eval JS       run this in the page just before the shot (scroll a box, dismiss a banner); its value is printed
  --touch         a phone or tablet: touch screen (pointer: coarse) and a mobile viewport
  --block PATTERN never load a URL matching this pattern (* wildcards; repeatable), e.g. '*://wbsps.ca/*' to
                  keep a page off a live service from its first request (the ports of the Audio Tap are always blocked)`;

const { values: o, positionals } = parseArgs({
  allowPositionals: true,
  options: {
    out: { type: 'string', default: 'screenshot.png' }, serve: { type: 'string' }, size: { type: 'string', default: '1600x1000' },
    scale: { type: 'string', default: '1' }, clip: { type: 'string' }, full: { type: 'boolean' },
    wait: { type: 'string', default: '4000' }, touch: { type: 'boolean' }, eval: { type: 'string' }, help: { type: 'boolean', short: 'h' },
    block: { type: 'string', multiple: true },
  },
});
if (o.help || positionals.length !== 1) { console.log(HELP); process.exit(o.help ? 0 : 2); }

// The Audio Tap on this machine is live: a page here never reaches it (2026-12-17: pages of tests had POSTed to it). Its
// ports (the Tap, Ember+, the NMOS nodes, ST 2138, RPC, OSC) are shut in Chrome itself, so also for the workers of a page, and
// again for each page. There is no way to open them.
const TAP_PORTS = [8467, 9000, 9012, 9013, 9014, 9015, 9016, 9017];
const NO_TAP = `--host-resolver-rules=${TAP_PORTS.map((p) => `MAP *:${p} ~NOTFOUND`).join(',')}`;
/** A command that ends when this process ends, also when this process is killed (setpriv of Linux; else as it is). */
const withMe = (cmd, args) => {
  try { execFileSync('which', ['setpriv'], { stdio: 'ignore' }); return ['setpriv', ['--pdeathsig', 'KILL', cmd, ...args]]; } catch { return [cmd, args]; }
};

const port = () => 20000 + Math.floor(Math.random() * 20000);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const chromeBin = process.env.CHROME || ['google-chrome', 'chromium', 'chromium-browser', 'google-chrome-stable']
  .find((b) => { try { execFileSync('which', [b], { stdio: 'ignore' }); return true; } catch { return false; } });
if (!chromeBin) { console.error('no Chrome found (set CHROME=/path/to/chrome)'); process.exit(2); }

const [w, h] = o.size.split('x').map(Number);
const procs = [];
const profile = mkdtempSync(join(tmpdir(), 'shot-profile-'));
const cleanup = async () => {   // stop Chrome and the server, then remove the profile once Chrome has let go of it
  for (const p of procs) { try { p.kill('SIGTERM'); } catch { /* gone */ } }
  await Promise.all(procs.map((p) => (p.exitCode !== null || p.signalCode ? null : new Promise((r) => { p.once('exit', r); setTimeout(r, 3000); }))));
  try { rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 200 }); } catch { /* a temp dir: the OS clears it */ }
};
const done = async (code) => { await cleanup(); process.exit(code); };
for (const s of ['SIGINT', 'SIGTERM', 'SIGHUP']) process.on(s, () => done(130));

let url = positionals[0];
if (o.serve) {
  const sp = port();
  procs.push(spawn(...withMe('python3', ['-m', 'http.server', String(sp), '-b', '127.0.0.1', '-d', resolve(o.serve)]), { stdio: 'ignore' }));
  url = `http://127.0.0.1:${sp}/${url.replace(/^\.?\//, '')}`;
} else if (!/^[a-z]+:/.test(url) && existsSync(url.split(/[?#]/)[0])) {
  url = 'file://' + resolve(url);
}

const dp = port();
procs.push(spawn(...withMe(chromeBin, ['--headless=new', '--mute-audio', NO_TAP, '--disable-gpu', '--no-first-run', `--user-data-dir=${profile}`,
  `--remote-debugging-port=${dp}`, `--window-size=${w},${h}`, 'about:blank']), { stdio: 'ignore' }));

let target;
for (let i = 0; i < 50 && !target; i++) {
  await sleep(200);
  try { target = (await (await fetch(`http://127.0.0.1:${dp}/json`)).json()).find((t) => t.type === 'page'); } catch { /* starting */ }
}
if (!target) { console.error('Chrome did not start'); await done(1); }

let ended = false;
const ws = new WebSocket(target.webSocketDebuggerUrl);
let id = 0; const pending = {};
const send = (method, params = {}) => new Promise((res, rej) => {
  const i = ++id; pending[i] = { res, rej }; ws.send(JSON.stringify({ id: i, method, params }));
});
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pending[m.id]) (m.error ? pending[m.id].rej(new Error(m.error.message)) : pending[m.id].res(m.result)); };
await new Promise((r) => { ws.onopen = r; });
ws.onclose = () => { if (!ended) { console.error('Chrome closed before the picture'); void done(1); } };

await send('Emulation.setDeviceMetricsOverride', { width: w, height: h, deviceScaleFactor: Number(o.scale), mobile: Boolean(o.touch) });
if (o.touch) await send('Emulation.setTouchEmulationEnabled', { enabled: true, maxTouchPoints: 5 });
await send('Page.enable');
// --block: the blocked requests fail in the page, as with the service stopped; set before the first request
await send('Network.enable');
await send('Network.setBlockedURLs', { urls: [...TAP_PORTS.map((p) => `*:${p}*`), ...(o.block ?? [])] });
await sleep(o.serve ? 500 : 0);
await send('Page.navigate', { url });
await sleep(Number(o.wait));
if (o.eval) {
  const r = await send('Runtime.evaluate', { expression: o.eval, returnByValue: true, awaitPromise: true });
  console.log('eval:', JSON.stringify(r.result?.value ?? r.exceptionDetails?.text ?? null));
  await sleep(300);
}

const shot = { format: 'png', captureBeyondViewport: Boolean(o.full) };
if (o.clip) { const [x, y, cw, ch] = o.clip.split(',').map(Number); shot.clip = { x, y, width: cw, height: ch, scale: 1 }; }
else if (o.full) {
  const { contentSize } = await send('Page.getLayoutMetrics');
  shot.clip = { x: 0, y: 0, width: contentSize.width, height: contentSize.height, scale: 1 };
}
const { data } = await send('Page.captureScreenshot', shot);
writeFileSync(o.out, Buffer.from(data, 'base64'));
console.log(`${o.out}: ${url}`);
ended = true;
ws.close();
await done(0);
