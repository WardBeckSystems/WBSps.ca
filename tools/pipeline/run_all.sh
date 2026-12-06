#!/usr/bin/env bash
# Rebuild the sorted 2026 tree, the timeline database, the data exports and the timeline page.
# Run after OCR (extract_text.py / ocr_media.py) has filled wbs_timeline.db.
# 2026/ is the master copy. WBSps.env is a drop folder, empty between runs: archive_store.py lays the archive out in it
# (hard links to the files' homes in 2026/) for the stages below, sorts in whatever new material was dropped there, and
# empties it again at the end. Nothing is removed from it unless its bytes are safe in 2026/.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)                 # .../2026
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
DB="$HERE/wbs_timeline.db"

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
python3 -I - "$ROOT" "$DB" "$stamp" <<'EOF'
import os, shutil, sqlite3, sys, glob
root, db, stamp = sys.argv[1:4]
cat = dict(sqlite3.connect(db).execute('SELECT code, category FROM modules'))
n = 0
old = os.path.join(root, f'_old_Modules_{stamp}')
for f in glob.glob(os.path.join(old, '*', '*', '* - RTO-144 Connections.pdf')) + \
        glob.glob(os.path.join(old, '*', '*', 'PINOUTS', '* - RTO-144 Connections.pdf')):
    code = os.path.relpath(f, old).split(os.sep)[1]
    c = cat.get(code, 'UNSORTED')
    sys.path.insert(0, os.path.join(root, 'timelines'))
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
python3 -I "$HERE/make_viewer.py" "$ROOT"
OCR_GPU=1 "$HERE/../../public/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/bom_ocr.py" "$DB" "$ROOT" || true   # re-read scanned parts lists with word positions
python3 -I "$HERE/make_sections.py" "$DB"   # manual sections, shared boilerplate
python3 -I "$HERE/make_mentions.py" "$DB"   # modules named in other drawings; consoles connected to the modules they show
python3 -I "$HERE/make_consoles.py" "$DB" "$ARCHIVE"   # console lives: re-homed consoles, user consoles from PUBLIC/Members
OCR_GPU=1 "$HERE/../../public/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/hotspots.py" "$DB" "$ROOT" || true   # word positions of module numbers -> viewer hover links
python3 -I "$HERE/make_bom.py" "$DB" "$HERE"   # parts lists -> bom table, data/bom.csv
python3 -I "$HERE/make_registers.py" "$DB"   # part-number registers and where-used
python3 -I "$HERE/make_dates_infer.py" "$DB"   # date the undated: title blocks, price lists, jobs, documents, similar models, console_lives.json
OCR_GPU=1 "$ROOT/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/audit_rotation.py" "$DB" "$ROOT" || true   # which drawings are on their side (new ones only)
python3 -I "$HERE/make_rotation.py" "$DB"   # show them upright: the audit plus data/rotation_overrides.json
OCR_GPU=1 "$ROOT/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/reread_turned.py" "$DB" "$ROOT" || true   # turned drawings: title blocks read again upright
python3 -I "$HERE/title_blocks.py" parse "$DB" "$ROOT"   # and parsed again, so the next build names them right
OCR_GPU=1 "$ROOT/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/make_training.py" "$DB" --detect || true   # SVG tracer training set (word boxes for new drawings)
(cd "$ROOT/extractors" && npm run -s build:cad >/dev/null) || true   # the CAD converter (src/traceCad.ts) → trace_cad.js (browser), trace_cad.cjs (command line)
"$ROOT/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/trace_drawings.py" "$DB" 2>&1 | grep -v -i warning || true   # traced SVGs: overlays + centre lines, the data the CAD files are made from
"$ROOT/extractors/ocr_tool/venv-gpu/bin/python" "$HERE/make_curve_notes.py" "$DB" "$ROOT" || true   # beside each traced drawing "<name> (traced).json": its curves, boxes, words, wire groups; a summary in its note
python3 -I "$ROOT/../tools/module_extras.py"   # each module: (EXTRACTED).svg beside traced scans, KICAD/, PINOUTS/, MECHANICAL front panel, RTO.json
python3 -I "$HERE/audio_catalog.py" "$ARCHIVE" "$DB" "$HERE"   # audio -> audio table, data/audio.csv
python3 -I "$HERE/import_orcad.py" "$ARCHIVE" "$ROOT"   # OrCAD schematics, netlists, BOMs -> Engineering/ORCAD (drawn live)
python3 -I "$HERE/import_cam.py" "$ARCHIVE" "$ROOT"   # Gerbers, drill tapes, pen plots -> Engineering/CAM, Engineering/Plots (drawn live)
python3 -I "$HERE/make_io.py" "$DB" "$ROOT"   # inputs / outputs / power read from each device's documents (Engineering/IO)
python3 -I "$HERE/sim_pages.py" "$ROOT"   # a wiki device page for each simulation the database has no page for
python3 -I "$HERE/sim_links.py" "$ROOT"   # device simulations (siumulation-plugins/) <-> wiki device pages
python3 -I "$HERE/make_wiki.py" "$DB" "$ROOT" "$(dirname "$ROOT")"   # also stores modules.name
python3 -I "$HERE/make_packages.py" "$DB" "$ROOT"   # _packages/<code>.zip
python3 -I "$HERE/make_sim.py" "$DB" "$ROOT"        # simulator.html
python3 -I "$HERE/make_wiki.py" "$DB" "$ROOT" "$(dirname "$ROOT")"   # again, now that packages exist
python3 -I "$HERE/make_contents.py" "$DB" "$ROOT"   # every note and device page: its contents in order, as JSON (with the line drawing)
python3 "$HERE/make_html.py" "$ROOT"   # HTML wiki + index.html in every model / job folder (needs the user's markdown package, so no -I)
python3 -I "$HERE/make_timeline.py" "$DB" "$HERE"
python3 -I "$HERE/make_ad_timeline.py" "$ROOT"   # ADVERTISEMENTS/index.html: the ads, brochures and press as a timeline of pictures (ad_dates.json)
python3 -I "$HERE/make_everything.py" "$DB" "$ROOT"   # everything.html: every distinct archive file
# landing page 2026/index.html is owned by the Engineering tools (another session); refresh it if present
[ -f "$ROOT/Engineering/_tools/make_index.py" ] && python3 -I "$ROOT/Engineering/_tools/make_index.py" "$ROOT"
python3 -I "$HERE/folder_index.py" "$ROOT"   # an index.html in every folder that has no page of its own
python3 -I "$HERE/page_chrome.py" "$ROOT"   # every page: scanner bar, LIKE.AUDIO link, coffee cup (_catalog/wbs_scan.js)
python3 "$(dirname "$ROOT")/tools/relink_media.py"   # broken links -> where the file lives now (moved media: its WardBeckSystems repo)
python3 -I "$HERE/make_site.py" "$ROOT" "$(dirname "$ROOT")/site"   # the public GitHub Pages copy: pages + meta links, no scans, nothing private
# every file in the view and every new drop has its home in 2026 (stops here if one does not), and only then are the
# previous trees removed and WBSps.env emptied
python3 -I "$HERE/archive_store.py" settle "$ARCHIVE" "$ROOT" "$DB"
python3 -I "$HERE/archive_store.py" check "$ARCHIVE" "$ROOT" "$DB"
rm -rf "$ROOT"/_old_*_"$stamp"
python3 -I "$HERE/archive_store.py" clear "$ARCHIVE" "$ROOT" "$DB"
echo "done. Previous trees removed; WBSps.env is empty again."
