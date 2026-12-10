#!/usr/bin/env bash
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
#
# Rebuild the whole archive from its files: the sorted 2026 tree, the timeline database, the data exports, the wiki
# and every page, end to end, in the one order that works.
#
# Run after OCR (extract_text.py / ocr_media.py) has filled wbs_timeline.db. 2026/ is the master copy. WBSps.env is a
# drop folder, empty between runs: archive_store.py lays the archive out in it (hard links to the files' homes in
# 2026/) for the stages below, sorts in whatever new material was dropped there, and empties it again at the end.
# Nothing is removed from it unless its bytes are safe in 2026/. The previous Products / Consoles / ADVERTISEMENTS /
# DOCUMENTS / PHOTOS trees are kept aside as _old_<name>_<stamp> and removed only after archive_store.py check passes.
# Then: extract (docs, zips, office, CAD), dates, build.py sorts the tree, notes, previews, OCR re-reads (GPU venv),
# parts lists, registers, rotation, title blocks, the tracer, module extras, wiki, packages, HTML, timeline, folder
# indexes, page chrome and relinking. The pages the site serves are written in place at the WBSps.ca repo root (the
# site: GitHub Pages serves main) by the generators in root mode, through the publishing gate (make_site.py, a
# library now): simulator.html, viewer.html + FILE-TYPES + _catalog/folders, everything.html, index.html,
# PAGES/index.html. There is no site/ copy any more (retired 2026-12-06, tools/REORGANIZE.md step 6). Written
# into the site root since step 6 of tools/REORGANIZE.md: the wiki (make_wiki.py), the timeline (make_timeline.py, the
# timelines repo) and the catalogues the viewer and pages load (drive, hotspots, rotation, traces: --site).
#
# Reads:   WBSps.env (the drop folder) and 2026/ (the archive tree); tools/pipeline/wbs_timeline.db and data/ (links
#          into 2026/timelines); the OCR venv 2026/extractors/ocr_tool/venv-gpu; 2026/extractors (npm build:cad)
# Writes:  2026/ (re-sorted tree, notes, wiki PAGES/, HTML, _catalog/, _traces/, Engineering/IO, CAM, ORCAD ...),
#          wbs_timeline.db, 2026/timelines/data/*.csv|json and timeline.html, tools/pipeline/trace_cad.js|cjs and
#          cam.js (copied from the build:cad output in 2026/timelines/); at the WBSps.ca root, in place and only when
#          changed: simulator.html, viewer.html, FILE-TYPES.md|html, _catalog/folders/, everything.html,
#          _catalog/everything.js, index.html, PAGES/index.html, and the links relink_media.py fixes
# Status:  active; root mode for the generators above since 2026-12-06 (the wiki and timeline still write 2026/)
# Rerun:   yes, it is the rebuild; it moves the old sorted trees aside, rebuilds them and deletes the old ones at the
#          end. Hours. The root pages it writes are rebuilt from data: each generator's --check says first whether
#          someone edited one by hand (carry that edit into its data or template before running this).
# Needs:   python3 (with the user's markdown package for make_html.py), the OCR venv (easyocr, torch, numpy, Pillow,
#          scikit-image, scipy), node + npm (2026/extractors), poppler (pdftoppm, pdftotext), unzip
#
# Usage:
#     tools/pipeline/run_all.sh --help
#     tools/pipeline/run_all.sh --dry-run     # check every script and folder it calls exists; run nothing
#     tools/pipeline/run_all.sh               # the full rebuild (hours)
#
# Tutorial:
#     1. Make sure no OCR pass is still running (stats.py / 2026/status.html shows "running") and that 2026/ is backed up.
#     2. Run with --dry-run: every MISSING line is a step that would fail or be skipped; fix those first.
#     3. Start it in the background with a log: nohup tools/pipeline/run_all.sh > tools/pipeline/logs/run_all.log 2>&1 &
#        and follow the log; stats_loop.sh keeps 2026/status.html fresh meanwhile.
#     4. It stops at the first failing step (set -e); the OCR steps are allowed to fail (|| true). If it stops before
#        the end, the _old_* trees are still in 2026/ and WBSps.env is still full: fix, then run it again.
#     5. At the end it prints "done". `git status` shows the root pages it changed: look at them (qc_links.py
#        --changed, a screenshot), then commit only those paths and push main. Check a 2026 wiki page and the timeline.
#
# Related: tools/pipeline/archive_store.py, tools/pipeline/build.py, tools/pipeline/make_wiki.py,
#          tools/pipeline/page_chrome.py, tools/pipeline/make_site.py (the gate), tools/pipeline/stats_loop.sh,
#          tools/REORGANIZE.md
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
DB="$HERE/wbs_timeline.db"                # a link to 2026/timelines/wbs_timeline.db
STATE="$ROOT/timelines"                   # the pipeline's state: data/, logs/, timeline.html (tools/pipeline links into it)
TOOLS="$(cd "$HERE/.." && pwd)"           # tools/
TOP="$(dirname "$TOOLS")"                 # the WBSps.ca repo root: the site, where the root-mode generators write
OCR_PY="$ROOT/extractors/ocr_tool/venv-gpu/bin/python"   # the OCR venv (2026/extractors; public/extractors links to it)

