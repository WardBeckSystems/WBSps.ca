#!/usr/bin/env node
/**
 * Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
 *
 * trace_svg.cjs: the drawing tracer's batch worker, so trace_drawings.py can turn ink-on-paper sheets into layered SVG.
 *
 * trace_drawings.py starts it once and feeds it jobs on stdin, one JSON per line: {raw, w, h, out, dtype,
 * text: [[x0,y0,x1,y1], ...], title_block: [x0,y0,x1,y1] | null}, where raw is 1 byte per pixel (0 = ink, 255 = paper,
 * already upright with the scanner's edges cleared). The sheet is traced with the extractor suite's line-art preset
 * (imagetracerjs; finer for -06- / -07- layouts) and every ink path is sorted by where it lies: inside a lettering box
 * -> class "text", inside the title block -> class "tb", the rest -> class "line"; one <path> per class. stdout: one
 * line per job, {out, paths, line, text, tb, bytes} or {out, error}. The raw file is deleted after each job.
 *
 * Reads:   jobs on stdin; each job's raw file; imagetracerjs from 2026/extractors/node_modules
 * Writes:  each job's out SVG (2026/_traces/<sha16>.svg); deletes the raw temp file
 * Status:  library (a worker process started by trace_drawings.py)
 * Rerun:   safe: each job overwrites its own SVG.
 * Needs:   node; npm install in 2026/extractors (imagetracerjs)
 *
 * Usage:
 *     node tools/pipeline/trace_svg.cjs < jobs.jsonl          (trace_drawings.py does this; one JSON job per line)
 *
 * Tutorial:
 *     1. You do not run it by hand: trace_drawings.py starts it. To test a change, run trace_drawings.py with
 *        --only <path part> --limit 3.
 *     2. If it fails with "Cannot find module", run npm install in 2026/extractors.
 *     3. Look at the SVGs in 2026/_traces/ in the viewer: line work, lettering and title block in their own colours.
 *
 * Related: tools/pipeline/trace_drawings.py, tools/pipeline/trace_cad.cjs
 */
const fs = require('fs');
const path = require('path');
const readline = require('readline');
const ImageTracer = require(path.join(__dirname, '..', '..', '2026', 'extractors', 'node_modules', 'imagetracerjs'));   // this file: tools/pipeline

const LINE_ART = {
  ltres: 1, qtres: 1, pathomit: 12, rightangleenhance: true, colorsampling: 0, numberofcolors: 2,
  pal: [{ r: 0, g: 0, b: 0, a: 255 }, { r: 255, g: 255, b: 255, a: 255 }], mincolorratio: 0, colorquantcycles: 1,
  blurradius: 0, blurdelta: 20, linefilter: true, strokewidth: 0, roundcoords: 0, scale: 1, viewbox: true, desc: false,
  lcpr: 0, qcpr: 0, layering: 0,
};
const LAYOUT = { ...LINE_ART, ltres: 0.5, qtres: 0.5, pathomit: 6 };

function trace(job) {
  const g = fs.readFileSync(job.raw), n = job.w * job.h;
  const data = new Uint8ClampedArray(n * 4);
  for (let i = 0; i < n; i++) { data[i * 4] = data[i * 4 + 1] = data[i * 4 + 2] = g[i]; data[i * 4 + 3] = 255; }
  const opts = ImageTracer.checkoptions({ ...(job.dtype === '06' || job.dtype === '07' ? LAYOUT : LINE_ART) });
  const td = ImageTracer.imagedataToTracedata({ width: job.w, height: job.h, data }, opts);
  const ink = td.palette.findIndex(c => c.r < 128);
  const W = job.w, H = job.h, pad = 3;
  const inside = (bb, [x0, y0, x1, y1]) => bb[0] >= x0 * W - pad && bb[1] >= y0 * H - pad && bb[2] <= x1 * W + pad && bb[3] <= y1 * H + pad;
  const groups = { line: [], text: [], tb: [] };
  const layer = td.layers[ink] || [];
  for (let p = 0; p < layer.length; p++) {
    if (layer[p].isholepath) continue;
    const s = ImageTracer.svgpathstring(td, ink, p, opts);
    if (!s) continue;
    const d = s.match(/ d="([^"]*)"/)[1].trim().replace(/ ?([MLQZ]) ?/g, '$1');   // "M 491 0 L 492 70" → "M491 0L492 70"
    const bb = layer[p].boundingbox;
    const cls = job.text.some(b => inside(bb, b)) ? 'text' : job.title_block && inside(bb, job.title_block) ? 'tb' : 'line';
    groups[cls].push(d);
  }
  // one <path> per class: smaller, and the viewer colours each class on its own
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" data-traced="Ward-Beck drawing tracer (imagetracerjs line art)">` +
    Object.entries(groups).filter(([, ds]) => ds.length).map(([c, ds]) => `<path class="${c}" d="${ds.join('')}"/>`).join('') + '</svg>';
  fs.mkdirSync(path.dirname(job.out), { recursive: true });
  fs.writeFileSync(job.out, svg);
  return { out: job.out, paths: groups.line.length + groups.text.length + groups.tb.length, line: groups.line.length,
           text: groups.text.length, tb: groups.tb.length, bytes: svg.length };
}

readline.createInterface({ input: process.stdin }).on('line', l => {
  if (!l.trim()) return;
  const job = JSON.parse(l);
  let r;
  try { r = trace(job); } catch (e) { r = { out: job.out, error: String(e) }; }
  try { fs.unlinkSync(job.raw); } catch {}
  process.stdout.write(JSON.stringify(r) + '\n');
});
