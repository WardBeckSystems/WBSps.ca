#!/usr/bin/env node
/**
 * Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
 *
 * trace_cad.cjs: turns the tracer's SVGs into CAD files on the command line (DXF, KiCad schematic, DWG).
 *
 * GENERATED: an esbuild bundle of 2026/extractors/scripts/traceCadCli.ts + src/traceCad.ts (`npm run build:cad` in
 * 2026/extractors). Edit the TypeScript, not this file; a rebuild replaces this header. Note: build:cad writes to
 * 2026/timelines/, not here; run_all.sh copies the result into tools/pipeline/.
 * For one traced .svg or a folder of them it writes, beside them or in --out DIR, a DXF (--dxf, R12, millimetres by
 * the sheet size letter), a KiCad schematic (--kicad), or by default whichever suits the drawing type (mechanical ->
 * DXF, electrical -> KiCad); with ODAFileConverter on the PATH each DXF also becomes a DWG. --pairs FILE.json takes
 * [[svg, out], ...] and writes each out file (DXF or .kicad_sch by its extension) when the SVG is newer.
 *
 * Reads:   traced SVGs (2026/_traces/*.svg); --pairs JSON
 * Writes:  .dxf / .kicad_sch / .dwg files (beside the SVGs, in --out DIR, or at each pair's path)
 * Status:  library (run by trace_drawings.py with --pairs --dxf; used by tools/module_extras.py)
 * Rerun:   safe: --pairs skips outputs newer than their SVG; otherwise files are overwritten.
 * Needs:   node; ODAFileConverter (optional, for DWG)
 *
 * Usage:
 *     node tools/pipeline/trace_cad.cjs 2026/_traces/abcd1234abcd1234.svg --out /tmp/cad --dxf --kicad
 *     node tools/pipeline/trace_cad.cjs --pairs pairs.json --dxf
 *
 * Tutorial:
 *     1. To change the CAD output, edit 2026/extractors/src/traceCad.ts and run `npm run build:cad` there.
 *     2. Copy 2026/timelines/trace_cad.cjs (and trace_cad.js) into tools/pipeline/ (run_all.sh does this).
 *     3. Try one SVG with --out into a scratch folder and open the DXF / .kicad_sch.
 *
 * Related: tools/pipeline/trace_drawings.py, tools/pipeline/trace_cad.js, tools/pipeline/trace_svg.cjs, tools/module_extras.py
 */
"use strict";
var __create = Object.create;
var __defProp = Object.defineProperty;
var __getOwnPropDesc = Object.getOwnPropertyDescriptor;
var __getOwnPropNames = Object.getOwnPropertyNames;
var __getProtoOf = Object.getPrototypeOf;
var __hasOwnProp = Object.prototype.hasOwnProperty;
var __copyProps = (to, from, except, desc) => {
  if (from && typeof from === "object" || typeof from === "function") {
    for (let key of __getOwnPropNames(from))
      if (!__hasOwnProp.call(to, key) && key !== except)
        __defProp(to, key, { get: () => from[key], enumerable: !(desc = __getOwnPropDesc(from, key)) || desc.enumerable });
  }
  return to;
};
var __toESM = (mod, isNodeMode, target) => (target = mod != null ? __create(__getProtoOf(mod)) : {}, __copyProps(
  // If the importer is in node compatibility mode or this is not an ESM
  // file that has been converted to a CommonJS file using a Babel-
  // compatible transform (i.e. "__esModule" has not been set), then set
  // "default" to the CommonJS "module.exports" for node compatibility.
  isNodeMode || !mod || !mod.__esModule ? __defProp(target, "default", { value: mod, enumerable: true }) : target,
  mod
));

// scripts/traceCadCli.ts
var fs = __toESM(require("node:fs"), 1);
var path = __toESM(require("node:path"), 1);
var import_node_child_process = require("node:child_process");