case "${1:-}" in
  -h|--help) sed -n '2,52p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
  --dry-run)
    bad=0
    for p in "$ROOT" "$DB" "$STATE" "$HERE/data" "$OCR_PY" "$ROOT/extractors/package.json" "$TOOLS/module_extras.py" \
             "$TOOLS/relink_media.py" "$TOOLS/engineering/make_index.py" $(grep -o '"\$HERE/[A-Za-z_0-9]*\.py"' "$0" | tr -d '"' | sed "s|\$HERE|$HERE|" | sort -u); do
      if [ -e "$p" ]; then echo "ok       $p"; else echo "MISSING  $p"; bad=1; fi
    done
    [ -d "$ARCHIVE" ] || echo "note     $ARCHIVE does not exist yet (archive_store.py view makes it)"
    exit "$bad" ;;
  "") ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac

python3 -I "$HERE/archive_store.py" view "$ARCHIVE" "$ROOT" "$DB"   # the archive as it was, from 2026 (new drops are kept)
python3 -I "$HERE/extract_docs.py" "$ARCHIVE" "$DB"
python3 -I "$HERE/unzip_all.py" "$ARCHIVE" "$DB" "$HERE/data/unzipped"   # zip contents (read-only on WBSps.env)
python3 -I "$HERE/extract_office.py" "$ARCHIVE" "$DB"   # WordPerfect, .doc, spreadsheets, web pages, email, text
python3 -I "$HERE/extract_office.py" "$HERE/data/unzipped" "$DB"
python3 -I "$HERE/extract_cad.py" "$ARCHIVE" "$DB"      # text inside DWG/DXF/PCB/BRD/PLT/DSN
python3 -I "$HERE/extract_cad.py" "$HERE/data/unzipped" "$DB"
python3 -I "$HERE/find_dates.py" "$DB"

# keep the previous sorted tree aside instead of deleting it
stamp=$(date +%Y%m%d-%H%M)
for d in Products Consoles ADVERTISEMENTS DOCUMENTS PHOTOS; do   # not Modules: the module repos live in ../Products/Modules (2026/Modules is a link)
  [ -d "$ROOT/$d" ] && mv "$ROOT/$d" "$ROOT/_old_${d}_$stamp"
done

python3 -I "$HERE/build.py" "$ARCHIVE" "$ROOT" "$DB" --apply
# each module folder is its own git repo (WardBeckSystems/MODULES.<CAT>.<Mxxx>): its .git, front page, folder notes,
# RTO.json and plugin crate come back from the previous tree
python3 -I - "$ROOT" "$stamp" <<'EOF'
import glob, os, shutil, sys
root, stamp = sys.argv[1:3]
old = os.path.join(root, f'_old_Modules_{stamp}')
for d in glob.glob(os.path.join(old, '*', '*')):
    new = os.path.join(root, 'Modules', os.path.relpath(d, old))
    for keep in ['.git', '.gitignore', 'README.md', 'RTO.json', 'plugin', 'SOFTWARE/plugin'] + \
            [os.path.relpath(r, d) for r in glob.glob(os.path.join(d, '*', 'README.md'))]:
        src = os.path.join(d, keep)
        if os.path.lexists(src) and not os.path.lexists(os.path.join(new, keep)):
            os.makedirs(os.path.dirname(os.path.join(new, keep)), exist_ok=True)
            shutil.move(src, os.path.join(new, keep))
print('module repos carried over')
EOF
python3 -I "$HERE/make_binders.py" "$ARCHIVE" "$ROOT" "$DB"   # the binder spines: each job on the shelf into the project list, its photos filed

