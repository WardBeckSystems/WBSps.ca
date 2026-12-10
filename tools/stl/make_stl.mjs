#!/usr/bin/env node
// Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
/**
 * STL files of the modules: <module repo>/MECHANICAL/<Mxxx>.stl from its <Mxxx>.model.json.
 *
 * tools/module_models.py writes a 3-D model description (<Mxxx>.model.json) into each module repo's MECHANICAL/
 * folder. This builds each one into a mesh with the same builder the site's STL viewer uses (module_model.js, with
 * three.js) and writes it as a binary STL beside the JSON. The module repos are found with tools/wbs_home.py (every
 * clone named MODULES.*, wherever it is nested), never by a hand-built path.
 *
 * Reads:   every MODULES.* clone's MECHANICAL/*.model.json (clones from tools/wbs_home.py repos());
 *          the builder tools/stl/module_model.js (beside this file; the STL viewer 2026/stl.html imports it too)
 * Writes:  <module repo>/MECHANICAL/<Mxxx>.stl
 * Status:  active (run after tools/module_models.py)
 * Rerun:   safe, overwrites the .stl files
 * Needs:   Node 18+, python3 (for tools/wbs_home.py), three.js: cd tools/stl && npm install
 *
 * Usage:
 *     node tools/stl/make_stl.mjs --help
 *     node tools/stl/make_stl.mjs --dry-run [Mxxx ...]   # list the STL files it would write, build nothing
 *     node tools/stl/make_stl.mjs [Mxxx ...]             # no module numbers: every module with a model JSON
 *
 * Tutorial:
 *     1. Once: cd tools/stl && npm install (three 0.170.0, from package.json).
 *     2. Run python3 tools/module_models.py first, so each module has its <Mxxx>.model.json.
 *     3. Run with --dry-run, then without; it prints the STL count and the triangles in all.
 *     4. Open an STL (or the site's STL viewer) to check it, then commit the .stl in each module repo.
 *
 * Related: tools/stl/module_model.js, tools/module_models.py, tools/wbs_home.py
 */
import fs from 'node:fs';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath, pathToFileURL } from 'node:url';

const here = path.dirname(fileURLToPath(import.meta.url));
const root = path.resolve(here, '..', '..');
const BUILDER = path.join(here, 'module_model.js');

/** {repo name: absolute folder} of every clone, from tools/wbs_home.py. */
function repos() {
  const py = 'import json, sys; sys.path.insert(0, sys.argv[1]); import wbs_home; print(json.dumps(wbs_home.repos()))';
  return JSON.parse(execFileSync('python3', ['-c', py, path.join(root, 'tools')], { encoding: 'utf8' }));
}

async function main() {
  const args = process.argv.slice(2);
  if (args.includes('--help') || args.includes('-h')) {
    console.log(fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').match(/\/\*\*([\s\S]*?)\*\//)[1].replace(/^ \* ?/gm, ''));
    return;
  }
  const dry = args.includes('--dry-run');
  const want = new Set(args.filter((a) => !a.startsWith('-')));
  let THREE, buildModule, toSTL;
  if (!dry) {
    THREE = await import('three');
    ({ buildModule, toSTL } = await import(pathToFileURL(BUILDER).href));
  }
  let made = 0, tris = 0;
  const all = repos();
  for (const repo of Object.keys(all).filter((d) => d.startsWith('MODULES.')).sort()) {
    const mech = path.join(all[repo], 'MECHANICAL');
    if (!fs.existsSync(mech)) continue;
    for (const f of fs.readdirSync(mech).filter((f) => f.endsWith('.model.json'))) {
      const model = JSON.parse(fs.readFileSync(path.join(mech, f), 'utf8'));
      if (want.size && !want.has(model.module)) continue;
      const out = path.join(mech, `${model.module}.stl`);
      made++;
      if (dry) { console.log(`would write ${path.relative(root, out)}`); continue; }
      const buf = toSTL(THREE, buildModule(THREE, model), model.module);
      fs.writeFileSync(out, Buffer.from(buf));
      tris += new DataView(buf).getUint32(80, true);
    }
  }
  console.log(dry ? `${made} STL files (dry run, nothing written)` : `${made} STL files, ${tris.toLocaleString()} triangles`);
}

main().catch((e) => { console.error(e); process.exit(1); });