// src/traceCad.ts
var ELECTRICAL = /* @__PURE__ */ new Set(["01", "02", "09"]);
var MECHANICAL = /* @__PURE__ */ new Set(["03"]);
var SHEET_MM = { A: 279.4, B: 431.8, C: 558.8, D: 863.6 };
var unescape = (s) => s.replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, "&");
var attr = (tag, name) => {
  const m = tag.match(new RegExp(`\\s${name}="([^"]*)"`));
  return m ? unescape(m[1]) : "";
};
function parseTrace(svg) {
  const root = (svg.match(/<svg\b[^>]*>/) || [""])[0];
  const vb = attr(root, "viewBox").split(/\s+/).map(Number);
  const t = {
    W: vb[2] || 1,
    H: vb[3] || 1,
    number: attr(root, "data-number"),
    title: attr(root, "data-title"),
    dtype: attr(root, "data-dtype"),
    size: attr(root, "data-size"),
    rotate: +attr(root, "data-rotate") || 0,
    lines: [],
    outlines: [],
    blocks: [],
    words: []
  };
  for (const m of svg.matchAll(/<path class="(line|text|tb)" d="([^"]*)"/g)) t.outlines.push({ cls: m[1], d: m[2] });
  for (const m of svg.matchAll(/<path class="cl-(line|text|tb)" d="([^"]*)"/g)) {
    for (const part of m[2].split("M")) {
      const pts = part.split("L").map((p) => p.trim().split(/\s+/).map(Number)).filter((p) => p.length === 2 && !isNaN(p[0]));
      if (pts.length >= 2) t.lines.push({ cls: m[1], pts });
    }
  }
  for (const m of svg.matchAll(/<rect class="block"[^>]*>/g)) {
    const x = +attr(m[0], "x"), y = +attr(m[0], "y");
    t.blocks.push([x, y, x + +attr(m[0], "width"), y + +attr(m[0], "height")]);
  }
  for (const m of svg.matchAll(/<text class="ocr"([^>]*)>([^<]*)<\/text>/g)) {
    const x = +attr(m[0], "x"), y = +attr(m[0], "y"), fs2 = +attr(m[0], "font-size"), w = +attr(m[0], "textLength");
    t.words.push({ x0: x, y0: y - fs2 / 0.9, x1: x + w, y1: y, text: unescape(m[2]) });
  }
  return t;
}
var mmPerPx = (t) => (SHEET_MM[t.size] || SHEET_MM.B) / Math.max(t.W, t.H);
var fileName = (t) => (t.number || "drawing").replace(/[^\w .-]+/g, "_");
function outlineRings(d) {
  const rings = [], tok = d.match(/[MLQZ]|-?\d*\.?\d+/g) || [];
  let ring = [], cmd = "", i = 0;
  while (i < tok.length) {
    if (/[MLQZ]/.test(tok[i])) cmd = tok[i++];
    if (cmd === "M") {
      if (ring.length > 2) rings.push(ring);
      ring = [[+tok[i], +tok[i + 1]]];
      i += 2;
      cmd = "L";
    } else if (cmd === "L") {
      ring.push([+tok[i], +tok[i + 1]]);
      i += 2;
    } else if (cmd === "Q") {
      ring.push([+tok[i + 2], +tok[i + 3]]);
      i += 4;
    } else if (cmd === "Z") {
      if (ring.length > 2) rings.push(ring);
      ring = [];
      cmd = "";
    } else i++;
  }
  if (ring.length > 2) rings.push(ring);
  return rings;
}
function toDxf(t) {
  const k = mmPerPx(t), r2 = (v) => String(+v.toFixed(2));
  const X = (x) => r2(x * k), Y = (y) => r2((t.H - y) * k);
  const out2 = [];
  const g = (code, v) => out2.push(String(code), String(v));
  const LAYERS = [["LINE", 7], ["LETTERING", 3], ["TITLEBLOCK", 5], ["BLOCKS", 2], ["OCRTEXT", 1]];
  const layerOf = { line: "LINE", text: "LETTERING", tb: "TITLEBLOCK" };
  g(0, "SECTION");
  g(2, "HEADER");
  g(9, "$ACADVER");
  g(1, "AC1009");
  g(9, "$INSUNITS");
  g(70, 4);
  g(9, "$EXTMIN");
  g(10, 0);
  g(20, -20);
  g(9, "$EXTMAX");
  g(10, X(t.W));
  g(20, Y(0));
  g(0, "ENDSEC");
  g(0, "SECTION");
  g(2, "TABLES");
  g(0, "TABLE");
  g(2, "LAYER");
  g(70, LAYERS.length);
  for (const [name, colour] of LAYERS) {
    g(0, "LAYER");
    g(2, name);
    g(70, 0);
    g(62, colour);
    g(6, "CONTINUOUS");
  }
  g(0, "ENDTAB");
  g(0, "ENDSEC");
  g(0, "SECTION");
  g(2, "ENTITIES");
  const poly = (layer, pts, closed = false) => {
    if (pts.length === 2 && !closed) {
      g(0, "LINE");
      g(8, layer);
      g(10, X(pts[0][0]));
      g(20, Y(pts[0][1]));
      g(11, X(pts[1][0]));
      g(21, Y(pts[1][1]));
      return;
    }
    g(0, "POLYLINE");
    g(8, layer);
    g(66, 1);
    g(70, closed ? 1 : 0);
    for (const [x, y] of pts) {
      g(0, "VERTEX");
      g(10, X(x));
      g(20, Y(y));
    }
    g(0, "SEQEND");
    g(8, layer);
  };
  const text = (layer, x, y, h, s) => {
    g(0, "TEXT");
    g(8, layer);
    g(10, x);
    g(20, y);
    g(40, h.toFixed(2));
    g(1, s.replace(/[\r\n]+/g, " "));
  };
  for (const l of t.lines) poly(layerOf[l.cls], l.pts);
  if (!t.lines.length) for (const o of t.outlines) for (const ring of outlineRings(o.d)) poly(layerOf[o.cls], ring, true);
  for (const [x0, y0, x1, y1] of t.blocks) poly("BLOCKS", [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], true);
  for (const w of t.words) text("OCRTEXT", X(w.x0), Y(w.y1), Math.max(0.5, (w.y1 - w.y0) * k * 0.8), w.text);
  text("TITLEBLOCK", "0", "-8", 3.5, `${t.number} ${t.title}`.trim());
  text("TITLEBLOCK", "0", "-13", 2, "Traced from the Ward-Beck archive scan (WBSps.ca)");
  g(0, "ENDSEC");
  g(0, "EOF");
  return out2.join("\n") + "\n";
}
var uuid = () => globalThis.crypto && "randomUUID" in globalThis.crypto ? globalThis.crypto.randomUUID() : "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx".replace(/[xy]/g, (c) => {
  const r = Math.random() * 16 | 0;
  return (c === "x" ? r : r & 3 | 8).toString(16);
});
var q = (s) => '"' + s.replace(/\\/g, "\\\\").replace(/"/g, '\\"') + '"';
function toKicadSch(t) {
  const k = mmPerPx(t), G = 1.27, snap = (v) => Math.round(v / G) * G;
  const xy = (x, y) => [+(10 + x * k).toFixed(3), +(10 + y * k).toFixed(3)];
  const pw = +(t.W * k + 20).toFixed(2), ph = +(t.H * k + 30).toFixed(2);
  const out2 = [
    `(kicad_sch (version 20231120) (generator "wbsps_tracer") (generator_version "1") (uuid "${uuid()}")`,
    `  (paper "User" ${pw} ${ph})`,
    `  (title_block (title ${q(t.title || t.number)}) (company "Ward-Beck Systems") (comment 1 ${q("Drawing " + t.number)}) (comment 2 "Traced from the archive scan: redraw with symbols over it"))`,
    "  (lib_symbols)"
  ];
  const words = t.words.length > 0;
  for (const l of t.lines) {
    if (words && l.cls === "text") continue;
    const p = l.pts.map(([x, y]) => xy(x, y));
    if (l.cls === "line" && p.length === 2) {
      let [[x0, y0], [x1, y1]] = p;
      const flat = Math.abs(y0 - y1) < 0.5, tall = Math.abs(x0 - x1) < 0.5;
      if ((flat || tall) && Math.hypot(x1 - x0, y1 - y0) >= 5 * G) {
        if (tall) {
          x0 = x1 = snap((x0 + x1) / 2);
          y0 = snap(y0);
          y1 = snap(y1);
        } else {
          y0 = y1 = snap((y0 + y1) / 2);
          x0 = snap(x0);
          x1 = snap(x1);
        }
        out2.push(`  (wire (pts (xy ${x0.toFixed(2)} ${y0.toFixed(2)}) (xy ${x1.toFixed(2)} ${y1.toFixed(2)})) (stroke (width 0) (type default)) (uuid "${uuid()}"))`);
        continue;
      }
    }
    out2.push(`  (polyline (pts ${p.map(([x, y]) => `(xy ${x} ${y})`).join(" ")}) (stroke (width ${l.cls === "line" ? 0.15 : 0.1}) (type default)) (uuid "${uuid()}"))`);
  }
  for (const [x0, y0, x1, y1] of t.blocks) {
    const [a, b] = xy(x0, y0), [c, d] = xy(x1, y1);
    out2.push(`  (rectangle (start ${a} ${b}) (end ${c} ${d}) (stroke (width 0.25) (type default)) (fill (type none)) (uuid "${uuid()}"))`);
  }
  for (const w of t.words) {
    const [a, b] = xy(w.x0, w.y1), sz = Math.max(0.6, +((w.y1 - w.y0) * k * 0.8).toFixed(2));
    out2.push(`  (text ${q(w.text)} (exclude_from_sim no) (at ${a} ${b} 0) (effects (font (size ${sz} ${sz})) (justify left bottom)) (uuid "${uuid()}"))`);
  }
  out2.push(`  (text ${q(`${t.number} ${t.title}`.trim())} (exclude_from_sim no) (at 10 ${+(t.H * k + 20).toFixed(2)} 0) (effects (font (size 2.54 2.54)) (justify left bottom)) (uuid "${uuid()}"))`);
  out2.push('  (sheet_instances (path "/" (page "1")))', ")");
  return out2.join("\n") + "\n";
}
function convert(svg) {
  const t = parseTrace(svg);
  if (!t.lines.length) return null;
  if (MECHANICAL.has(t.dtype)) return { ext: "dxf", what: "DXF (AutoCAD)", mime: "application/dxf", text: toDxf(t), name: fileName(t) + ".dxf" };
  if (ELECTRICAL.has(t.dtype)) return { ext: "kicad_sch", what: "KiCad schematic", mime: "text/plain", text: toKicadSch(t), name: fileName(t) + ".kicad_sch" };
  return null;
}

// scripts/traceCadCli.ts
var args = process.argv.slice(2);
var flag = (f) => args.includes(f);
var outAt = args.indexOf("--out");
var out = outAt >= 0 ? args[outAt + 1] : "";
var pairsAt = args.indexOf("--pairs");
var src = args.find((a, i) => !a.startsWith("--") && !(outAt >= 0 && i === outAt + 1) && !(pairsAt >= 0 && i === pairsAt + 1));
if (pairsAt >= 0) {
  const pairs = JSON.parse(fs.readFileSync(args[pairsAt + 1], "utf8"));
  let made = 0;
  for (const [svgPath, outPath] of pairs) {
    if (!fs.existsSync(svgPath)) continue;
    if (fs.existsSync(outPath) && fs.statSync(outPath).mtimeMs >= fs.statSync(svgPath).mtimeMs) continue;
    const t = parseTrace(fs.readFileSync(svgPath, "utf8"));
    if (!t.lines.length && !t.outlines.length) continue;
    fs.writeFileSync(outPath, outPath.endsWith(".kicad_sch") ? toKicadSch(t) : toDxf(t));
    made++;
  }
  console.log(`${made} CAD files written beside their drawings (${pairs.length} traced)`);
  process.exit(0);
}
if (!src) {
  console.error("usage: node trace_cad.cjs <traced .svg | folder> [--out DIR] [--dxf] [--kicad]");
  process.exit(2);
}
var files = fs.statSync(src).isDirectory() ? fs.readdirSync(src).filter((f) => f.endsWith(".svg")).map((f) => path.join(src, f)) : [src];
var oda = (() => {
  try {
    return (0, import_node_child_process.execFileSync)("which", ["ODAFileConverter"]).toString().trim();
  } catch {
    return "";
  }
})();
var n = 0;
for (const f of files) {
  const svg = fs.readFileSync(f, "utf8");
  const dir = out || path.dirname(f), base = path.basename(f, ".svg");
  const made = [];
  if (flag("--dxf") || flag("--kicad")) {
    const t = parseTrace(svg);
    if (!t.lines.length) continue;
    if (flag("--dxf")) made.push([base + ".dxf", toDxf(t)]);
    if (flag("--kicad")) made.push([base + ".kicad_sch", toKicadSch(t)]);
  } else {
    const c = convert(svg);
    if (c) made.push([base + "." + c.ext, c.text]);
  }
  fs.mkdirSync(dir, { recursive: true });
  for (const [name, text] of made) {
    fs.writeFileSync(path.join(dir, name), text);
    n++;
    if (oda && name.endsWith(".dxf")) {
      const a = fs.mkdtempSync(path.join(dir, ".dxf-")), b = fs.mkdtempSync(path.join(dir, ".dwg-"));
      fs.copyFileSync(path.join(dir, name), path.join(a, name));
      (0, import_node_child_process.execFileSync)(oda, [a, b, "ACAD2018", "DWG", "0", "1"]);
      for (const d of fs.readdirSync(b)) if (d.endsWith(".dwg")) fs.renameSync(path.join(b, d), path.join(dir, d));
      fs.rmSync(a, { recursive: true });
      fs.rmSync(b, { recursive: true });
    }
  }
}
console.log(`${n} CAD files from ${files.length} traced drawings${oda ? " (and DWGs)" : ""}`);