# RTO-144 connection sheets from the previous tree go into the matching new module folders
python3 -I - "$ROOT" "$DB" "$stamp" "$HERE" <<'EOF'
import os, shutil, sqlite3, sys, glob
root, db, stamp, here = sys.argv[1:5]
cat = dict(sqlite3.connect(db).execute('SELECT code, category FROM modules'))
n = 0
old = os.path.join(root, f'_old_Modules_{stamp}')
for f in glob.glob(os.path.join(old, '*', '*', '* - RTO-144 Connections.pdf')) + \
        glob.glob(os.path.join(old, '*', '*', 'PINOUTS', '* - RTO-144 Connections.pdf')):
    code = os.path.relpath(f, old).split(os.sep)[1]
    c = cat.get(code, 'UNSORTED')
    sys.path.insert(0, here)   # build.py lives in tools/pipeline
    sys.argv = ['build.py', '', '', '']
    from build import device_folder
    dst = os.path.join(root, device_folder(code, c), 'PINOUTS')
    os.makedirs(dst, exist_ok=True)
    shutil.copy2(f, dst)
    n += 1
print(n, 'RTO-144 connection sheets placed')
EOF

python3 -I "$HERE/archive_store.py" settle "$ARCHIVE" "$ROOT" "$DB"   # what build.py does not file (H drive, members, inbox ...) back in its home
python3 -I "$HERE/ingest_json.py" "$DB" "$ARCHIVE" "$(dirname "$ROOT")"
python3 -I "$HERE/refresh_notes.py" "$DB" "$ROOT"
python3 -I "$HERE/make_previews.py" "$DB" "$ROOT"
[ -f "$HERE/data/drive_listing.csv" ] && python3 -I "$HERE/make_drive_links.py" "$DB" "$ARCHIVE"   # Google Drive copies to embed (data/drive_listing.csv from drive/drive_listing.gs)
python3 -I "$HERE/make_drive_links.py" "$DB" --site   # root mode: the site's _catalog/drive/ slices, from the table
python3 "$HERE/make_viewer.py" "$ROOT"   # reads 2026; writes viewer.html, FILE-TYPES, _catalog/folders at the root (markdown: no -I)
OCR_GPU=1 "$OCR_PY" "$HERE/bom_ocr.py" "$DB" "$ROOT" || true   # re-read scanned parts lists with word positions
python3 -I "$HERE/make_sections.py" "$DB"   # manual sections, shared boilerplate
python3 -I "$HERE/make_mentions.py" "$DB"   # modules named in other drawings; consoles connected to the modules they show
python3 -I "$HERE/make_consoles.py" "$DB" "$ARCHIVE"   # console lives: re-homed consoles, user consoles from PUBLIC/Members
OCR_GPU=1 "$OCR_PY" "$HERE/hotspots.py" "$DB" "$ROOT" || true   # word positions of module numbers -> viewer hover links
python3 -I "$HERE/hotspots.py" "$DB" --site   # root mode: the site's _catalog/hotspots.js
python3 -I "$HERE/make_bom.py" "$DB" "$STATE"   # parts lists -> bom table, data/bom.csv
python3 -I "$HERE/make_registers.py" "$DB"   # part-number registers and where-used
python3 -I "$HERE/make_dates_infer.py" "$DB"   # date the undated: title blocks, price lists, jobs, documents, similar models, console_lives.json
OCR_GPU=1 "$OCR_PY" "$HERE/audit_rotation.py" "$DB" "$ROOT" || true   # which drawings are on their side (new ones only)
python3 -I "$HERE/make_rotation.py" "$DB"   # show them upright: the audit plus data/rotation_overrides.json
python3 -I "$HERE/make_rotation.py" "$DB" --site   # root mode: the site's _catalog/rotation.js
OCR_GPU=1 "$OCR_PY" "$HERE/reread_turned.py" "$DB" "$ROOT" || true   # turned drawings: title blocks read again upright
python3 -I "$HERE/title_blocks.py" parse "$DB" "$ROOT"   # and parsed again, so the next build names them right
OCR_GPU=1 "$OCR_PY" "$HERE/make_training.py" "$DB" --detect || true   # SVG tracer training set (word boxes for new drawings)
(cd "$ROOT/extractors" && npm run -s build:cad >/dev/null) || true   # the CAD converter (src/traceCad.ts) → trace_cad.js (browser), trace_cad.cjs (command line)
for f in trace_cad.js trace_cad.cjs cam.js; do   # build:cad still writes to 2026/timelines/ (extractors/package.json): bring a newer build here
  if [ -f "$STATE/$f" ] && [ "$STATE/$f" -nt "$HERE/$f" ]; then cp "$STATE/$f" "$HERE/$f"; fi
done
"$OCR_PY" "$HERE/trace_drawings.py" "$DB" 2>&1 | grep -v -i warning || true   # traced SVGs: overlays + centre lines, the data the CAD files are made from
python3 -I "$HERE/trace_drawings.py" "$DB" --site   # root mode: the site's _catalog/traces/ slices
"$OCR_PY" "$HERE/make_curve_notes.py" "$DB" "$ROOT" || true   # beside each traced drawing "<name> (traced).json": its curves, boxes, words, wire groups; a summary in its note
python3 -I "$TOOLS/module_extras.py"   # each module: (EXTRACTED).svg beside traced scans, KICAD/, PINOUTS/, MECHANICAL front panel, RTO.json
python3 -I "$HERE/audio_catalog.py" "$ARCHIVE" "$DB" "$STATE"   # audio -> audio table, data/audio.csv
python3 -I "$HERE/import_orcad.py" "$ARCHIVE" "$ROOT"   # OrCAD schematics, netlists, BOMs -> Engineering/ORCAD (drawn live)
python3 -I "$HERE/import_cam.py" "$ARCHIVE" "$ROOT"   # Gerbers, drill tapes, pen plots -> Engineering/CAM, Engineering/Plots (drawn live)
python3 -I "$HERE/make_io.py" "$DB" "$ROOT"   # inputs / outputs / power read from each device's documents (Engineering/IO)
python3 -I "$HERE/sim_pages.py" "$ROOT"   # a wiki device page for each simulation the database has no page for
python3 -I "$HERE/sim_links.py" "$ROOT"   # device simulations (siumulation-plugins/) <-> wiki device pages
python3 "$HERE/make_wiki.py" "$DB" "$ROOT" "$(dirname "$ROOT")"   # root mode: the site's PAGES/ + Home (.md and .html); also stores modules.name
python3 -I "$HERE/make_packages.py" "$DB" "$ROOT"   # _packages/<code>.zip
python3 -I "$HERE/make_sim.py" "$DB"               # simulator.html at the root
python3 "$HERE/make_wiki.py" "$DB" "$ROOT" "$(dirname "$ROOT")"   # again, now that packages exist
python3 -I "$HERE/make_contents.py" "$DB" "$ROOT"   # every note and device page: its contents in order, as JSON (with the line drawing)
# (make_html.py: make_wiki.py renders each page's .html itself; python3 make_html.py --site re-renders them after a CSS change)
python3 "$HERE/make_timeline.py" "$DB" --root   # data/ + timeline.html in the timelines repo clone (commit + push it, then its gitlink)
python3 -I "$HERE/make_ad_timeline.py" "$ROOT"   # ADVERTISEMENTS/index.html: the ads, brochures and press as a timeline of pictures (ad_dates.json)
python3 -I "$HERE/make_everything.py" "$DB" "$ROOT"   # everything.html + _catalog/everything.js at the root: every distinct archive file
# the landing page index.html at the root, from data (tools/engineering/make_index.py; tools/engineering/index_extra.json
# holds what no other data does). Review `git diff index.html` before committing (Tutorial, step 5)
python3 -I "$TOOLS/engineering/make_index.py"
python3 -I "$HERE/folder_index.py" "$ROOT"   # the working tree: an index.html in every folder that has no page of its own
python3 -I "$HERE/page_chrome.py" "$ROOT"   # the working tree's pages: scanner bar, LIKE.AUDIO link, coffee cup (_catalog/wbs_scan.js)
python3 -I "$HERE/folder_index.py" "$TOP" --tree PAGES   # the root: PAGES/index.html (scoped: never a bare root run)
python3 -I "$HERE/page_chrome.py" "$TOP" --only PAGES/index.html simulator.html viewer.html FILE-TYPES.html everything.html
python3 "$TOOLS/relink_media.py"   # broken links -> where the file lives now (moved media: its WardBeckSystems repo)
# every file in the view and every new drop has its home in 2026 (stops here if one does not), and only then are the
# previous trees removed and WBSps.env emptied
python3 -I "$HERE/archive_store.py" settle "$ARCHIVE" "$ROOT" "$DB"
python3 -I "$HERE/archive_store.py" check "$ARCHIVE" "$ROOT" "$DB"
rm -rf "$ROOT"/_old_*_"$stamp"
python3 -I "$HERE/archive_store.py" clear "$ARCHIVE" "$ROOT" "$DB"
echo "done. Previous trees removed; WBSps.env is empty again."
