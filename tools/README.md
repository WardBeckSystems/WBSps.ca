# tools

Everything that builds the WBSps.ca site and its repositories lives here (user, 2026-12-06: "anything used to build the
site needs to be there with a readme about what it does and what it did"). This README is written by
`tools/make_tools_readme.py` from each tool's own tutorial docstring and its git history: run it again after adding or
changing a tool (`python3 tools/make_tools_readme.py`).

## Start here

- **The site is the repository root** (GitHub Pages serves `main`). Rules for where things live and how outputs are made:
  [RULEBOOK.md](../RULEBOOK.md); the reorganisation plan: [REORGANIZE.md](REORGANIZE.md).
- **Every repository's clone** is under `WBSps.ca/Github.WardBeckSystems/`, nested by family (`MODULES/<CAT>/…`,
  `CONSOLE/…`, `SUBASSEMBLY/…`). Tools find a clone with [`wbs_home.py`](wbs_home.py) (`repo_dir(name)`), never by a
  hand-built path. A module's folders: [`module_layout.py`](module_layout.py).
- **The pipeline** ([tools/pipeline/](#tools-pipeline)) keeps its state in the untracked `2026/timelines/` (its
  `data/`, `logs/`, `drive/` and `wbs_timeline.db` here are links there); `run_all.sh` runs it end to end.
- **Every tool answers `--help`.** Anything that writes says so under *Writes*; most take `--dry-run` first.
  Commit with explicit paths only (other sessions share the index).
- **Status:** *active* — use it; *library* — imported by other tools; *runtime* — served on the site;
  *one-off* — a finished migration, kept as the record of what was done; *broken* — needs work before use.


182 tools: 116 active · 38 one-off · 15 library · 9 runtime · 3 — · 1 broken.

## Contents

- [tools/](#tools)
- [tools/pipeline/](#tools-pipeline)
- [tools/engineering/](#tools-engineering)
- [tools/simulation/](#tools-simulation)
- [tools/shuffler_sidecars/](#tools-shuffler-sidecars)
- [tools/stl/](#tools-stl)
- [Tutorials](#tutorials): every tool, how to use it

## tools/

Site, wiki, repo and archive tools: each reads the data (catalogues, the repos, the inventory) and writes pages, READMEs, symbols or repos. Most write in place and can be re-run.

| Tool | Status | Purpose | Result | History |
|---|---|---|---|---|
| [`apply_audit.py`](#t-tools-apply-audit-py) | active | Apply the picture audit (tools/audit_images.py) to the repo clones: the highest resolution wins, then the sharpest. | in each repo clone: pictures removed or replaced, notes moved or extended, one commit, a push | 3 commits, 2026-11-26 – 2026-12-06 |
| [`apply_dwg_names.py`](#t-tools-apply-dwg-names-py) | active | Put the drawing number in every drawing's file name as [DWG ##-###-##-###], the sign that the file is a drawing. | tools/dwg_renames.tsv (the plan, also on --dry-run); the renamed files in the clones; rewritten pages in the clones and in PAGES/; tools/dwg_touched.txt (every file changed, for each repo's commit) | 3 commits, 2026-11-27 – 2026-12-06 |
| [`apply_module_moves.py`](#t-tools-apply-module-moves-py) | active | Make the archive pipeline follow moved module files: every path that named a moved file names its new place. | the database rows, 2026/_catalog/drive/*.json and traces/*.json, the text files under 2026/ (in place) | 3 commits, 2026-11-25 – 2026-12-06 |
| [`audit_dwg_numbers.py`](#t-tools-audit-dwg-numbers-py) | active | Audit whether every schematic and mechanical drawing carries its drawing number in its name as [DWG ##-###-##-###]. | tools/dwg_number_audit.tsv (one row per drawing), tools/DWG-NUMBER-AUDIT.md (summary and lists) | 3 commits, 2026-11-27 – 2026-12-06 |
| [`audit_images.py`](#t-tools-audit-images-py) | active | Find thumbnails and duplicate pictures, and say which copy wins: the highest resolution, then the sharpest. | OUT_DIR/audit.json (every group, winner first), OUT_DIR/losers.tsv (loser, winner, kind, loser_in, winner_in), OUT_DIR/similar.tsv (look-alikes kept apart), OUT_DIR/index.html (the report, thumbnails of each group side by side), OUT_DIR/thumbs/, OUT_DIR/cache.json (the measurements, keyed by path, size and mtime) | 3 commits, 2026-11-26 – 2026-12-06 |
| [`audit_site.py`](#t-tools-audit-site-py) | active | Check that the links and sub-links of WBSps.ca work, offline on disk and politely on the live site. | OUT/audit.json (everything), OUT/report.html (the report); default OUT is logs/site_audit/ | 3 commits, 2026-11-26 – 2026-12-06 |
| [`build_plugins.py`](#t-tools-build-plugins-py) | active | Build, test and deploy every module plugin, then prove REAPER boots and loads each one. | each crate's target/ (cargo), ~/.vst3/<crate>.vst3 and ~/.clap/<crate>.clap (replaced), a temporary REAPER project and script (removed after) | 6 commits, 2026-11-26 – 2026-12-06 |
| [`create_module_repos.sh`](#t-tools-create-module-repos-sh) | one-off | Make every module folder of the old 2026/Modules/<CATEGORY>/<Mxxx> layout its own GitHub repo, MODULES.<CAT>.<Mxxx>. | a git repo in each module folder, the GitHub repos, .gitmodules + submodule links in WBSps.ca (committed and pushed), logs/create_module_repos.log | 2 commits, 2026-11-25 – 2026-12-06 |
| [`create_repos.py`](#t-tools-create-repos-py) | active | Create the queued WardBeckSystems repos on GitHub and push their local clones, one at a time. | the GitHub repos (gh repo create), each clone's origin remote and its push, "done" marks in the queue | 3 commits, 2026-11-27 – 2026-12-06 |
| [`deploy.sh`](#t-tools-deploy-sh) | active | Deploy the XTM console to its web host in one step, then check that the public sites still answer. | the XTM's version bump (package.json), its build, the files on the FTP site; logs/smoke_test.log | 3 commits, 2026-11-22 – 2026-12-06 |
| [`disperse_documents.py`](#t-tools-disperse-documents-py) | one-off | Empty the DOCUMENTS repo: every file moved into the repo it is about (user, 2026-12-06: "i want it emptied and all the shmooo inside dispersed to the repo of meningfulness"). | the files moved into the clones, committed (explicit paths) and pushed, in commits under 1.5 GB; new job clones + tools/repo_queue.json entries; _catalog/documents_dispersed.tsv (old path -> repo, path); _catalog/moved/ (viewer: DOCUMENTS/<old path> -> the clone path); the site's github.com/…/DOCUMENTS links | 1 commit, 2026-12-06 – 2026-12-06 |
| [`disperse_engineering.py`](#t-tools-disperse-engineering-py) | one-off | Empty the site's Engineering/ folder into the repos the files are about (user, 2026-12-06: "clean this folder out ... move accordingly delete when done"). | the clones (files moved / replaced), committed with explicit paths and pushed; the Trash + tools/trash_log.csv; _catalog/engineering_dispersed.tsv (old path -> repo, path, how); the site's links to Engineering/ pages | not in git history |
| [`distribute_to_repo.py`](#t-tools-distribute-to-repo-py) | active | Move a local folder's files into its repo clone in WBSps.ca/Github.WardBeckSystems, commit, push, slim .git. | the files moved from SRC into the clone (SRC's emptied folders removed), the clone's .gitignore and .gitattributes, its commits and pushes, a new blobless .git (unless --no-slim) | 7 commits, 2026-11-26 – 2026-12-06 |
| [`drop_thumbnails.py`](#t-tools-drop-thumbnails-py) | one-off | Take web thumbnails ('<name>_small.jpg') off the wiki pages when the full-size '<name>' is on the same page. | the same pages, rewritten in place without the thumbnail entries | 2 commits, 2026-11-27 – 2026-12-06 |
| [`eagle2kicad_pcb.py`](#t-tools-eagle2kicad-pcb-py) | active | Turn an Eagle XML board (.brd) into a KiCad board (.kicad_pcb) with KiCad's own importer, headless. | the .kicad_pcb named on the command line (its folder is made if needed); KiCad may write the .kicad_pro beside it when the project is loaded | 2 commits, 2026-11-27 – 2026-12-06 |
| [`explode_manual.py`](#t-tools-explode-manual-py) | active | Split big PDF manual packages into a folder per section, each piece under 1 MB, with its OCR beside it. | in each clone, <folder>/<section>/*.pdf + .md and <folder>/README.md, and `git rm` of the package (staged in the clone, not committed); _catalog/exploded.json | 2 commits, 2026-12-06 – 2026-12-06 |
| [`export_cpp_modules.py`](#t-tools-export-cpp-modules-py) | one-off | File each module's part of the earlier C++ plugin suite (2030.env/vst, CLAP) into the module's own repo. | <module clone>/SOFTWARE/cpp/ for each module (found through tools/modules_home.py), replaced whole | 4 commits, 2026-11-26 – 2026-12-06 |
| [`fix_link_parens.py`](#t-tools-fix-link-parens-py) | one-off | Encode ( ) and ' again in markdown links: move_relink.py once wrote them literally, which breaks the links. | those pages, in place, where a markdown link was re-encoded | 2 commits, 2026-11-27 – 2026-12-06 |
| [`fix_module_pages.py`](#t-tools-fix-module-pages-py) | one-off | Bring the site's module pages in line after modules changed category or moved into their repo clones. | PAGES/<M>.*, PAGES/Category-*.*, PAGES/Modules.*, viewer links in PAGES/*; Products/Modules/**/index.html only if Products/Modules is there | 2 commits, 2026-11-27 – 2026-12-06 |
| [`forum_quotes.py`](#t-tools-forum-quotes-py) | active | File what the WBSps.ca forum (Simple Machines, 2006\|39 - 2014\|47) said about each module in the module's repo. | <module>/FORUM.md (whole, every run) and <module>/PHOTOS/FORUM/<year> - forum <id> - <name> (new attachments, kept when already there); the OCR rows ocr_media.py adds to wbs_timeline.db | 5 commits, 2026-11-26 – 2026-12-06 |
| [`internal_parts.py`](#t-tools-internal-parts-py) | active | Publish Ward-Beck's own internal parts: the WBS 10-0XX potentiometers, the Elma knobs and caps, the switch caps. | PARTS.md, PARTS.html (the section); PAGES/Potentiometers.md/.html; WBS-10SeriesPotentiometers.htm; PAGES/Register-Potentiometers-10-0XX.md/.html; PAGES/Registers.md/.html; index.html, Home.md, Home.html (a link, once); the Potentiometers clone (wbs_home.repo_dir('Potentiometers')): README.md, <pn>/README.md, drawings and their notes | 7 commits, 2026-12-06 – 2026-12-06 |
| [`kicad_checks.py`](#t-tools-kicad-checks-py) | active | Run KiCad's own checks on every KiCad file of the archive: ERC on each schematic, DRC on each board. | _catalog/kicad_checks/index.json (one row per file: repo, folder, path, blob, check, counts by severity, the commonest kinds, KiCad version) and _catalog/kicad_checks/<repo>.json (every violation of that repo's files); a repo's file is removed when it has no checked files left | 3 commits, 2026-11-28 – 2026-12-06 |
| [`make_advertisements_repo.py`](#t-tools-make-advertisements-repo-py) | one-off | Fill the ADVERTISEMENTS repo clone with the ads, brochures and press, each picture with its note beside it. | the ADVERTISEMENTS clone (wbs_home.repo_dir('ADVERTISEMENTS')): the pictures (hard links), <file>.md notes, README.md, .gitignore | 5 commits, 2026-11-27 – 2026-12-06 |
| [`make_console_series_pages.py`](#t-tools-make-console-series-pages-py) | active | Write the console series pages, PAGES/Series-<name>.md and .html, for Renaissance, R2K and R2K Cool Grey. | PAGES/Series-Renaissance, Series-R2K, Series-R2K-Cool-Grey (.md and .html); PAGES/Consoles.md/.html (the section); index.html (series rows); PAGES/Project-Renaisance.* and Project-R2K.* (a link, once); README.md of the CONSOLE.MODEL.R2K clone (the block between <!-- console: --> markers) | 5 commits, 2026-11-27 – 2026-12-06 |
| [`make_job_repos.py`](#t-tools-make-job-repos-py) | library | Sort every Ward-Beck console and intercom job in 2026/Consoles by job number, into the Console and Intercom repos. | (old layout) Console/ and Intercom/ at the WBSps.ca root: every job folder, README.md, jobs.csv, .gitignore, after emptying them (only .git, .gitignore, .gitmodules are kept) | 4 commits, 2026-11-26 – 2026-12-06 |
| [`make_module_readmes.py`](#t-tools-make-module-readmes-py) | active | Write the README.md of each module repo: its folders, its data, and every picture shown from Google Drive. | <module>/README.md (whole; with --insert only the block between the module-data markers) | 11 commits, 2026-11-25 – 2026-12-06 |
| [`make_module_svg_gallery.py`](#t-tools-make-module-svg-gallery-py) | broken | svg.html: every module and its SVGs on one page, with the PODs and R2K modules from their simulator art. | the page, by default Products/Modules/svg.html (or --out PATH) | 8 commits, 2026-11-25 – 2026-12-06 |
| [`make_panels.py`](#t-tools-make-panels-py) | active | A front panel as vectors for every module: 2026/_catalog/panels/<M>.svg (module_extras.py links each one into the module repo as MECHANICAL/<M> - front panel.svg). | 2026/_catalog/panels/<M>.svg (only when it changed); --report a TSV; --sheet contact-sheet PNGs; --propose numbered candidate PNGs and a JSON of boxes for tools/panels.json | 7 commits, 2026-11-25 – 2026-12-06 |
| [`make_project_repos.py`](#t-tools-make-project-repos-py) | active | Every console and intercom project in 2026/Consoles as its own repository, homed in its family's index repo. | GitHub repos CONSOLE.* / INTERCOM.* / CONSOLE.MODEL.* (created, committed, pushed) and their clones inside CONSOLE/Console or INTERCOM/Intercom; tools/project_repos.json; with --index the Console and Intercom repos (README.md, jobs.csv, .gitmodules, gitlinks: committed and pushed) and _catalog/index_homes.js (for 404.html) | 7 commits, 2026-11-26 – 2026-12-06 |
| [`make_subassemblies.py`](#t-tools-make-subassemblies-py) | active | Sub-assemblies: every SA14-nnn board assembly its own repo, SUBASSEMBLY.SA14-nnn-<Title>, with a README. | each SUBASSEMBLY.SA14-nnn-<Title> clone: README.md, .gitignore (when missing), the clone folder renamed when the title changed; tools/subassemblies.json (repo -> sa, title, used, boards, orcad: read by tools/engineering/link_subassemblies.py); with --copy-drawings the copied files and tools/subassembly_copies.tsv | 8 commits, 2026-11-27 – 2026-12-06 |
| [`make_symbol_showcase.py`](#t-tools-make-symbol-showcase-py) | active | PAGES/Symbols.html: the showcase of every module's synthesized drawings (tools/symbol_synth.py). | PAGES/Symbols.html | 2 commits, 2026-11-28 – 2026-12-06 |
| [`make_tools_readme.py`](#t-tools-make-tools-readme-py) | active | Write tools/README.md: the catalogue of every tool that builds the site, with a tutorial for each. | tools/README.md (only that file) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_transformers.py`](#t-tools-make-transformers-py) | active | The Transformers repo (WardBeckSystems/Transformers): every Ward-Beck transformer type, a folder each. | in the Transformers clone: <group>/<type>/README.md and the drawings (+ .md notes), FOOTPRINTS/, README.md, .gitignore (only when missing) | 4 commits, 2026-11-27 – 2026-12-06 |
| [`mech_parts.py`](#t-tools-mech-parts-py) | active | Mechanical (Metal Shop) parts filed into each product's repo, and its parts table synthesized from them. | <repo>/MECHANICAL/parts.json (--import only), <repo>/MECHANICAL/README.md, the <!-- mechanical --> block of <repo>/README.md (added before "Part of the Ward-Beck..." or the closing ---, else at the end) | 2 commits, 2026-12-05 – 2026-12-06 |
| [`merge_folders.py`](#t-tools-merge-folders-py) | one-off | Merge the split Google Drive download folders (WBSps.ca-20260906T145600Z-1-*) into one WBSps.ca folder. | <repo root>/WBSps.ca/ (the merged tree); deletes the merged part folders and the smaller duplicates | 3 commits, 2026-11-18 – 2026-12-06 |
| [`module_extras.py`](#t-tools-module-extras-py) | active | What the pipeline knows about a module, filed into the module's own repo. | in each module clone: the (EXTRACTED).svg links, KICAD/, PINOUTS/, MECHANICAL/<M> - front panel.svg, RTO.json; 2026/timelines/logs/kicad_pairs.json, then the KiCad schematics node trace_cad.cjs makes from it | 7 commits, 2026-11-25 – 2026-12-06 |
| [`module_layout.py`](#t-tools-module-layout-py) | library | Where a file goes inside a module folder: the one shared rule for every archive script. | nothing (a library: it only answers where things go) | 5 commits, 2026-11-25 – 2026-12-06 |
| [`module_models.py`](#t-tools-module-models-py) | active | A 3-D model (JSON, then STL) of every module whose front panel or mechanics are drawn in the archive. | <module>/MECHANICAL/<M>.model.json and the "## 3-D model" section of <module>/README.md in each clone; 2026/_catalog/models/<CAT>.<M>-<Function>.json and index.json (the STL viewer's data, 2026/stl.html) | 3 commits, 2026-11-27 – 2026-12-06 |
| [`module_repo_names.py`](#t-tools-module-repo-names-py) | library | Module repo names: WardBeckSystems/MODULES.<CAT>.<M>-<Function-Words>, from the module's function. | remote: each module repo's name and description on GitHub. --local: .gitmodules, the submodule.<path>.url git config of WBSps.ca, and the origin URL of each clone (renaming the clone folder is tools/wbs_home.py's and tools/nest_home.py's job, not this one's) | 5 commits, 2026-11-26 – 2026-12-06 |
| [`module_specs.py`](#t-tools-module-specs-py) | active | A module's TECHNICAL DATA and CIRCUIT DESCRIPTION, read from its own manuals, as data in its repo. | <module>/Specifications.json and <module>/CircuitDescription.json in each module clone (only where one is found) | 4 commits, 2026-11-26 – 2026-12-06 |
| [`modules_home.py`](#t-tools-modules-home-py) | library | The list of module repos, and the 2026/Modules/<CAT>/<M> link farm that lets the pipeline find them. | 2026/Modules/<CAT>/<M> symbolic links to the clones (and nothing else: a real folder there stops it) | 3 commits, 2026-11-27 – 2026-12-06 |
| [`move_relink.py`](#t-tools-move-relink-py) | active | After a folder of the site moved, fix every link the move broke. | the changed pages, in place (WBSps.ca's own, and with --in the pages inside submodules) | 6 commits, 2026-11-27 – 2026-12-06 |
| [`move_submodules_home.py`](#t-tools-move-submodules-home-py) | one-off | Register submodules at their clone in WBSps.ca/Github.WardBeckSystems/ (the one local copy, tools/wbs_home.py). | .gitmodules (staged), the index (gitlinks moved), tools/submodule_moves.json {old path: new path} | 4 commits, 2026-11-27 – 2026-12-06 |
| [`nest_home.py`](#t-tools-nest-home-py) | active | Re-file the clones in WBSps.ca/Github.WardBeckSystems where tools/wbs_home.py says they belong. | moves clone folders; the index (gitlinks), .gitmodules, .gitignore, the relinked text files, tools/nest_moves.json | 2 commits, 2026-11-28 – 2026-12-06 |
| [`one_copy.py`](#t-tools-one-copy-py) | active | Audit the disk against git: every repository checked out exactly once, where its index says it lives. | nothing (a report on stdout; --json for machines) | 1 commit, 2026-12-06 – 2026-12-06 |
| [`pages_build.py`](#t-tools-pages-build-py) | active | Build the published site: WBSps.ca and every public submodule at its recorded commit, small files only. | OUT/ (the site tree, plus OUT/.nojekyll); prints the file count and size of the build | 7 commits, 2026-11-27 – 2026-12-06 |
| [`pinout_build.py`](#t-tools-pinout-build-py) | active | Build each module's RTO.json (its pinout) and KiCad symbol from the readings of its pinout pictures. | per module: RTO.json, README.md (pinout section), KICAD/ (via symbol_synth); full run: Engineering/PINOUTS.md and Engineering/PINOUTS.html at the site root | 8 commits, 2026-11-26 – 2026-12-06 |
| [`place_wp_manuals.py`](#t-tools-place-wp-manuals-py) | one-off | Render the H drive's Word Perfect manuals to PDF and file each with the sub-assemblies and modules it belongs to. | <repo>/MANUALS/YEAR - CODE - TITLE.{pdf,wp} in each repo named; tools/wp_manuals_placed.txt (every file written) | 3 commits, 2026-11-27 – 2026-12-06 |
| [`psd_sweep.sh`](#t-tools-psd-sweep-sh) | one-off | Turn the PSDs a repo already holds into JPEGs, then commit and push that repo. | X.jpg beside each X.psd (the PSD deleted), notes renamed .psd.md -> .jpg.md; a commit pushed in each CLONE | 2 commits, 2026-11-26 – 2026-12-06 |
| [`psd_to_jpg.py`](#t-tools-psd-to-jpg-py) | active | Turn every Photoshop .psd into a .jpg of its flattened image, so the archive holds no PSDs. | X.jpg beside each X.psd; deletes X.psd; renames X.psd.md -> X.jpg.md; with --git, stages in the file's repo | 3 commits, 2026-11-26 – 2026-12-06 |
| [`public_links.py`](#t-tools-public-links-py) | active | Point every link on the repos' own pages at the public site, at each file's place now. | the .html pages inside the submodules, in place (left for each repo to commit); logs/public_links.repos.txt | 3 commits, 2026-12-04 – 2026-12-06 |
| [`qc_links.py`](#t-tools-qc-links-py) | active | QC test for links: every link in the given HTML / Markdown pages leads somewhere real, or the test fails. | nothing, unless --json FILE (every finding); prints a summary and each failure | 2 commits, 2026-12-06 – 2026-12-06 |
| [`recategorize_modules.py`](#t-tools-recategorize-modules-py) | one-off | Move modules to another category: the GitHub repo, its clone, the submodule, and the text that names the category. | GitHub (repo rename / archive / description), the clones (moved, committed, pushed), WBSps.ca's index and .gitmodules (staged), tools/module_category_moves.tsv (appended), tools/submodule_moves.json, tools/trash_log.csv | 3 commits, 2026-11-27 – 2026-12-06 |
| [`regen_module_readmes.py`](#t-tools-regen-module-readmes-py) | active | Rebuild every module repo's README from its files, then commit and push each clone. | README.md in each module clone (drive-only kind READMEs removed), a commit in each changed clone, pushed | 3 commits, 2026-11-27 – 2026-12-06 |
| [`relink_media.py`](#t-tools-relink-media-py) | active | Point the site's broken links at where the files live now. | the pages with broken links, in place; _catalog/moved/<0-f>.json; with --report, a JSON of fixed / left links | 7 commits, 2026-11-26 – 2026-12-06 |
| [`render_cad_pdfs.py`](#t-tools-render-cad-pdfs-py) | active | Render a PDF beside every CAD file in the archive, so each one can be read without the CAD program. | FOO.pdf (or <job> GERBERS.pdf) beside each source, FOO.pdf.md sidecars, a line in the source's .md; one row per item appended to render_cad_pdfs.log.tsv at the WBSps.ca root | 5 commits, 2026-11-18 – 2026-12-06 |
| [`run_suite.py`](#t-tools-run-suite-py) | active | Smoke-test the Rust image and data suite end to end, then open its web dashboard. | rust_image_data_suite/data_samples.txt, test_image.png (or .ppm), report_output.json; the release binary when it has to build; starts a background server process | 3 commits, 2026-11-18 – 2026-12-06 |
| [`screenshot.mjs`](#t-tools-screenshot-mjs) | active | Screenshot a page in headless Chrome, safely next to other sessions: look at what you built before calling it done. | the PNG given by --out (default ./screenshot.png); a temporary profile, removed afterwards | 1 commit, 2026-12-06 – 2026-12-06 |
| [`scrub_tracked.py`](#t-tools-scrub-tracked-py) | one-off | Scrub the text files WBSps.ca still tracks under 2026/, the way the site build scrubs the site copy. | the scrubbed text files in place; .gitignore (banned paths appended); the git index (git rm --cached) | 3 commits, 2026-11-27 – 2026-12-06 |
| [`shrink_jpegs.py`](#t-tools-shrink-jpegs-py) | active | Bring JPEGs that are too big down to about 1 MB each (the user: "they should be 1 MB"). | the JPEGs in place (a .shrink.jpg temp beside each while it works); a commit in every repo touched, pushed unless --no-push | 2 commits, 2026-11-28 – 2026-12-06 |
| [`sim_home.py`](#t-tools-sim-home-py) | active | Keep each device simulation in its device's repository, and the simulator's catalogue pointing at it. | _manifest.json ("dir" of every entry); move: the plugins, previews and art into <repo>/SIMULATION/ (git init of a repo not cloned yet); move and readme: the Simulations section of each repo's README.md (between the <!-- simulations --> markers) | 4 commits, 2026-12-04 – 2026-12-06 |
| [`smoke_test.py`](#t-tools-smoke-test-py) | active | Check that the live sites answer after a deploy: WBSps.ca, XTM.WBSps.ca and the GitHub Pages mirror. | logs/smoke_test.log (appended; git-ignored) | 5 commits, 2026-11-22 – 2026-12-06 |
| [`sort_module_folders.py`](#t-tools-sort-module-folders-py) | one-off | Sort the loose files of each module folder into its kind folders. | with --apply: the moved files and fixed notes in each module repo (git mv stages them there), tools/module_moves.tsv (appended). Even without --apply, tools/modules_home.py refreshes the 2026/Modules links | 5 commits, 2026-11-25 – 2026-12-06 |
| [`sort_rd_drive.py`](#t-tools-sort-rd-drive-py) | one-off | Sort folders of the R&D drive repos (ENGINEERING.RD-H-Drive, ENGINEERING.RD-APK) into the repos they belong to. | copied files + a commit in each target repo (pushed when safe); with --rm, a removal commit in the R&D repo | 5 commits, 2026-11-27 – 2026-12-06 |
| [`split_parts.py`](#t-tools-split-parts-py) | active | Split the long lists of PARTS onto their own wiki sheets, so PARTS.html stays a small page (user, 2026-12-06). | PAGES/Parts-by-device.md/.html, PAGES/Parts-<category>.md/.html; PARTS.md and PARTS.html rewritten in place | 3 commits, 2026-12-06 – 2026-12-06 |
| [`symbol_sheets.py`](#t-tools-symbol-sheets-py) | library | Draw a module's pages (symbol, front panel, back panel) as SVG, a PowerPoint deck and a Visio document. | the .pptx / .vsdx at the path it is given (svg() returns text; the caller writes it) | 2 commits, 2026-11-28 – 2026-12-06 |
| [`symbol_synth.py`](#t-tools-symbol-synth-py) | active | Synthesize every module's symbol and panels from its repository's own data: KiCad, SVG, DXF, PowerPoint and Visio. | RTO.json (filled, when it changed) and in KICAD/: <M>.kicad_sym, <M>.pptx and <M>.vsdx (symbol, front panel, back panel), <M>-symbol.svg, <M>-symbol.dxf, <M>-front-panel.svg, <M>-back-panel.svg. The first outputs' <M>-symbol.pptx/.vsdx are removed, and an output that was a link (into Engineering) becomes the module's own file | 5 commits, 2026-11-28 – 2026-12-06 |
| [`tools_repo.sh`](#t-tools-tools-repo-sh) | active | Keep tools/ and its private home repo, "WBSps.ca Site building tools", in step. | push: the private repo's main; pull: a merge commit in WBSps.ca bringing its changes into tools/ | 1 commit, 2026-12-06 – 2026-12-06 |
| [`verify_repos.py`](#t-tools-verify-repos-py) | active | Check that every file of every WardBeckSystems clone is on GitHub, and count what is still left in the source folders. | nothing in the repos (git fetch updates their origin refs); --out FILE.tsv when given | 5 commits, 2026-11-26 – 2026-12-06 |
| [`wbs_home.py`](#t-tools-wbs-home-py) | library | Where each WardBeckSystems repository lives in the official local copy, WBSps.ca/Github.WardBeckSystems. | nothing | 3 commits, 2026-11-28 – 2026-12-06 |

Notes here: [DWG-NUMBER-AUDIT.md](DWG-NUMBER-AUDIT.md), [REORGANIZE.md](REORGANIZE.md), [pinout_schema.md](pinout_schema.md).

## tools/pipeline/

The archive pipeline (was 2026/timelines/): OCR, dates, traces, the timeline database and the wiki/site pages. `run_all.sh` runs it end to end. Its state stays in the archive working tree: `data/`, `logs/`, `drive/` and `wbs_timeline.db` here are links to `2026/timelines/` (not versioned).

| Tool | Status | Purpose | Result | History |
|---|---|---|---|---|
| [`archive_store.py`](#t-tools-pipeline-archive-store-py) | active | Keep 2026/ the master copy of the archive, with WBSps.env only a drop folder that is empty between runs. | view: hard links in ENV; settle: new homes in ROOT, ROOT/_sidecars, table originals, 2026/timelines/data/originals.csv; clear: deletes files (and empty folders) from ENV; check: nothing | 2 commits, 2026-12-06 – 2026-12-06 |
| [`audio_catalog.py`](#t-tools-pipeline-audio-catalog-py) | active | Catalogue the archive's audio recordings so the wiki can list them: table `audio` and data/audio.csv. | DB table audio (replaced), OUT_DIR/data/audio.csv (OUT_DIR is tools/pipeline, so 2026/timelines/data/audio.csv) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`audit_rotation.py`](#t-tools-pipeline-audit-rotation-py) | active | Find the drawing scans that are turned on their side or upside down, so they can be shown upright. Rotates nothing. | DB table rotation_audit (sha256, dest, width, height, boxes, tall, verdict, rotate, scores, margin, sample), tools/pipeline/data/rotation_audit.csv, ROOT_2026/rotation_audit.html (every suspect shown turned, to check by eye) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`bom_ocr.py`](#t-tools-pipeline-bom-ocr-py) | active | Turn the parts lists in scanned manuals into structured rows (ref, part, value, part number) for the BOM table. | DB tables ocr_boxes (word boxes per page) and bom_ocr (board, device, source "sha#page", ref, part, value, manufacturer, mpn, line); make_bom.py merges bom_ocr into bom | 2 commits, 2026-12-06 – 2026-12-06 |
| [`build.py`](#t-tools-pipeline-build-py) | active | File every archive copy under its module, product, console or job, named YEAR - CODE - title, and record it all. | with --apply: files + .md notes under OUT_ROOT; DB tables modules, jobs, job_modules, files, projects (dropped and rebuilt), documents.path for PDFs. --db-only: the tables, no files. Neither: a plan printed, nothing written | 2 commits, 2026-12-06 – 2026-12-06 |
| [`cam.js`](#t-tools-pipeline-cam-js) | runtime | cam.js: draw Ward-Beck's board manufacturing files and pen plots live in the browser, with no stored renders. | nothing; returns SVG markup to the page | 2 commits, 2026-12-06 – 2026-12-06 |
| [`convert_media.py`](#t-tools-pipeline-convert-media-py) | active | Convert the archive images OCR cannot open (Photoshop, PICT, Canon raw, WordPerfect and CorelDRAW art) into PNGs. | OUT_DIR/<sha12>.png (normally tools/pipeline/data/converted, i.e. 2026/timelines/data/converted), DB table converted (orig_sha, orig_path relative to ARCHIVE_DIR, png_path, png_sha) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`drive_lookup.js`](#t-tools-pipeline-drive-lookup-js) | runtime | drive_lookup.js: find a file's copy on the archive's Google Drive lazily, so pages can show scans the site does not carry. | nothing; changes the <img> elements it is given | 2 commits, 2026-12-06 – 2026-12-06 |
| [`extract_cad.py`](#t-tools-pipeline-extract-cad-py) | active | Read the text inside the archive's CAD / EDA files (labels, title blocks, part values) into the timeline database, without OCR. | DB tables documents (category 'cad') and pages (method 'cad'); new files only | 2 commits, 2026-12-06 – 2026-12-06 |
| [`extract_docs.py`](#t-tools-pipeline-extract-docs-py) | active | Read the text of every Word (.docx) document in the archive into the timeline database, so it can be dated and searched. | DB tables documents (category 'docx') and pages (method 'docx'); new documents only | 2 commits, 2026-12-06 – 2026-12-06 |
| [`extract_office.py`](#t-tools-pipeline-extract-office-py) | active | Read the text of every non-PDF document in the archive (WordPerfect, Word, spreadsheets, web pages, email, code) into the database. | DB tables documents (category 'office') and pages (method 'office'); new files only | 2 commits, 2026-12-06 – 2026-12-06 |
| [`extract_text.py`](#t-tools-pipeline-extract-text-py) | active | Stage 1: pull the page text out of every module and product PDF into the timeline database, OCR where there is none. | DB tables documents and pages (created if missing); new pages only | 2 commits, 2026-12-06 – 2026-12-06 |
| [`extractors.py`](#t-tools-pipeline-extractors-py) | active | List the archive's extractors in run_all.sh order, with what each does and what it has found so far, as JSON. | nothing; JSON on stdout: [{step, script, what, count, unit}, ...] | 2 commits, 2026-12-06 – 2026-12-06 |
| [`file_dates.py`](#t-tools-pipeline-file-dates-py) | one-off | Recover the original modification dates of archive files from their Google Drive downloads, matched by SHA-256. | DB table file_mtimes (created if missing; rows added, never removed) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`file_facts.py`](#t-tools-pipeline-file-facts-py) | active | Show everything the archive's extractors know about one filed file, as JSON, for the extractor suite's inspector. | nothing; JSON on stdout | 2 commits, 2026-12-06 – 2026-12-06 |
| [`final_queue.sh`](#t-tools-pipeline-final-queue-sh) | one-off | After the archive-wide GPU OCR: the photos inside zips, prices, title-block parsing, then the full rebuild (run_all.sh). | wbs_timeline.db (pages, prices, title_blocks ...); logs/ocr_unzipped.log, prices.log, title_blocks_parse.log, run_all.log (and everything run_all.sh writes) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`final_queue2.sh`](#t-tools-pipeline-final-queue2-sh) | one-off | Second pass, after both the GPU OCR and the first rebuild: the photos inside zips, prices, title blocks, rebuild again. | wbs_timeline.db (pages, prices, title_blocks ...); logs/ocr_unzipped.log, prices.log, title_blocks_parse.log, run_all.log (and everything run_all.sh writes) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`final_queue3.sh`](#t-tools-pipeline-final-queue3-sh) | one-off | Final pass, after every OCR process (GPU forwards, CPU backwards) and any rebuild: title blocks, prices, rebuild. | wbs_timeline.db (pages, title_blocks, prices ...); logs/ocr_unzipped.log, title_blocks_ocr3.log, prices.log, title_blocks_parse.log, run_all.log (and everything run_all.sh writes) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`find_dates.py`](#t-tools-pipeline-find-dates-py) | active | Stage 2: find every date written in the stored page text and score how much it can be trusted. | DB table dates (doc_id, page, kind, score, year, month, raw, context), dropped and rebuilt | 2 commits, 2026-12-06 – 2026-12-06 |
| [`folder_index.py`](#t-tools-pipeline-folder-index-py) | active | Give every archive folder an index.html, so a folder link works on GitHub Pages (Pages does not list folders). | ROOT/<tree>/**/index.html, only where there is none or where this script wrote the old one | 2 commits, 2026-12-06 – 2026-12-06 |
| [`folder_watch.py`](#t-tools-pipeline-folder-watch-py) | active | Keep the folder pages up to date while the archive is being worked on, without running the whole pipeline. | through folder_index.py and page_chrome.py: the folder pages under ROOT; logs/folder_watch.pid and logs/folder_watch.log (one line per round that rewrote pages) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`hotspots.py`](#t-tools-pipeline-hotspots-py) | active | Hover links in the viewer: where a module number is printed on a drawing, scan or manual page, link it to its wiki page. | DB table hot_boxes (new pages added); ROOT/_catalog/hotspots.js: window.HOTSPOTS = {dest: [[page, x0, y0, x1, y1, code], ...]} with coordinates as fractions of the page | 2 commits, 2026-12-06 – 2026-12-06 |
| [`import_cam.py`](#t-tools-pipeline-import-cam-py) | active | Bring Ward-Beck's board manufacturing files out of the archive so they can be drawn live in the browser. | ROOT/Engineering/CAM/<board>/ (the files and cam.json), ROOT/Engineering/CAM/cam_index.json and index.html, ROOT/Engineering/Plots/<folder>/ (the .PLT files), ROOT/_catalog/cam.js | 2 commits, 2026-12-06 – 2026-12-06 |
| [`import_orcad.py`](#t-tools-pipeline-import-orcad-py) | active | Bring Ward-Beck's OrCAD (SDT, DOS) schematics, netlists and bills of materials out of the archive, drawn live. | ROOT/Engineering/ORCAD/<project>/ (the files and orcad.json), ROOT/Engineering/ORCAD/orcad_index.json and index.html (the live drawing page) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ingest_json.py`](#t-tools-pipeline-ingest-json-py) | active | Keep every JSON record about an archive file in one place, in the order things happened to that file. | DB table blobs and view file_history (dropped and made again) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_ad_timeline.py`](#t-tools-pipeline-make-ad-timeline-py) | active | Show Ward-Beck's ads, brochures and press as one timeline of pictures, oldest first. | ROOT/ADVERTISEMENTS/index.html; ROOT/_previews/ADVERTISEMENTS/**.jpg (previews, only when stale) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_binders.py`](#t-tools-pipeline-make-binders-py) | active | Put every Ward-Beck job binder photographed on the shelf into the project list, named from its spine. | ROOT/Consoles/<decade>/<job folder>/<photo> and <photo>.md (only when missing); DB tables files, jobs, job_modules (rows added or replaced) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_bom.py`](#t-tools-pipeline-make-bom-py) | active | Turn the parts lists (bills of materials) found in the archive's documents into one table of components. | DB table bom (dropped and made again); OUT_DIR/data/bom.csv | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_consoles.py`](#t-tools-pipeline-make-consoles-py) | active | Console lives: carry a console's story on after it is re-homed, into the hands of the users who keep it running. | DB tables consoles(name, model, owner, kind, note, modules, folders, files) and console_life(name, seq, year, what, place, source) (both dropped and made again) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_contents.py`](#t-tools-pipeline-make-contents-py) | active | Say what each archive file holds, in the order it holds it: a "Contents (JSON)" block at the end of every note. | the notes (.md) of every filed file and ROOT/PAGES/<code>.md, in place (their Contents block only) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_curve_notes.py`](#t-tools-pipeline-make-curve-notes-py) | active | Explain each traced drawing's vectors in a machine-readable sidecar beside the drawing, and in brief in its note. | "<name> (traced).json" beside each traced drawing under ROOT; the drawings' notes (their Vectors section); through trace_drawings.py: new traces | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_dates_infer.py`](#t-tools-pipeline-make-dates-infer-py) | active | Give a year to the models, projects and console folders the build left undated, traced through everything linked. | DB tables modules (year, year_source, year_detail, confidence, all_years) and projects (year_from, year_to, years_from); tools/pipeline/data/inferred_years.json (console_folders, merged with earlier runs) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_drive_links.py`](#t-tools-pipeline-make-drive-links-py) | active | Find the Google Drive copy of every archive file, so the site can show a file from Drive when it is not on the site. | DB tables file_md5 (cache, added to) and drive_links (dropped and made again); ROOT/_catalog/drive.js (window.DRIVE = {...}), ROOT/_catalog/drive/xx.json (the 256 slices, the folder emptied first) and ROOT/_catalog/drive_lookup.js (a copy of tools/pipeline/drive_lookup.js) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_everything.py`](#t-tools-pipeline-make-everything-py) | active | An archive-wide finder: one page listing every distinct file in the archive, whether or not it was filed in 2026/. | ROOT/_catalog/everything.js (window.EVERYTHING = [...]) and ROOT/everything.html | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_html.py`](#t-tools-pipeline-make-html-py) | active | Render the Markdown wiki to HTML pages styled as typed binder sheets, so the archive reads in any browser. | <page>.html beside every wiki .md; index.html in each device / job folder; ROOT_2026/_catalog/wbs_reels.js, wbs_scan.js, wbs_live_panel.js, wbs_drawings.js, wbs_panel.js (all overwritten) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_io.py`](#t-tools-pipeline-make-io-py) | active | Read every device's inputs, outputs, power and control from its own documents, for devices without an RTO-144 sheet. | DB tables io_ports and io_pins (dropped and rebuilt); ROOT_2026/Engineering/IO/<CODE>.io.json (RTO-144 sheet shape, derived: true) and <CODE>.pins.json; the old *.io.json / *.pins.json there are removed first | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_mentions.py`](#t-tools-pipeline-make-mentions-py) | active | Find modules named inside other files, so device pages can say "shown in other drawings" and consoles know their modules. | DB tables mentions(sha256, page, code, owner) and connected(job, code, dest, page), both dropped and rebuilt; new rows in job_modules (INSERT OR IGNORE, never removed) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_packages.py`](#t-tools-pipeline-make-packages-py) | active | Build one downloadable zip per model, so a visitor can take a device's documents and drawings home in one file. | ROOT_2026/_packages/<code>.zip (written as .zip.part, then moved into place) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_parts.py`](#t-tools-pipeline-make-parts-py) | one-off | Turn the WBS-INVENTORY spreadsheets into one parts page, PARTS.md, and keep the source files beside it in PARTS/. | OUT_ROOT/PARTS.md (overwritten) and OUT_ROOT/PARTS/ (the folder copied in, existing files overwritten) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_previews.py`](#t-tools-pipeline-make-previews-py) | active | Make a browser-viewable preview of every archive file a browser can't show by itself. | ROOT_2026/_previews/<2026 path>.<pdf\|png\|svg\|html\|txt>; ROOT_2026/_previews/manifest.js (window.PREVIEWS = {"<path>": "<preview path>"}, works over file://) and manifest.json (both replaced) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_registers.py`](#t-tools-pipeline-make-registers-py) | active | Build Ward-Beck's part-number registers and where each item is used, so the wiki can list a module's sub-items. | DB tables reg_items(item, family, title, year, drawn, files) and reg_used(item, code, evidence, weight), both dropped and rebuilt | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_rotation.py`](#t-tools-pipeline-make-rotation-py) | active | Decide which drawings are shown turned, and by how much, so scans filed on their side are seen upright. | DB table rotation(dest, rotate, how), dropped and rebuilt; ROOT_2026/_catalog/rotation.js (window.ROTATE = {"<2026 path>": degrees counter-clockwise}); ROOT_2026 is WBSps.ca/2026 by default | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_sections.py`](#t-tools-pipeline-make-sections-py) | active | Split every device manual into sections and store the boilerplate repeated across manuals once. | DB tables sections(sha256, device, kind, heading, page, text, own_text, shared_ids) and shared_text(id, kind, text, devices, docs), both dropped and rebuilt | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_sim.py`](#t-tools-pipeline-make-sim-py) | active | Keep old simulator.html links working: write the retired generic simulator as a page that forwards to the device simulations. | ROOT_2026/simulator.html (one file, overwritten); ROOT_2026 is the archive working tree, WBSps.ca/2026 | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_site.py`](#t-tools-pipeline-make-site-py) | active | Build site/, the local public copy of the archive's pages: the pages and their meta links, no scans, nothing private. | SITE_DIR (default WBSps.ca/site): everything in it except .git, CNAME and README.md is deleted first, then written again; README.md (pointing to the hosted site) and .nojekyll are rewritten | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_timeline.py`](#t-tools-pipeline-make-timeline-py) | active | Export the timeline database as data files and build the self-contained timeline page. | OUT_DIR/data/modules.csv, jobs.csv, job_modules.csv, files.csv, dates.csv, timeline.json and OUT_DIR/timeline.html (all replaced). OUT_DIR is 2026/timelines: given tools/pipeline (as run_all.sh does), it follows the data/ link there, so the page lands in 2026/timelines/timeline.html where make_site.py looks | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_training.py`](#t-tools-pipeline-make-training-py) | active | Build the training set for the extractor suite's SVG tracer: every Ward-Beck drawing, labelled, so schematics trace clean. | ROOT_2026/extractors/training/drawings.json, pages.json, annotations.json, summary.json (replaced); with --detect also DB tables training_boxes and training_pages (word boxes added, kept between runs) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_viewer.py`](#t-tools-pipeline-make-viewer-py) | active | Write the universal file viewer and its folder lists, so every archive file opens in the browser with its neighbours. | ROOT_2026/viewer.html, ROOT_2026/FILE-TYPES.md, ROOT_2026/_catalog/folders/<fnv1a of folder>.js (all replaced) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_wiki.py`](#t-tools-pipeline-make-wiki-py) | active | Turn the timeline database and the archive tree into a Markdown wiki: one page per device, job, year, person and register. | ROOT_2026/Home.md, ROOT_2026/PAGES/*.md and PAGES/wbs_spice.js (overwritten); Engineering/IO pinout SVGs; DB column modules.name; tools/pipeline/data/software.json | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ocr_everything.sh`](#t-tools-pipeline-ocr-everything-sh) | one-off | Read the text of every picture and PDF in the archive drop folder on the GPU, so dates and drawing numbers can be found. | wbs_timeline.db tables documents and pages (OCR text added, nothing removed); logs/ocr_everything.log; logs/ocr_everything.progress ("<done> <total>", shown on 2026/status.html) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ocr_everything_cpu.sh`](#t-tools-pipeline-ocr-everything-cpu-sh) | one-off | Help the GPU OCR pass finish sooner: read the same pictures and PDFs on the CPU, starting from the other end of the list. | wbs_timeline.db tables documents and pages (OCR text added); logs/ocr_everything_cpu.log; logs/ocr_everything_cpu.progress ("<done> <total>") | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ocr_media.py`](#t-tools-pipeline-ocr-media-py) | active | Read the text of every picture and every PDF page under the given folders into the timeline database. | DB tables documents and pages (rows added or replaced, never removed); OCR_PROGRESS file if set | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ocr_queue.sh`](#t-tools-pipeline-ocr-queue-sh) | one-off | Second OCR round, queued behind extract_text.py --all: drawing title blocks, the unsorted scans, then prices and parsing. | wbs_timeline.db (title_blocks, documents, pages, prices); logs/title_blocks_ocr.log, scans_ocr.log, prices.log, title_blocks_parse.log | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ocr_queue2.sh`](#t-tools-pipeline-ocr-queue2-sh) | one-off | Third OCR round, queued behind ocr_queue.sh: every page of the module and product PDFs, a second title-block pass, prices. | wbs_timeline.db (documents, pages, title_blocks, prices); logs/extract_all2.log, title_blocks_ocr2.log, prices.log, title_blocks_parse.log | 2 commits, 2026-12-06 – 2026-12-06 |
| [`ocr_spell.py`](#t-tools-pipeline-ocr-spell-py) | active | Spell-check every OCR page: a corrected copy beside the text as read, never in place of it. | DB table pages_spell(doc_id, page, text, fixes) (created if missing; rows replaced); nothing with --sample | 2 commits, 2026-12-06 – 2026-12-06 |
| [`page_chrome.py`](#t-tools-pipeline-page-chrome-py) | active | Give every archive page the shared page script and the shared look, so the whole site behaves as one. | the pages it changes, in place; copies wbs_scan.js and wbs_skin.css into ROOT/_catalog/ | 2 commits, 2026-12-06 – 2026-12-06 |
| [`pcb_render.py`](#t-tools-pipeline-pcb-render-py) | library | Render old PCB layout files to layered SVG, so a board can be looked at in the browser without its CAD program. | OUT_SVG (overwritten) when run on its own; nothing when imported | 2 commits, 2026-12-06 – 2026-12-06 |
| [`prices.py`](#t-tools-pipeline-prices-py) | active | Collect prices per model and year into the `prices` table, so each device page can show what it cost. | wbs_timeline.db table prices (dropped and rebuilt) and ocr_boxes (word boxes added for pages not cached) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`refresh_notes.py`](#t-tools-pipeline-refresh-notes-py) | active | Put the full recovered text of each archive file into its .md note, so the note can be read and searched. | the "## Full text" section of each note (everything before it is kept) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`reread_turned.py`](#t-tools-pipeline-reread-turned-py) | active | Read the title blocks of turned drawings again, the right way up, so they are named from what they really say. | wbs_timeline.db tables tb_ocr (rows replaced) and tb_reread | 2 commits, 2026-12-06 – 2026-12-06 |
| [`run_all.sh`](#t-tools-pipeline-run-all-sh) | active | Rebuild the whole archive from its files: the sorted 2026 tree, the timeline database, the data exports, the wiki and every page, end to end, in the one order that works. | 2026/ (re-sorted tree, notes, wiki PAGES/, HTML, _catalog/, _traces/, Engineering/IO, CAM, ORCAD ...), wbs_timeline.db, 2026/timelines/data/*.csv\|json and timeline.html, site/ (make_site.py), tools/pipeline/trace_cad.js\|cjs and cam.js (copied from the build:cad output in 2026/timelines/) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`scan_one.py`](#t-tools-pipeline-scan-one-py) | active | Run the archive's extractors on new scans, so a fresh upload is identified and filed like the rest of the archive. | nothing (JSON to stdout) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`sim_links.py`](#t-tools-pipeline-sim-links-py) | active | Connect the device simulations with the wiki's device pages, both ways, so each can link to the other. | tools/pipeline/data/sim_links.json ({"plugins": {id: [page]}, "pages": {page: [id]}}; data/ is 2026/timelines/data), read by make_wiki.py, make_sim.py and sim_pages.py; ROOT/siumulation-plugins/wiki_links.js (window.SIM_WIKI = {id: [page]}), read by the simulator and its index | 2 commits, 2026-12-06 – 2026-12-06 |
| [`sim_pages.py`](#t-tools-pipeline-sim-pages-py) | active | Give every device simulation a wiki device page when the archive has none, so no simulated product is orphaned. | ROOT/PAGES/<product>.md (only its own marked pages; removes its own stale ones and their .html) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`software_listings.py`](#t-tools-pipeline-software-listings-py) | library | Turn Ward-Beck's engineering software listings into firmware, versions and change notes, device by device. | OUT.json (default tools/pipeline/data/software.json, overwritten); nothing when imported | 2 commits, 2026-12-06 – 2026-12-06 |
| [`stats.py`](#t-tools-pipeline-stats-py) | active | Show how far the archive work has got: a live status sheet, refreshed every minute while long jobs run. | ROOT/STATUS.md and ROOT/status.html (overwritten each run) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`stats_loop.sh`](#t-tools-pipeline-stats-loop-sh) | active | Keep the archive status sheet fresh while long jobs run. | 2026/STATUS.md and 2026/status.html (through stats.py); logs/stats.log (errors) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`title_blocks.py`](#t-tools-pipeline-title-blocks-py) | active | Read Ward-Beck drawing title blocks, so each drawing can be named and dated from what it says. | wbs_timeline.db tables tb_ocr (ocr; adds rows), title_blocks and people (parse; dropped and rebuilt); logs/title_blocks_progress.log (ocr) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`trace_cad.cjs`](#t-tools-pipeline-trace-cad-cjs) | library | trace_cad.cjs: turns the tracer's SVGs into CAD files on the command line (DXF, KiCad schematic, DWG). | .dxf / .kicad_sch / .dwg files (beside the SVGs, in --out DIR, or at each pair's path) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`trace_cad.js`](#t-tools-pipeline-trace-cad-js) | runtime | trace_cad.js: the tracer's CAD converter for the browser (window.TraceCad), so the viewer can save a traced drawing as DXF / KiCad. | nothing on the server; downloads in the visitor's browser | 2 commits, 2026-12-06 – 2026-12-06 |
| [`trace_drawings.py`](#t-tools-pipeline-trace-drawings-py) | active | Trace every Ward-Beck drawing into vectors, upright, so the scans can be laid over, searched and turned into CAD. | 2026/_traces/<sha16>[-p<N>].svg; "<name> (traced).dxf" beside each drawing in 2026/; wbs_timeline.db tables traces and trace_pages; 2026/_catalog/traces/xx.json (256 slices, rewritten whole) read by trace_overlay.js; copies of trace_overlay.js, trace_cad.js and pdf.js into 2026/_catalog/ | 2 commits, 2026-12-06 – 2026-12-06 |
| [`trace_overlay.js`](#t-tools-pipeline-trace-overlay-js) | runtime | trace_overlay.js: the drawing tracer's vectors laid over the drawing in the browser, so a scan can be read as a drawing. | nothing on the server; the page's DOM, and CAD downloads the visitor asks for | 2 commits, 2026-12-06 – 2026-12-06 |
| [`trace_svg.cjs`](#t-tools-pipeline-trace-svg-cjs) | library | trace_svg.cjs: the drawing tracer's batch worker, so trace_drawings.py can turn ink-on-paper sheets into layered SVG. | each job's out SVG (2026/_traces/<sha16>.svg); deletes the raw temp file | 2 commits, 2026-12-06 – 2026-12-06 |
| [`unzip_all.py`](#t-tools-pipeline-unzip-all-py) | active | Unpack every .zip in the archive (once per distinct zip) so its contents can be read and OCR'd. | OUT_DIR/<sha12>/<members> (data/unzipped in run_all.sh); wbs_timeline.db table zip_members (rows added) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_drawings.js`](#t-tools-pipeline-wbs-drawings-js) | runtime | wbs_drawings.js: a wiki page's Drawings gallery, each scan with its traced SVG laid over it, so the drawings read as one set. | nothing on the server; the page's DOM | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_live_panel.js`](#t-tools-pipeline-wbs-live-panel-js) | runtime | wbs_live_panel.js: a Ward-Beck module's front panel, live, so a visitor can turn its knobs on the device page. | nothing on the server; draws into the div | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_panel.js`](#t-tools-pipeline-wbs-panel-js) | runtime | wbs_panel.js: a Ward-Beck module's front panel drawn as a CAD line drawing, live in the page, from the simulator's layouts. | nothing on the server; draws into the <svg> | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_pinout.py`](#t-tools-pipeline-wbs-pinout-py) | library | Draw a device's pinout and connections as plain SVG (no script), so every device page can show how to wire it. | nothing when imported (returns SVG text); run on its own, the pinout SVG of one pins.json | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_reels.js`](#t-tools-pipeline-wbs-reels-js) | runtime | wbs_reels.js: a wiki page's pictures as two slide shows in the margins, so a page's photos play beside its text. | nothing on the server; the page's DOM | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_scan.js`](#t-tools-pipeline-wbs-scan-js) | — | wbs_scan.js — the photocopier's scanner bar, passing down the paper as the reader scrolls down to it. | — | 2 commits, 2026-12-06 – 2026-12-06 |
| [`wbs_spice.js`](#t-tools-pipeline-wbs-spice-js) | runtime | wbs_spice.js: each wiki device page draws its module live as a SPICE subcircuit on the typed sheet, so its signal path can be tried. | nothing on the server; draws into the div | 2 commits, 2026-12-06 – 2026-12-06 |
| [`xlsx_read.py`](#t-tools-pipeline-xlsx-read-py) | library | Read .xlsx workbooks without openpyxl, so the pipeline can read spreadsheets with the standard library alone. | nothing (prints to the screen when run on its own) | 2 commits, 2026-12-06 – 2026-12-06 |

## tools/engineering/

Engineering tools (was _tools/ in the Engineering repo): the archive index, the search catalogue, the RTO-144 sheets, Tango-PCB to KiCad conversion, KiCad libraries.

| Tool | Status | Purpose | Result | History |
|---|---|---|---|---|
| [`build_kicad_libraries.py`](#t-tools-engineering-build-kicad-libraries-py) | active | KiCad symbol libraries for every Ward-Beck module, laid out to the KiCad Library Convention, for the site. | Engineering/KICAD/<CODE>.kicad_sym, WBS_<CATEGORY>.kicad_sym, WBS_RTO144_Modules.kicad_sym, WBS_All_Modules.kicad_sym, index.html; Engineering/WBS_All_Modules.kicad_sym; Engineering/RTO-144/WBS_Modules.kicad_sym and <CODE>/<CODE>.kicad_sym (where that folder exists); _catalog/wbs_symbols.js | 7 commits, 2026-11-18 – 2026-12-06 |
| [`convert_boards.py`](#t-tools-engineering-convert-boards-py) | active | Every PCB in an archive folder converted to KiCad, with top and bottom renders and a summary per board. | <output>/<board>/ (<stem>.kicad_pcb, <stem>-top.svg, <stem>-bottom.svg, README.md, board.json, <stem>.convert.json), <output>/boards.json, <output>/index.html; then link_subassemblies.py's edits. Default output: Engineering/PCB at the site root. | 7 commits, 2026-11-18 – 2026-12-06 |
| [`link_subassemblies.py`](#t-tools-engineering-link-subassemblies-py) | active | Each converted board linked to its sub-assembly's repo, and each sub-assembly's repo to its boards. | Engineering/PCB/<board>/board.json ("subassembly": {sa, title, repo, url}); Engineering/PCB/<board>/README.md (a "Sub-assembly:" line under the title, to the repo on GitHub); Engineering/PCB/index.html (the SA14-nnn under each board's card); <SA repo>/README.md (its boards linked) | 2 commits, 2026-12-06 – 2026-12-06 |
| [`make_catalog.py`](#t-tools-engineering-make-catalog-py) | active | The site's search: a catalogue of every archive file, and search.html that searches it in the browser. | _catalog/catalog.json (every record with its text); _catalog/catalog.js (the records without text, as window.WBS_CATALOG); _catalog/text/NN.js (the text in 32 slices, loaded once someone types); _catalog/thumbs/*.jpg; search.html | 7 commits, 2026-11-18 – 2026-12-06 |
| [`make_index.py`](#t-tools-engineering-make-index-py) | active | The archive's front page, index.html: a typed index of every model, styled as a 1970s Ward-Beck manual. | index.html at the site root (or --out); only when it changed. Nothing with --dry-run or --check | 12 commits, 2026-11-18 – 2026-12-06 |
| [`make_rto144.py`](#t-tools-engineering-make-rto144-py) | active | RTO-144 connection sheets for every module in the RTO-144 jumper calculator workbook. | <output>/<CODE>/: "<CODE> - RTO-144 Connections.html" (and .pdf with --pdf), connector.svg, io.svg, <CODE>.rto144.json / .yaml / .md, <CODE>.kicad_sym; <output>/WBS_Modules.kicad_sym; <output>/index.html. Default output: Engineering/RTO-144 at the site root. | 7 commits, 2026-11-18 – 2026-12-06 |
| [`panel_tpl.js`](#t-tools-engineering-panel-tpl-js) | library | Module panel layouts for the index's margin simulator: the controls each kind of Ward-Beck module shows. | nothing | 6 commits, 2026-11-18 – 2026-12-06 |
| [`scan_ingest.py`](#t-tools-engineering-scan-ingest-py) | active | OCR, tag, plot and propose a home for every file in an unsorted folder, with a contact sheet to review it. | <out>/scans.db (table scans: text, tags, kind, proposed home, confidence, reasons; table meta); <out>/ocr/<rel>.ocr.json (OCR with boxes); <out>/render/<rel>.svg (HPGL plots); <out>/thumbs/ (320 px); <out>/index.html (contact sheet grouped by proposed home; assign homes by hand there and export assignments.json). The one run kept is the Engineering repo's Scans/wbsPS-NOT-UPLOADED (1,047 files, source "wbsPS-NOT UPLOADED", now the RECOVERY.WBSPS-Not-Uploaded repo). | 6 commits, 2026-11-18 – 2026-12-06 |
| [`tango2kicad.py`](#t-tools-engineering-tango2kicad-py) | active | Convert one Tango-PCB Plus V2.02 ASCII board (.PCB) to KiCad (.kicad_pcb). | <out folder>/<board>.kicad_pcb and <board>.convert.json (source, layers used, counts, net match); prints the summary | 6 commits, 2026-11-18 – 2026-12-06 |
| [`titles.py`](#t-tools-engineering-titles-py) | library | Read a WBS drawing title block (or a document's heading) into drawing number, device, title and type. | nothing (run on its own, it prints what it reads from a text file) | 6 commits, 2026-11-18 – 2026-12-06 |

## tools/simulation/

Device simulator tools (was siumulation-plugins/tools/): the plugin catalogue, the previews, panel art extraction.

| Tool | Status | Purpose | Result | History |
|---|---|---|---|---|
| [`abs1_panel_extract.py`](#t-tools-simulation-abs1-panel-extract-py) | one-off | ABS-1 panel artwork for the device simulator (abs1.js), lifted from the line art in the ABS-1 manual. | OUTDIR/abs1-front-black.png, abs1-front-white.png, abs1-rear-black.png, abs1-rear-white.png (default OUTDIR: PRODUCTS.BITBUDDY/SIMULATION/assets/); SCRATCH/man600-1.png (the 600 dpi render, reused if present) | 3 commits, 2026-12-04 – 2026-12-06 |
| [`build_catalog.js`](#t-tools-simulation-build-catalog-js) | active | The device simulator's plugin catalogue, siumulation-plugins/plugins.js, rebuilt from _manifest.json and the plugins. | siumulation-plugins/plugins.js (window.SIM_CATALOG and window.SIM_PLUGIN_FILES) | 3 commits, 2026-12-04 – 2026-12-06 |
| [`dms-mpasm.py`](#t-tools-simulation-dms-mpasm-py) | one-off | A minimal MPASM-compatible assembler for the DMS-1 front-panel PIC sources (PIC16C73B / PIC16F73). | nothing (prints the word count, last address, RAM use, and the differences against the hex) | 4 commits, 2026-12-04 – 2026-12-06 |
| [`make_previews.js`](#t-tools-simulation-make-previews-js) | active | Preview pictures for siumulation-index.html: one PNG per ready plugin, its front panel as the simulator draws it. | <repo>/SIMULATION/<id>.png beside each plugin, in its device's repository | 3 commits, 2026-12-04 – 2026-12-06 |
| [`silk_extract.py`](#t-tools-simulation-silk-extract-py) | active | Cut real panel silkscreen out of a Ward-Beck "... SILK (CURVE).pdf" for the device simulator. | OUTDIR/<name>.png for each NAME:BOX:COLOUR given (the device repo's SIMULATION/assets/); --marks writes nothing | 3 commits, 2026-12-04 – 2026-12-06 |

Notes here: [BUILD_BRIEF.md](simulation/BUILD_BRIEF.md), [CDR_PASS.md](simulation/CDR_PASS.md), [CORRECTIONS.md](simulation/CORRECTIONS.md).

## tools/shuffler_sidecars/

The Data Shuffler collation: a `.md` sidecar beside every file of WBS - DATA SHUFFLER (hash pass, then write pass); its logs are what it did.

| Tool | Status | Purpose | Result | History |
|---|---|---|---|---|
| [`core.py`](#t-tools-shuffler-sidecars-core-py) | library | Shared helpers for the WBS - DATA SHUFFLER sidecar generator (run.py) and its extractors. | nothing | 3 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/__init__.py`](#t-tools-shuffler-sidecars-extractors-init-py) | — | The sidecar extractors, one module per file family; run.py loads each and core.py states their contract. | — | 3 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/asm.py`](#t-tools-shuffler-sidecars-extractors-asm-py) | one-off | Sidecar text for assembly sources, compiler and assembler listings, linker scripts and maps, and firmware images. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/csource.py`](#t-tools-shuffler-sidecars-extractors-csource-py) | one-off | Sidecar text for C-family and other high-level sources: each function with its signature, comment, parameters and calls. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/eda_cad.py`](#t-tools-shuffler-sidecars-extractors-eda-cad-py) | one-off | Sidecar text for PCB, schematic and mechanical-CAD files: the design's parts, nets, layers and labels, not raw dumps. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/fpga_project.py`](#t-tools-shuffler-sidecars-extractors-fpga-project-py) | one-off | Sidecar text for FPGA project, constraint, script and schematic-symbol files: devices, pins, sources, settings. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/misc.py`](#t-tools-shuffler-sidecars-extractors-misc-py) | one-off | Sidecar text for archives, Java bytecode, images, audio and video, build and shell scripts, and files with no extension. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/office.py`](#t-tools-shuffler-sidecars-extractors-office-py) | one-off | Sidecar text for office documents and spreadsheets: Word, RTF, WordPerfect, PowerPoint, Excel, CSV, Access and more. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/pdf.py`](#t-tools-shuffler-sidecars-extractors-pdf-py) | one-off | Sidecar text for PDFs: every page's text in reading order, running headers and footers dropped. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/textdocs.py`](#t-tools-shuffler-sidecars-extractors-textdocs-py) | one-off | Sidecar text for plain text, markup, logs, reports and config files, typed by their content. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/verilog.py`](#t-tools-shuffler-sidecars-extractors-verilog-py) | one-off | Sidecar text for Verilog and SystemVerilog: modules with ports and parameters, functions, tasks, blocks, instances. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`extractors/vhdl.py`](#t-tools-shuffler-sidecars-extractors-vhdl-py) | one-off | Sidecar text for VHDL: entities, architectures, processes, functions, components, packages, signals, instances. | nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys) | 4 commits, 2026-11-18 – 2026-12-06 |
| [`run.py`](#t-tools-shuffler-sidecars-run-py) | one-off | Write a <file>.md sidecar beside every file in WBS - DATA SHUFFLER, so each file can be searched and read as text. | hash: tools/shuffler_sidecars/hashes.tsv; write: <file>.md beside every file in the archive, and write_log.tsv (files that failed); test: <out>/<rel>.md and <out>/_test_log.tsv (default out: preview/) | 4 commits, 2026-11-18 – 2026-12-06 |

## tools/stl/

3D models: STL files made from the archive's drawings (Node, its own package.json).

| Tool | Status | Purpose | Result | History |
|---|---|---|---|---|
| [`make_stl.mjs`](#t-tools-stl-make-stl-mjs) | active | STL files of the modules: <module repo>/MECHANICAL/<Mxxx>.stl from its <Mxxx>.model.json. | <module repo>/MECHANICAL/<Mxxx>.stl | 3 commits, 2026-11-27 – 2026-12-06 |
| [`module_model.js`](#t-tools-stl-module-model-js) | — | A module as a 3-D model from its wbs-model/1 JSON (tools/module_models.py): the front panel with the holes and cut-outs its drawing draws, the knobs of its controls, and the PC card (or rack chassis) behind it. The same code makes the STL files (tools/stl/make_stl.mjs, under node) and the STL viewer (2026/stl.html, which imports this file from tools/stl/): three.js is passed in, so neither needs the other's way of loading it. | — | 1 commit, 2026-12-06 – 2026-12-06 |

## Tutorials

Click a tool for its function, inputs, result, whether it is safe to rerun, how to use it and what it did.

### tools/

<details id="t-tools-apply-audit-py"><summary><code>apply_audit.py</code> — Apply the picture audit (tools/audit_images.py) to the repo clones: the highest resolution wins, then the sharpest.</summary>

From AUDIT_DIR/losers.tsv, for each loser inside a repo clone under G_DIR (the clone is found by walking up to the folder that holds .git, so the family folders MODULES/<CAT>/, CONSOLE/ ... work): winner in the same repo the loser goes (git rm); its note goes too when the winner has one, else it becomes the winner's note winner in another repo exact copy: kept (each repo stays whole); thumbnail / same picture: upgraded, i.e. replaced by the winner's file under the loser's name (the winner's extension), note kept Losers outside the repos (2026/, hard drive recovery/, _stage/) are only reported. The winner is copied before the loser is removed, and files are unlinked before they are replaced (many are hard links to the archive's own copy). A repo with uncommitted changes is skipped. Each repo is committed and pushed.

- **Reads:** AUDIT_DIR/losers.tsv (from tools/audit_images.py), the pictures and their notes (<file>.md or OCR/<file>.md)
- **Writes:** in each repo clone: pictures removed or replaced, notes moved or extended, one commit, a push
- **Status:** active (first run 2026-11-26)
- **Rerun:** yes; files gone or moved since the audit are left for the next audit, repos with changes are skipped
- **Needs:** git (push rights to the WardBeckSystems repos), standard library only
- **Related:** tools/audit_images.py, tools/wbs_home.py

- **Did:** 3 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-26: tools: audit_images.py (thumbnails and duplicate pictures; the highest resolution wins, then the sharpest), apply_audit.py

Usage:

```sh
python3 tools/apply_audit.py --help
python3 tools/apply_audit.py AUDIT_DIR --dry-run                # the counts per action, nothing changed
python3 tools/apply_audit.py AUDIT_DIR                          # every repo under WBSps.ca/Github.WardBeckSystems
python3 tools/apply_audit.py AUDIT_DIR G_DIR --repos NAME ...   # only these repos
python3 tools/apply_audit.py AUDIT_DIR --skip PREFIX ...        # leave repos starting so (another session's)
```

Tutorial:

1. Run tools/audit_images.py first, and open its AUDIT_DIR/index.html: check a sample of groups by eye
   ("the same picture" can be wrong for screenshots of pages with the same layout, RULEBOOK 4.5).
2. Run this with --dry-run and read the counts: drop / upgrade per repo, exact copies kept, gone since the audit.
3. Use --skip for repos another session is working in, then run it for real.
4. Read each repo's line: -dropped ~upgraded and "pushed"; a PUSH FAILED repo is committed locally only.

Source: [apply_audit.py](apply_audit.py)

</details>

<details id="t-tools-apply-dwg-names-py"><summary><code>apply_dwg_names.py</code> — Put the drawing number in every drawing's file name as [DWG ##-###-##-###], the sign that the file is a drawing.</summary>

It reads the drawing-number audit (tools/audit_dwg_numbers.py). For each drawing with one ##-###-##-### number: the number already in the name -> replaced in place, with the size letter in front of it ("B 14-109-02-001", "B14-029-06-001" -> "[DWG 14-109-02-001]") the number only on the drawing -> put in after the year and the model ("1985 - M462C - [DWG ...] - ...") What was made from the drawing follows it: the (traced) / (EXTRACTED) files, the OCR note, the KiCad sheet. Links and names in the repo's pages (.md .html .json .svg .kicad_sch .js .txt) and in PAGES/ are rewritten, captions included. Left alone (listed in the plan): CAD sources (OrCAD .SCH/.DSN, Tango .PCB, AutoCAD .DWG ... other files point at them by name), the raw Engineering/H drive copy and ENGINEERING.* repos, old site copies, derived files, drawings showing two different numbers, OCR noise, and any rename whose new name is taken. Repos are found in the family folders through tools/wbs_home.py.

- **Reads:** tools/dwg_number_audit.tsv, the drawings in WBSps.ca/Github.WardBeckSystems, PAGES/
- **Writes:** tools/dwg_renames.tsv (the plan, also on --dry-run); the renamed files in the clones; rewritten pages in the clones and in PAGES/; tools/dwg_touched.txt (every file changed, for each repo's commit)
- **Status:** active (first run 2026-11-27: 1,718 drawings renamed)
- **Rerun:** yes; a drawing already named [DWG ...] is OK-bracketed in a fresh audit and not touched. Run the audit again first: the plan is only as fresh as dwg_number_audit.tsv. It does not commit.
- **Needs:** standard library only
- **Related:** tools/audit_dwg_numbers.py, tools/wbs_home.py, tools/audit_site.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/apply_dwg_names.py --help
python3 tools/apply_dwg_names.py --dry-run          # write the plan (tools/dwg_renames.tsv) and the counts only
python3 tools/apply_dwg_names.py                    # rename, rewrite the links, list what changed
```

Tutorial:

1. Run tools/audit_dwg_numbers.py to refresh tools/dwg_number_audit.tsv.
2. Run this with --dry-run and read tools/dwg_renames.tsv: every "rename" row, and why the others were left.
3. Make sure no other session is working in the clones it renames in, then run it.
4. Commit each repo with only its files from tools/dwg_touched.txt, and the PAGES/ changes in WBSps.ca with
   `git commit -- <paths>`. Then look for links still pointing at the old names (tools/audit_site.py --only offline).

Source: [apply_dwg_names.py](apply_dwg_names.py)

</details>

<details id="t-tools-apply-module-moves-py"><summary><code>apply_module_moves.py</code> — Make the archive pipeline follow moved module files: every path that named a moved file names its new place.</summary>

The pipeline still thinks in 2026-relative module paths (Modules/<CAT>/<M>/...; 2026/Modules is a folder of links into the module clones, tools/modules_home.py). Given a list of moves (old <TAB> new, both 2026-relative), it rewrites, as whole file names only (raw, or URL-encoded with %20 / quote()): the timeline database every text column of every table that holds a "Modules/" path 2026/_catalog/drive and 2026/_catalog/traces the 256-slice maps keyed by path, re-sharded (FNV-1a, as make_drive_links.py / drive_lookup.js) every .md .html .js .json .csv .svg .txt file under 2026/ (the pipeline's working tree; links are not followed, so the clones themselves are not touched) The site's own pages at the WBSps.ca root link the clones by their WBSps.ca/Github.WardBeckSystems/ paths: those are fixed by tools/relink_media.py, not here.

- **Reads:** tools/module_moves.tsv (tools/sort_module_folders.py) or the --moves file (e.g. tools/module_category_moves.tsv from tools/recategorize_modules.py); tools/pipeline/wbs_timeline.db (-> 2026/timelines/); 2026/
- **Writes:** the database rows, 2026/_catalog/drive/*.json and traces/*.json, the text files under 2026/ (in place)
- **Status:** active (pipeline follow-up of tools/sort_module_folders.py and tools/recategorize_modules.py; first run 2026-11-25, the module files sorted into kind folders)
- **Rerun:** yes; a path already moved no longer matches an old name. --dry-run counts without writing
- **Needs:** standard library only (sqlite3)
- **Related:** tools/sort_module_folders.py, tools/recategorize_modules.py, tools/modules_home.py, tools/relink_media.py

- **Did:** 3 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: make_subassemblies.py --copy-drawings: every sub-assembly's drawings duplicated into its repo from the repos they come from (tools/subassembly_copies.…

Usage:

```sh
python3 tools/apply_module_moves.py --help
python3 tools/apply_module_moves.py --dry-run                     # counts per table / map / files, nothing written
python3 tools/apply_module_moves.py                               # database, catalog maps and 2026 files
python3 tools/apply_module_moves.py --moves tools/module_category_moves.tsv --db-only
```

Tutorial:

1. Run it right after the tool that moved the files and wrote the moves list (sort_module_folders.py,
   recategorize_modules.py), and after tools/modules_home.py has rebuilt the 2026/Modules links.
2. Stop any pipeline run that writes the database first; then try --dry-run and read the counts.
3. Run it. The database is changed in place: keep a copy if the counts look surprising.
4. Then fix the site's links with tools/relink_media.py and check with tools/audit_site.py --only offline.

Source: [apply_module_moves.py](apply_module_moves.py)

</details>

<details id="t-tools-audit-dwg-numbers-py"><summary><code>audit_dwg_numbers.py</code> — Audit whether every schematic and mechanical drawing carries its drawing number in its name as [DWG ##-###-##-###].</summary>

Read-only for the archive. It walks every clone in WBSps.ca/Github.WardBeckSystems (the repo of each file is read with tools/wbs_home.py path_re, so the family folders work) and takes as a drawing any file in a SCHEMATICS, MECHANICAL, KICAD, ORCAD or DRAWINGS folder, any CAD file, any file with a traced json or a title-block sidecar, and any file whose name holds a number. Software, photo, video and XTM repos, MANUALS/PHOTOS/OCR folders and the (traced)/(EXTRACTED) derivatives are left out. For each drawing it looks for ##-###-##-### numbers in: name the file name itself title the sidecar's title block ("- **Drawing:**", "- **Title:**") / the traced json's sheet.number ocr the sidecar's full OCR text, the traced json's words content text inside the file (PDF text of the first 20 pages, DXF/SVG/SCH text, printable strings of DWG/CDR/...) and gives it a status: OK-bracketed, in-name-not-bracketed, found-inside-not-in-name, near-miss-only (only a short or joined form like 701-02-101) or none-found.

- **Reads:** every drawing file under WBSps.ca/Github.WardBeckSystems, its .md sidecar (beside it or in the repo's OCR/), its "(traced).json"
- **Writes:** tools/dwg_number_audit.tsv (one row per drawing), tools/DWG-NUMBER-AUDIT.md (summary and lists)
- **Status:** active (first run 2026-11-27)
- **Rerun:** yes; read-only for the archive, both outputs are overwritten. Slow: it reads every drawing and runs pdftotext on each PDF
- **Needs:** pdftotext (poppler-utils) for PDF text; otherwise standard library
- **Related:** tools/apply_dwg_names.py, tools/wbs_home.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/audit_dwg_numbers.py --help
python3 tools/audit_dwg_numbers.py                  # audit, write the two outputs, print the summary
```

Tutorial:

1. Run it after drawings were added or renamed. It prints the head of DWG-NUMBER-AUDIT.md when done.
2. Read tools/DWG-NUMBER-AUDIT.md: counts per status and per repo family, and the first 60 of each list.
3. Rename with tools/apply_dwg_names.py (it reads dwg_number_audit.tsv); drawings that show more than one
   number need a human pick.

Source: [audit_dwg_numbers.py](audit_dwg_numbers.py)

</details>

<details id="t-tools-audit-images-py"><summary><code>audit_images.py</code> — Find thumbnails and duplicate pictures, and say which copy wins: the highest resolution, then the sharpest.</summary>

Every picture under the ROOTs (hard links count once) is measured once: its size in pixels, a 64-bit difference hash (dHash, of the picture shrunk to 9x8 grey), a 256-bit one, a 32x32 grey copy and a sharpness score (variance of its edges at a common 512 px scale). Pictures are then grouped: exact same bytes (sha256) same the same picture: dHash within 6 bits, the same aspect ratio (within 3 %) and a close 32x32 match: re-saves, resizes, thumbnails thumbnail a member of a group that is at most a quarter of the winner's pixels, or named like one (_small, thumb, -150x150 ...) Names that say "a different shot or sheet" (camera frame numbers, drawing numbers, issue, sheet, page, module, figure) keep two look-alikes apart: they are listed as similar, not grouped. The winner of each group has the most pixels, then is the sharpest, then the biggest file. Pictures under 48 px either way (web bullets, spacers, icons), near-blank pages and Doxygen graphs are counted but not grouped. Each file is named by its repo (tools/wbs_home.py path_re, so the family folders MODULES/<CAT>/ ... are read right) or by its source tree.

- **Reads:** every .jpg .jpeg .png .gif .bmp .tif .tiff .webp under the ROOTs (generated folders such as _previews, _catalog, thumbs, target, node_modules are left out); OUT_DIR/cache.json from an earlier run
- **Writes:** OUT_DIR/audit.json (every group, winner first), OUT_DIR/losers.tsv (loser, winner, kind, loser_in, winner_in), OUT_DIR/similar.tsv (look-alikes kept apart), OUT_DIR/index.html (the report, thumbnails of each group side by side), OUT_DIR/thumbs/, OUT_DIR/cache.json (the measurements, keyed by path, size and mtime)
- **Status:** active (first run 2026-11-26)
- **Rerun:** yes; only new or changed pictures are measured again, every output in OUT_DIR is rewritten
- **Needs:** Pillow, numpy; 12 worker processes; a first run over the whole home folder takes a long time
- **Related:** tools/apply_audit.py, tools/wbs_home.py, tools/drop_thumbnails.py

- **Did:** 3 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/audit_images.py --help
python3 tools/audit_images.py OUT_DIR ROOT [ROOT ...]          # audit the ROOTs, report in OUT_DIR
python3 tools/audit_images.py logs/picture_audit WBSps.ca/Github.WardBeckSystems
```

Tutorial:

1. Pick an OUT_DIR outside the repos (logs/... or the scratch folder) and keep it between runs: its cache.json
   saves re-measuring every picture.
2. Give as ROOTs the folder of the repo clones (WBSps.ca/Github.WardBeckSystems) and any source trees to compare
   against; files outside the repos are reported only, never changed by tools/apply_audit.py.
3. Open OUT_DIR/index.html: winners are outlined in green. Check a sample of each kind by eye before acting
   (RULEBOOK 4.5: screenshots of different pages with the same layout can look the same).
4. Apply the result with tools/apply_audit.py OUT_DIR (try --dry-run first).

Source: [audit_images.py](audit_images.py)

</details>

<details id="t-tools-audit-site-py"><summary><code>audit_site.py</code> — Check that the links and sub-links of WBSps.ca work, offline on disk and politely on the live site.</summary>

Five audits, each passes or fails with every finding listed: doors the front doors answer: wbsps.ca, www.wbsps.ca, the GitHub Pages site, xtm.wbsps.ca, ward-beck.ca; and wbsps.ca keeps the path when it redirects (wbsps.ca/X -> Pages/X) build the last GitHub Pages build succeeded and was built from origin/main (gh api) offline every published page (git ls-files *.html) and every link in it, checked on disk, no network: missing the target is not in the repo at all unpublished the target is on disk but git does not publish it (ignored / untracked) case the target exists only in another letter case (Pages is case-sensitive) anchor #name points at no id / name on the target page (a warning: scripts make some) submodule the target is inside a submodule (served only if that repo is public): counted, not failed crawl a live sample: from the home page, every internal link N levels deep (--depth, at most --pages pages), and every link, picture, script and stylesheet on those pages requested from the live site external a live sample (--external) of the links that leave the site: GitHub repos, Google Drive, others Requests are paced per host and a 429 waits and tries again (GitHub Pages turns away a crawler in a hurry). tools/relink_media.py imports published() and audit_offline() from here.

- **Reads:** the WBSps.ca git index (git ls-files) and its pages on disk; the live sites and external links (network); GitHub's Pages builds (gh api)
- **Writes:** OUT/audit.json (everything), OUT/report.html (the report); default OUT is logs/site_audit/
- **Status:** active (also a library: imported by tools/relink_media.py)
- **Rerun:** yes; read-only for the site, overwrites the two report files. Exit status 0 only when every audit passes
- **Needs:** standard library; git; gh (logged in) for the build audit; network for doors, crawl and external
- **Related:** tools/relink_media.py, tools/smoke_test.py, tools/pages_build.py

- **Did:** 3 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/audit_site.py --help
python3 tools/audit_site.py --only offline                   # the on-disk check only, no network
python3 tools/audit_site.py                                  # all five audits
python3 tools/audit_site.py --depth 3 --pages 600 --external 120 --seed 2
```

Tutorial:

1. After moving files or rebuilding pages, run --only offline first: it needs no network and finds every
   missing, unpublished or wrong-case link. Fix them (tools/relink_media.py for moved media), then run it again.
2. After a push, wait for the Pages build, then run the full audit. "rate-limited" lines are not failures:
   GitHub answered 429; run again later.
3. Open logs/site_audit/report.html: each audit's findings, and for offline a table by part of the site.
4. "refused" external links turn robots away (401/403/429): check those by hand in a browser.

Source: [audit_site.py](audit_site.py)

</details>

<details id="t-tools-build-plugins-py"><summary><code>build_plugins.py</code> — Build, test and deploy every module plugin, then prove REAPER boots and loads each one.</summary>

Plugins come from three places: every module clone with a SOFTWARE/plugin crate (the clones in WBSps.ca/Github.WardBeckSystems/MODULES/, listed by tools/modules_home.py), the plugin repos that are not a module's (PLUGIN_REPOS: Ward-Beck-Watermark, found with tools/wbs_home.py), and members of Ward-Beck-Plugin-Core's own workspace (CORE_PLUGINS: the MXL bridge). For each: 1. cargo test --no-default-features the DSP's own tests 2. cargo xtask bundle <crate> --release target/bundled/<crate>.vst3 and .clap 3. deploy the VST3 into ~/.vst3 and the CLAP into ~/.clap, the folders on REAPER's plug-in path (reaper.ini vstpath) 4. REAPER REAPER starts (-nosplash, on an empty test project of its own), runs a ReaScript that puts every plugin on a track as VST3 and as CLAP, checks each loaded with its parameters, writes the result and quits. A REAPER that does not boot, or a plugin that does not load, fails.

- **Reads:** the plugin crates (Cargo.toml, src/*.rs), Ward-Beck-Plugin-Core (the submodule at the WBSps.ca root, which has the bridge member) and its build-shims/linux
- **Writes:** each crate's target/ (cargo), ~/.vst3/<crate>.vst3 and ~/.clap/<crate>.clap (replaced), a temporary REAPER project and script (removed after)
- **Status:** active
- **Rerun:** yes; rebuilds incrementally and replaces the deployed bundles. Exit status 0 only when every step passed
- **Needs:** cargo (Rust) with the nih-plug xtask, the Linux build shims of Ward-Beck-Plugin-Core, REAPER (~/opt/REAPER/reaper, /opt/REAPER/reaper or on /usr), network for cargo's first fetch
- **Related:** tools/modules_home.py, tools/wbs_home.py, Ward-Beck-Plugin-Core/

- **Did:** 6 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-03: MXL bridge: Plugin-Core gains wbs-mxl and the WBS MXL Bridge plugin (VST3 / CLAP conduit to MXL); the Tap meters external flows at MXL media time; bui…

Usage:

```sh
python3 tools/build_plugins.py --help
python3 tools/build_plugins.py                  # everything
python3 tools/build_plugins.py M464 M404        # some modules (codes; WATERMARK, MXLBRIDGE for the others)
python3 tools/build_plugins.py --no-build       # deploy what is built and test it in REAPER
python3 tools/build_plugins.py --no-reaper      # build and deploy only
python3 tools/build_plugins.py --update-core    # cargo update -p wbs-panel first (new Plugin-Core)
```

Tutorial:

1. Close REAPER first: the test refuses to run beside one that is open. If REAPER hangs on start, check that
   the default audio input is not the XTM bridge (pactl get-default-source).
2. After a change to Plugin-Core, push it and run with --update-core: module crates take wbs-panel from GitHub.
3. Run it and read the lines: "ok N tests, VST3 + CLAP bundled", "deployed", then one OK/FAIL line per plugin
   and format from REAPER. ALL PASSED at the end, or the count of failures.
4. A FAIL shows the last 25 lines of cargo's output; fix the crate in its module repo and run that code alone.

Source: [build_plugins.py](build_plugins.py)

</details>

<details id="t-tools-create-module-repos-sh"><summary><code>create_module_repos.sh</code> — Make every module folder of the old 2026/Modules/<CATEGORY>/<Mxxx> layout its own GitHub repo, MODULES.<CAT>.<Mxxx>.</summary>

For each module folder it writes the README (tools/make_module_readmes.py), commits the files WBSps.ca tracked there into a new git repo with a media-free .gitignore, creates WardBeckSystems/MODULES.<CAT>.<Mxxx> with gh (waiting out GitHub's "too quickly" limit), pushes, and swaps the folder for a submodule in WBSps.ca. A folder that is already a submodule only gets its README pushed. At the end it commits and pushes WBSps.ca.

- **Reads:** 2026/Modules/<CAT>/<M>/ (the files WBSps.ca tracked there), .gitmodules, GitHub (gh)
- **Writes:** a git repo in each module folder, the GitHub repos, .gitmodules + submodule links in WBSps.ca (committed and pushed), logs/create_module_repos.log
- **Status:** one-off (done 2026-11-25: the module folders became MODULES.<CAT>.<M> repos; they now live in WBSps.ca/Github.WardBeckSystems/MODULES/ and 2026/Modules is only a folder of links, tools/modules_home.py)
- **Rerun:** do not: the old layout is gone, and its final step is a bare `git commit` of the shared WBSps.ca index, which takes other sessions' staged work (RULEBOOK 6.1). Finished modules are skipped if it is run.
- **Needs:** bash, git, gh (logged in to an account that can create repos in WardBeckSystems), flock, python3
- **Related:** tools/make_module_readmes.py, tools/modules_home.py, tools/create_repos.py, tools/wbs_home.py

- **Did:** 2 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-25: Module folders sorted by kind: SCHEMATICS / MECHANICAL / PINOUTS / MANUALS / PHOTOS / SOFTWARE / KICAD / OCR

Usage:

```sh
  tools/create_module_repos.sh --help
  tools/create_module_repos.sh                          # every module under 2026/Modules
  tools/create_module_repos.sh AMPLIFIERS POWER         # every module in these categories
  tools/create_module_repos.sh 2026/Modules/LOGIC/M201  # one module folder
Settings (environment): OWNER=WardBeckSystems VISIBILITY=public PAUSE=30 (s between new repos)
  WAIT=300 (s to wait when GitHub says "too quickly") TRIES=20 NO_PARENT_COMMIT=1 (no WBSps.ca commit / push)
```

Tutorial:

1. Kept as the record of how the module repos were made. New repos today: tools/create_repos.py (a queue of
   repos) or tools/make_project_repos.py, with paths from tools/wbs_home.py (nest / repo_dir).
2. If it is ever run again: set NO_PARENT_COMMIT=1, then commit .gitmodules and the new links yourself with
   `git commit -- <paths>`.
3. Read logs/create_module_repos.log: OK / SKIP / FAIL / WAIT per module, and the totals at the end.

Source: [create_module_repos.sh](create_module_repos.sh)

</details>

<details id="t-tools-create-repos-py"><summary><code>create_repos.py</code> — Create the queued WardBeckSystems repos on GitHub and push their local clones, one at a time.</summary>

The queue is tools/repo_queue.json: a list of {"name", "path" (the local clone, relative to the WBSps.ca root), "visibility" ("public" / "private"), "description"}. For each entry not marked done it creates the repo with gh (a repo that exists already is only pushed), adds the origin remote and pushes HEAD to main. GitHub limits repo creation ("too many repositories, too quickly"): on that answer it waits 3 minutes and tries again, never gives up. A pushed entry is marked "done": true in the queue, so a rerun carries on where it stopped; entries added to the queue while it runs are taken too. A queued path that no longer exists (the clones were nested by family since) is found again by the repo's name (tools/wbs_home.py repo_dir).

- **Reads:** tools/repo_queue.json, each queued clone, GitHub (gh repo view)
- **Writes:** the GitHub repos (gh repo create), each clone's origin remote and its push, "done" marks in the queue
- **Status:** active (the 105 queued repos of 2026-11-27 are all done; add entries to queue more)
- **Rerun:** yes; done entries are skipped, an existing repo is only pushed
- **Needs:** git, gh (logged in to an account that can create repos in WardBeckSystems), network
- **Related:** tools/wbs_home.py, tools/make_project_repos.py, tools/create_module_repos.sh

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Transformers repo (tools/make_transformers.py: a folder per type, drawings with their notes beside them); tools/create_repos.py + repo_queue.json: the…

Usage:

```sh
python3 tools/create_repos.py --help
python3 tools/create_repos.py --dry-run          # the entries it would take, nothing created or pushed
python3 tools/create_repos.py                    # create and push every entry not done yet
```

Tutorial:

1. Make the local clone first (git init, a first commit) where tools/wbs_home.py nest(name) says it belongs.
2. Add an entry to tools/repo_queue.json: name, path (e.g. WBSps.ca/Github.WardBeckSystems/<nest>), visibility,
   description. Private repos (PRODUCTS.*, ENGINEERING.*, RECOVERY.*) must never become submodules (RULEBOOK 1.5).
3. Run with --dry-run, check the list, then run it for real. It may wait for GitHub for a long time: leave it.
4. Afterwards each entry has "done": true; register public repos as submodules and commit with explicit paths.

Source: [create_repos.py](create_repos.py)

</details>

<details id="t-tools-deploy-sh"><summary><code>deploy.sh</code> — Deploy the XTM console to its web host in one step, then check that the public sites still answer.</summary>

It runs XTM.WBSps.ca/deploy.py (which bumps the XTM version, builds it and uploads it by FTP), passing every argument on to it, and then runs tools/smoke_test.py, which requests wbsps.ca, xtm.wbsps.ca and the GitHub Pages mirror and logs what answered. Either step is skipped with a note when its script is not there.

- **Reads:** XTM.WBSps.ca/ (the XTM submodule at the WBSps.ca root and its deploy.py), tools/smoke_test.py, the network
- **Writes:** the XTM's version bump (package.json), its build, the files on the FTP site; logs/smoke_test.log
- **Status:** active
- **Rerun:** yes; every run bumps the XTM version again and uploads a new build
- **Needs:** bash, python3, npm (the XTM build), FTP credentials (docker/.env or the environment), network
- **Related:** XTM.WBSps.ca/deploy.py, tools/smoke_test.py, tools/audit_site.py

- **Did:** 3 commits, 2026-11-22 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/deploy.sh --help
tools/deploy.sh                     # deploy the XTM (patch bump), then the smoke test
tools/deploy.sh --bump minor        # any deploy.py option is passed on (python3 XTM.WBSps.ca/deploy.py --help)
```

Tutorial:

1. Commit or at least review the XTM change first: deploy.py builds what is on disk.
2. Run tools/deploy.sh from anywhere; it finds the WBSps.ca root from its own place in tools/.
3. Read the smoke test lines at the end: every endpoint should answer. Its log is logs/smoke_test.log.
4. Commit the build as "Build x (deployed)", staging only the build files (see the XTM's own docs).

Source: [deploy.sh](deploy.sh)

</details>

<details id="t-tools-disperse-documents-py"><summary><code>disperse_documents.py</code> — Empty the DOCUMENTS repo: every file moved into the repo it is about (user, 2026-12-06: "i want it emptied and all the shmooo inside dispersed to the repo of meningfulness").</summary>

A file goes, with its note (.md) and its tracings ("<name> (traced).dxf/.json"), to the first of: sub-assembly a drawing number 14-nnn-tt-sss or "SA14-nnn" in its name -> SUBASSEMBLY.SA14-nnn job a job number (YY### / YY####, as in 94022-01-002) in its name -> CONSOLE.<job>… / INTERCOM.<job>… module "Mnnn" or a module drawing number nnn-tt-sss in its name -> MODULES.<CAT>.Mnnn… console model a model (L1202A, R1400, ST3642 …) in its name -> CONSOLE.MODEL.<model> its note the same, read from the note's "job number" line and summary (scans named 2021-3-16-23-40-9.jpg) its folder _catalog/documents_routes.tsv (members' photos, ads, papers, unidentified drawings …) A job with no repo yet gets one (CONSOLE.<job>-<client> or INTERCOM.<job>-<client>, the client from 2026/timelines/data/jobs.csv, intercom when its drawings say IFB / matrix / MicroCOM …): made locally here and queued in tools/repo_queue.json for tools/create_repos.py. In a MODULES / SUBASSEMBLY repo a file goes into its kind folder (tools/module_layout.py kind_of), its note into OCR/. A note's relative wiki links are made absolute (the site). The DOCUMENTS folder pages (index.html, made by the old site build) go to the Trash (tools/trash_log.csv). Most of DOCUMENTS was copies: a file already in a public repo byte for byte, or the same original (its note's SHA-256) as another version there, is not moved again. Its group (file, note, tracings) is removed from DOCUMENTS (git history keeps it) and its old path points at the copy. When the DOCUMENTS version is the bigger picture (more pixels), it replaces the repo's copy under the repo's name first (highest resolution wins).

- **Reads:** the DOCUMENTS clone (git ls-files), _catalog/documents_routes.tsv, 2026/timelines/data/jobs.csv, the repo clones (tools/wbs_home.py)
- **Writes:** the files moved into the clones, committed (explicit paths) and pushed, in commits under 1.5 GB; new job clones + tools/repo_queue.json entries; _catalog/documents_dispersed.tsv (old path -> repo, path); _catalog/moved/ (viewer: DOCUMENTS/<old path> -> the clone path); the site's github.com/…/DOCUMENTS links
- **Status:** one-off (2026-12-06)
- **Rerun:** yes; what has left DOCUMENTS is not seen again. --dry-run writes the plan only
- **Needs:** git, gh (WardBeckSystems), gio (Trash); tools/wbs_home.py, tools/module_layout.py
- **Related:** tools/distribute_to_repo.py, tools/relink_media.py, tools/module_layout.py, tools/create_repos.py

- **Did:** 1 commit, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: DOCUMENTS repo emptied: every file in the repo it is about

Usage:

```sh
python3 tools/disperse_documents.py --help
python3 tools/disperse_documents.py --dry-run      # plan: counts per repo, $TMP/documents_plan.tsv
python3 tools/disperse_documents.py                # move, commit, push; queue new repos
python3 tools/create_repos.py                      # then: create and push the new job repos
```

Tutorial:

1. Run --dry-run and read the counts per repo and the plan file. A wrong home: add or fix a line in
   _catalog/documents_routes.tsv (folder -> repo).
2. Run it. Then tools/create_repos.py for the new job repos, and tools/make_project_repos.py --index.
3. Commit the site's changed pages, _catalog/moved/ and _catalog/documents_dispersed.tsv (explicit paths).

Source: [disperse_documents.py](disperse_documents.py)

</details>

<details id="t-tools-disperse-engineering-py"><summary><code>disperse_engineering.py</code> — Empty the site's Engineering/ folder into the repos the files are about (user, 2026-12-06: "clean this folder out ... move accordingly delete when done").</summary>

Engineering/ held the engineering builds of 2026-11: board conversions (PCB/<board>/: KiCad project, top/bottom SVGs, board.json, README), CAM and plot files, OrCAD files, module IO and RTO-144 sheets, KiCad symbols, and a page for each folder. Most of it was already copied into the repos. For each file: copy the same bytes are in a public repo -> removed here older/newer a file of the same name sits where its folder's copies are (its home: the repo folder that holds the same bytes as its siblings; in IO/ and KICAD/ the siblings are the files of the same module) -> the newer one is kept (here newer: it replaces the repo's) moved no counterpart, its folder has a home -> into that folder routed no home: by the sub-assembly (SA14-nnn / 14-nnn), module (Mnnn) or product folder its path names -> SUBASSEMBLY / MODULES repo (KICAD/ for boards and symbols, PINOUTS/ for IO and RTO-144, SCHEMATICS/ for CAM, plots, OrCAD) or the product's folder in its PRODUCTS repo page index.html (the folder pages) -> Trash (the repo's README is its page) Whatever has no home and no route is listed and left: nothing is guessed.

- **Reads:** git ls-files Engineering, every public clone (tools/wbs_home.py), tools/disperse_documents.copies_index
- **Writes:** the clones (files moved / replaced), committed with explicit paths and pushed; the Trash + tools/trash_log.csv; _catalog/engineering_dispersed.tsv (old path -> repo, path, how); the site's links to Engineering/ pages
- **Status:** one-off (2026-12-06)
- **Rerun:** yes; what has left Engineering/ is not seen again. --dry-run writes the plan only
- **Needs:** git, gh, gio; tools/wbs_home.py, tools/disperse_documents.py
- **Related:** tools/disperse_documents.py, tools/relink_media.py, tools/engineering/link_subassemblies.py

- **Did:** not in git history

Usage:

```sh
python3 tools/disperse_engineering.py --dry-run     # counts and $TMPDIR/engineering_plan.tsv
python3 tools/disperse_engineering.py               # move, commit, push, trash, relink
```

Source: [disperse_engineering.py](disperse_engineering.py)

</details>

<details id="t-tools-distribute-to-repo-py"><summary><code>distribute_to_repo.py</code> — Move a local folder's files into its repo clone in WBSps.ca/Github.WardBeckSystems, commit, push, slim .git.</summary>

Files are MOVED (same disk, no extra space); a file already in the clone with the same size is just removed from SRC, a different one is a conflict and stays in SRC. PSDs in SRC are first turned into JPEGs (tools/psd_to_jpg.py). OS clutter and build output (Thumbs.db, .pyc, .o, SOFTWARE/plugin/target/ ...) are skipped. Media (PDFs, images, scans) is committed: the clone's .gitignore is replaced by a junk-only one; files over 100 MB go through Git LFS (or are zipped first with --zip-big). Commits are cut at about 1.5 GB so each push stays under GitHub's 2 GB limit. After a verified push the clone's .git is swapped for a blobless clone of the remote (history stays on GitHub, files stay on disk), because committed media would otherwise sit on the disk twice.

- **Reads:** SRC (its files, or with --untracked-only what SRC's own git does not track), the clone (CLONE, a path or a repo name found with tools/wbs_home.py repo_dir), its origin remote
- **Writes:** the files moved from SRC into the clone (SRC's emptied folders removed), the clone's .gitignore and .gitattributes, its commits and pushes, a new blobless .git (unless --no-slim)
- **Status:** active
- **Rerun:** yes; what is already in the clone is skipped (and removed from SRC when the same size). Refuses a clone with uncommitted changes
- **Needs:** git, git-lfs (for files over 100 MB), zip (--zip-big), push rights to the repo; tools/psd_to_jpg.py (Pillow)
- **Related:** tools/wbs_home.py, tools/psd_to_jpg.py, tools/relink_media.py, tools/make_project_repos.py

- **Did:** 7 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/distribute_to_repo.py --help
python3 tools/distribute_to_repo.py SRC CLONE --dry-run     # counts: to move, already there, junk, conflicts
python3 tools/distribute_to_repo.py SRC CLONE               # move, commit, push, slim
python3 tools/distribute_to_repo.py SRC MODULES.INPUT-PRE-AMPS.M460M-Input-Module --sub PHOTOS
```

Tutorial:

1. Make sure the repo exists on GitHub and is cloned where tools/wbs_home.py says (nest / repo_dir), with
   nothing uncommitted in it.
2. Run with --dry-run: read the counts and the conflicts (a file of the same name and another size in the clone).
3. Decide on the big files: --max-mb leaves the biggest in SRC (LFS quota), --zip-big zips what zips well,
   --local-only keeps third-party installers on disk only (gitignored).
4. Run it. Check the last line (the new HEAD and the size of .git) and that SRC is empty or holds only what
   was meant to stay. Then fix the links that named SRC (tools/relink_media.py).

Source: [distribute_to_repo.py](distribute_to_repo.py)

</details>

<details id="t-tools-drop-thumbnails-py"><summary><code>drop_thumbnails.py</code> — Take web thumbnails ('<name>_small.jpg') off the wiki pages when the full-size '<name>' is on the same page.</summary>

The _small copies were the old website's thumbnails of the pictures beside them. For each page it lists the picture file names linked there, and drops every '<stem>_small.<ext>' whose '<stem>' (any extension) is linked on the same page. On .html pages it removes the gallery tile and the file-table row; on .md pages the table row. A thumbnail that is the only copy of its picture stays.

- **Reads:** PAGES/*.html and PAGES/*.md at the WBSps.ca root (or the pages named on the command line)
- **Writes:** the same pages, rewritten in place without the thumbnail entries
- **Status:** one-off (done 2026-11-27: 668 thumbnail entries removed from 146 wiki pages)
- **Rerun:** yes; idempotent, a page with no thumbnail beside its picture is not touched
- **Needs:** standard library only
- **Related:** tools/make_module_readmes.py (leaves the thumbnails out of the module READMEs), tools/audit_images.py

- **Did:** 2 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Web thumbnails left out: _small copies of a picture shown beside them removed from 146 wiki pages (668 entries, tools/drop_thumbnails.py) and every mo…

Usage:

```sh
python3 tools/drop_thumbnails.py --help
python3 tools/drop_thumbnails.py --dry-run                # count what it would remove, nothing written
python3 tools/drop_thumbnails.py                          # every PAGES/*.html and *.md
python3 tools/drop_thumbnails.py PAGES/M466.html ...      # only these pages
```

Tutorial:

1. Run it after a page generator has put _small thumbnails back on the wiki pages.
2. Start with --dry-run: it prints how many entries would go from how many pages.
3. Run it, then look at a rewritten page in the browser: each gallery keeps its full-size picture.
4. Commit the changed pages with explicit paths (git commit -- PAGES/...).

Source: [drop_thumbnails.py](drop_thumbnails.py)

</details>

<details id="t-tools-eagle2kicad-pcb-py"><summary><code>eagle2kicad_pcb.py</code> — Turn an Eagle XML board (.brd) into a KiCad board (.kicad_pcb) with KiCad's own importer, headless.</summary>

KiCad has no fixed target for some Eagle layers (Pads, Vias, Origins, Test, Restrict, Drills, Holes, Milling, Measures, and every user layer 53 and up). For those it opens a layer-mapping dialog; headless there is none, and the importer dies with std::bad_alloc or IO_ERROR. So the board is first rewritten into a temporary copy: Milling items go to Dimension (Edge.Cuts), other items on those layers go to tDocu inside packages and Document elsewhere, and the unmappable layer definitions are removed. The copy is loaded with pcbnew's Eagle plug-in, a project is loaded beside the output (SaveBoard asserts and aborts without one) and the board is saved.

- **Reads:** one Eagle XML .brd file (any path; e.g. a board in a CONSOLE.* or MODULES.* repo clone)
- **Writes:** the .kicad_pcb named on the command line (its folder is made if needed); KiCad may write the .kicad_pro beside it when the project is loaded
- **Status:** active
- **Rerun:** safe: rewrites the output board from the .brd each time; the .brd itself is never changed
- **Needs:** KiCad 9 with its Python module (pcbnew), run with the python that KiCad's pcbnew is installed for
- **Related:** tools/kicad_checks.py, tools/wbs_home.py

- **Did:** 2 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: tools: eagle2kicad_pcb.py (Eagle .brd -> .kicad_pcb headless: layers KiCad cannot auto-map crash the importer, so their items are moved first; project…

Usage:

```sh
python3 tools/eagle2kicad_pcb.py --help
python3 tools/eagle2kicad_pcb.py IN.brd OUT.kicad_pcb    # convert one board, print footprints / tracks / layers
```

Tutorial:

1. Find the Eagle board (an XML .brd: it starts with <?xml and has <eagle>). Old binary Eagle files will not load.
2. Choose the output beside it, in the same repo clone (wbs_home.repo_dir(name) finds the clone).
3. Run the conversion. If you are experimenting with the layer table, cap memory first (ulimit -v) so a crash in
   the importer cannot take the machine with it.
4. Read the printed line: footprints, tracks, copper layers and which Eagle layers were moved where.
5. Open the board in KiCad, check Edge.Cuts and the moved drawings, then run the DRC with tools/kicad_checks.py.

Source: [eagle2kicad_pcb.py](eagle2kicad_pcb.py)

</details>

<details id="t-tools-explode-manual-py"><summary><code>explode_manual.py</code> — Split big PDF manual packages into a folder per section, each piece under 1 MB, with its OCR beside it.</summary>

For each package listed in _catalog/manual_sections.json (repo, file, folder, title, sections with their page ranges), in that repo's clone: <folder>/<section>/ gets the section's pages as a PDF, cut by Ghostscript so it keeps only the fonts and pictures it uses (pdfseparate + pdfunite when gs fails); a piece over 1 MB is halved until each part is under it. Beside each piece goes <piece>.md, its pages' OCR taken from the package's note (### Page n). The folder gets a README.md page map. The package and its note are then removed with git rm, and _catalog/exploded.json records {old file name: its first piece, from the WBSps.ca root} so old links still open the manual. A package already removed is rebuilt from git's last copy of it. (User: "the R2K manual should have been exploded".)

- **Reads:** _catalog/manual_sections.json; each package PDF and its .md note in its repo clone (wbs_home.repos()), or git history of the clone when it was already exploded
- **Writes:** in each clone, <folder>/<section>/*.pdf + .md and <folder>/README.md, and `git rm` of the package (staged in the clone, not committed); _catalog/exploded.json
- **Status:** active
- **Rerun:** safe: each section folder is emptied and rebuilt, the same pieces come out; exploded.json is updated
- **Needs:** Ghostscript (gs), poppler-utils (pdfseparate, pdfunite), git
- **Related:** tools/relink_media.py, tools/make_console_series_pages.py, tools/wbs_home.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: R2K: the manuals exploded by section, and the console on the index

Usage:

```sh
python3 tools/explode_manual.py --help
python3 tools/explode_manual.py --dry-run     # print each package's README page map, no PDFs cut
python3 tools/explode_manual.py               # cut every package listed, git rm the packages
```

Tutorial:

1. Add the package to _catalog/manual_sections.json: repo, file (path in the clone), folder (where the sections
   go), title, about, and sections as [name "NN - Title", first page, last page, what].
2. Run --dry-run and read the page map: every page of the package should be in one section.
3. Run it. Check a few pieces open, are under 1 MB, and that their .md holds the right pages' text.
4. In the clone: commit and push the new folders and the removal. Then commit _catalog/exploded.json in WBSps.ca
   with an explicit path, and run tools/relink_media.py so site links reach the first piece.

Source: [explode_manual.py](explode_manual.py)

</details>

<details id="t-tools-export-cpp-modules-py"><summary><code>export_cpp_modules.py</code> — File each module's part of the earlier C++ plugin suite (2030.env/vst, CLAP) into the module's own repo.</summary>

For each module in MODULES (its index in the suite, its vst/ folder, CLAP descriptor, parameter builder and build plans), the module's SOFTWARE/cpp/ is emptied and refilled with copies: vst/ (PluginProcessor, PluginEditor, CMakeLists.txt, README.md), dsp/ (the core headers and sources it includes, followed include by include), shell/ (ClapSingleEntry.cpp and registry.cpp: its descriptor, parameter table and createPluginInstance case, cut out of ClapModuleRegistry.cpp by brace matching), gui/ (its blocks of ModuleGuiLayouts.hpp and CircuitDiagramDefinitions.hpp, the panel art module_<index>_*.svg), notes/ (the build plan), <Mxxx>.json (the module's MODULE_CATALOG entry from web/module_catalog.py plus its CLAP id and name) and a README.md. Only what the module needs, copied: the suite itself is not changed.

- **Reads:** 2030.env/vst (clap_wrapper/ClapModuleRegistry.cpp, ClapSingleEntry.cpp, core/, <module dirs>), 2030.env/web/module_catalog.py and web/static/svg, 2030.env/modules/*_Build_Plan.md
- **Writes:** <module clone>/SOFTWARE/cpp/ for each module (found through tools/modules_home.py), replaced whole
- **Status:** one-off (done 2026-11-26: filed M404/M464, M402, M462A, M462B, M522B, M406, M7880, M467, M466/M466M, M472, M405D; 2030.env is no longer in WBSps.ca, so it stops with a message)
- **Rerun:** would replace each module's SOFTWARE/cpp/ whole; only possible with a 2030.env checkout at the WBSps.ca root
- **Needs:** standard library only
- **Related:** tools/modules_home.py, tools/build_plugins.py

- **Did:** 4 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Products/Modules: the 382 module repos moved from 2026/Modules into Products/Modules/<CATEGORY>/<Mxxx> (submodules); 147,661 links pointed there (tool…

Usage:

```sh
python3 tools/export_cpp_modules.py --help
python3 tools/export_cpp_modules.py M464 M406      # only these modules
python3 tools/export_cpp_modules.py                # every module in MODULES
```

Tutorial:

1. Only if the 2030 C++ suite changes and its modules' copies must follow: put a 2030.env checkout back at the
   WBSps.ca root (the tool stops when it is missing).
2. Add or fix the module's row in MODULES (suite index, codes, vst dir, descriptor, params builder, plans).
3. Run it for one module first and read SOFTWARE/cpp/README.md and shell/registry.cpp in the clone.
4. Commit and push in the module's clone; then record its gitlink in WBSps.ca with an explicit path.

Source: [export_cpp_modules.py](export_cpp_modules.py)

</details>

<details id="t-tools-fix-link-parens-py"><summary><code>fix_link_parens.py</code> — Encode ( ) and ' again in markdown links: move_relink.py once wrote them literally, which breaks the links.</summary>

Every markdown and HTML page git knows in the site (tracked, or untracked and not ignored) is read. A markdown link ](path) whose path holds a balanced ( ) group, and looks like a file or folder (it has a / or a %20; web and javascript: links are left alone), gets ( ) ' written as %28 %29 %27. A page is written only when something changed. (The HREF pattern for href= / src= attributes is defined but was never used: only markdown links are changed.)

- **Reads:** every *.md and *.html of the WBSps.ca checkout (git ls-files)
- **Writes:** those pages, in place, where a markdown link was re-encoded
- **Status:** one-off (done 2026-11-27: after tools/move_relink.py pointed 147,661 links at Products/Modules)
- **Rerun:** safe and idempotent: a link already encoded has no literal ( ) left, so a second run changes nothing
- **Needs:** standard library only; git
- **Related:** tools/move_relink.py, tools/relink_media.py

- **Did:** 2 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Products/Modules: the 382 module repos moved from 2026/Modules into Products/Modules/<CATEGORY>/<Mxxx> (submodules); 147,661 links pointed there (tool…

Usage:

```sh
python3 tools/fix_link_parens.py --help
python3 tools/fix_link_parens.py --dry-run          # count the pages and links it would change, nothing written
python3 tools/fix_link_parens.py                    # re-encode them in place
```

Tutorial:

1. Run it only after a mass relink that may have written raw ( ) into markdown link targets.
2. Run --dry-run first and read the counts; 0 pages means there is nothing to do.
3. Run it for real, then `git diff --stat` and look at a few changed links in a markdown viewer.
4. Commit only the changed pages, with explicit paths (other sessions share the index).

Source: [fix_link_parens.py](fix_link_parens.py)

</details>

<details id="t-tools-fix-module-pages-py"><summary><code>fix_module_pages.py</code> — Bring the site's module pages in line after modules changed category or moved into their repo clones.</summary>

Four passes, each writing a page only when its text changes. 1. PAGES/<M>.md/.html: for every module listed in tools/module_categories.tsv, the category link, label, data-cat and front-matter category follow the module's category now (from .gitmodules, tools/modules_home.py). 2. PAGES/Category-<CAT>.md/.html: each module's table row moves to its category's page (a new category's page is made from UNSORTED's); PAGES/Modules.md/.html list every category with its count. 3. Products/Modules/index.html and <CAT>/index.html, the front-panel card pages: rebuilt from .gitmodules (skipped now that Products/ is gone). 4. Viewer links ?f=../Products/Modules/<CAT>/<M>/<file> (the old flat layout) are pointed at the file in the module's clone, found by its name; a link with no single file of that name is left as it was.

- **Reads:** tools/module_categories.tsv, tools/module_names.tsv, .gitmodules (modules_home.modules()), PAGES/*.md/.html, the module clones (file names); Products/Modules/ when it still exists
- **Writes:** PAGES/<M>.*, PAGES/Category-*.*, PAGES/Modules.*, viewer links in PAGES/*; Products/Modules/**/index.html only if Products/Modules is there
- **Status:** one-off (done 2026-11-27: after the module categories moved and the modules went into their clones)
- **Rerun:** safe and idempotent: a second run finds nothing to change
- **Needs:** standard library only
- **Related:** tools/modules_home.py, tools/relink_media.py, tools/wbs_home.py

- **Did:** 2 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: make_subassemblies.py --copy-drawings: every sub-assembly's drawings duplicated into its repo from the repos they come from (tools/subassembly_copies.…

Usage:

```sh
python3 tools/fix_module_pages.py --help
python3 tools/fix_module_pages.py --dry-run      # list how many pages would change, nothing written
python3 tools/fix_module_pages.py                # rewrite the pages that changed
```

Tutorial:

1. After moving a module to another category, add a row (code, from, to) to tools/module_categories.tsv and
   re-register its submodule under the new category name.
2. Run --dry-run: it prints the viewer links it could and could not point at the clones, and the page count.
3. Run it, then `git diff --stat -- PAGES` and open a moved module's page and both category pages.
4. Commit the pages with explicit paths.

Source: [fix_module_pages.py](fix_module_pages.py)

</details>

<details id="t-tools-forum-quotes-py"><summary><code>forum_quotes.py</code> — File what the WBSps.ca forum (Simple Machines, 2006\|39 - 2014\|47) said about each module in the module's repo.</summary>

The forum's MySQL dumps are parsed without a database (newest dump first; an older one adds the posts the newer one lost): boards, topics, posts, attachments. A topic belongs to a module when its subject names the module (the whole topic) or a post does (that post); M470s and M470AS find M470. Only what the forum showed its readers is kept: subject, board, date, poster's forum name, post. E-mail addresses, IPs and member records never leave the dump; e-mail addresses and phone numbers written in a post are taken out; [quote] replies are dropped. Each attachment is compared (SHA-256) with every file of the archive (wbs_timeline.db): one the archive has is linked to that copy; the rest are copied into the module's PHOTOS/FORUM/ and OCR'd by tools/pipeline/ocr_media.py, their text folded under the picture.

- **Reads:** 2026/_private/wbsps - website ARCHIVE/**/tandapho_WBSPS*.sql.gz and its attachments/ folders (private, never published); 2026/timelines/wbs_timeline.db (files, documents, pages); tools/module_names.tsv; the module folders (tools/modules_home.py: 2026/Modules/<CAT>/<M> links into the clones)
- **Writes:** <module>/FORUM.md (whole, every run) and <module>/PHOTOS/FORUM/<year> - forum <id> - <name> (new attachments, kept when already there); the OCR rows ocr_media.py adds to wbs_timeline.db
- **Status:** active
- **Rerun:** safe: FORUM.md is rewritten from the dumps; attachments already copied are kept, OCR reads each file once
- **Needs:** standard library; for OCR the archive's OCR venv (public/extractors/ocr_tool/venv-gpu, easyocr + torch) or --no-ocr
- **Related:** tools/make_module_readmes.py, tools/module_specs.py, tools/pipeline/ocr_media.py, tools/modules_home.py

- **Did:** 5 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/forum_quotes.py --help
python3 tools/forum_quotes.py --no-ocr M470          # one module, attachments copied but not read
python3 tools/forum_quotes.py                        # every module the forum names, with OCR
```

Tutorial:

1. Check the private dump folder and wbs_timeline.db are there (the pipeline's working tree, 2026/).
2. Run it for one module with --no-ocr and read its FORUM.md: no e-mail address or phone number should be left.
3. Run it for all modules (OCR takes a while on new attachments).
4. Run tools/make_module_readmes.py --insert <clone> so each README links its FORUM.md; then commit and push
   each module clone and record the gitlinks with explicit paths.

Source: [forum_quotes.py](forum_quotes.py)

</details>

<details id="t-tools-internal-parts-py"><summary><code>internal_parts.py</code> — Publish Ward-Beck's own internal parts: the WBS 10-0XX potentiometers, the Elma knobs and caps, the switch caps.</summary>

The data, _catalog/internal_parts.json, was gathered from every parts list, schematic, standard-parts drawing, the 1995 item master and the 2015 ERP, label and vintage-stock lists in the archive. From it this writes the "Internal parts" section of PARTS.md and PARTS.html (between <!-- internal-parts --> markers, plus a contents line); the potentiometers' own wiki sheet PAGES/Potentiometers.md, rendered to .html and to WBS-10SeriesPotentiometers.htm with the site's renderer (tools/pipeline/make_html.py) and the chrome copied from PAGES/Transformers.html; the register PAGES/Register-Potentiometers-10-0XX.md/.html and its line on PAGES/Registers; the Potentiometers repo clone (a folder per number with its README, the 10-014 and 10-015 drawings copied in); and the links that name the sheet on index.html, Home.md and Home.html. Elma numbers seen only in parts lists are spelled out from the number. Nothing is guessed: a blank taper means no source prints one. render_wiki() is also used by tools/split_parts.py.

- **Reads:** _catalog/internal_parts.json; PARTS.md, PARTS.html; PAGES/Transformers.html (the chrome); index.html, Home.*, PAGES/Registers.*; the repo list (wbs_home.repos()) for module links; the drawings in the PHOTOS and MODULES.INPUT-PRE-AMPS.M470-Input-Module clones
- **Writes:** PARTS.md, PARTS.html (the section); PAGES/Potentiometers.md/.html; WBS-10SeriesPotentiometers.htm; PAGES/Register-Potentiometers-10-0XX.md/.html; PAGES/Registers.md/.html; index.html, Home.md, Home.html (a link, once); the Potentiometers clone (wbs_home.repo_dir('Potentiometers')): README.md, <pn>/README.md, drawings and their notes
- **Status:** active (render_wiki is a library: imported by tools/split_parts.py)
- **Rerun:** safe: every section and file is replaced between its markers or rewritten whole; links are added only once
- **Needs:** standard library only (imports tools/pipeline/make_html.py, which needs its own packages)
- **Related:** tools/split_parts.py, tools/pipeline/make_parts.py, tools/pipeline/make_html.py, tools/wbs_home.py

- **Did:** 7 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: WBS 10 Series Potentiometers: own sheet (WBS-10SeriesPotentiometers.htm) and repo WardBeckSystems/Potentiometers, a folder per number like the Transfo…; 2026-12-06: WBS 10 Series Potentiometers done like the Transformers: wiki sheet PAGES/Potentiometers.md → .html (site renderer + chrome), the same sheet at WBS-10…

Usage:

```sh
python3 tools/internal_parts.py --help
python3 tools/internal_parts.py               # rewrite every page, sheet, register and the Potentiometers clone
```

Tutorial:

1. Change the data, not the pages: edit _catalog/internal_parts.json (potentiometers, knobs, knob_caps,
   switch_caps, pot_numbers_unused, pot_misreads), each fact from a source in the archive.
2. Run it again after anything rebuilds PARTS.md / PARTS.html (the pipeline), or the section is gone.
3. Look at PARTS.html#internal-parts, PAGES/Potentiometers.html and the register in a browser.
4. `git -C <Potentiometers clone> status`: commit and push the clone, then commit the WBSps.ca pages and the
   gitlink with explicit paths.

Source: [internal_parts.py](internal_parts.py)

</details>

<details id="t-tools-kicad-checks-py"><summary><code>kicad_checks.py</code> — Run KiCad's own checks on every KiCad file of the archive: ERC on each schematic, DRC on each board.</summary>

The public repos are the submodules registered in .gitmodules under the home folder (private repos are never registered). In each clone, git lists the committed .kicad_sch and .kicad_pcb files with their blob ids. Each new or changed file is checked with `kicad-cli sch erc` or `kicad-cli pcb drc` (all severities, JSON report, 5 minutes at most, several at a time); a file whose blob is unchanged keeps its last result. Violations are counted by severity and kind, and kept (up to 250 per file) with their items and positions. viewer.html shows a schematic or board with KiCanvas and lists its violations beside it; PAGES/KiCad-Checks.html is the index. A schematic traced from a scan is lines with no parts yet, so its open wire ends are expected, not faults.

- **Reads:** .gitmodules; the KiCad files committed in each public clone under WBSps.ca/Github.WardBeckSystems (wbs_home); the last _catalog/kicad_checks/index.json
- **Writes:** _catalog/kicad_checks/index.json (one row per file: repo, folder, path, blob, check, counts by severity, the commonest kinds, KiCad version) and _catalog/kicad_checks/<repo>.json (every violation of that repo's files); a repo's file is removed when it has no checked files left
- **Status:** active
- **Rerun:** safe: only files whose blob changed are checked again (all with --force); the JSON is rewritten each run
- **Needs:** KiCad 9 (kicad-cli on PATH), git
- **Related:** tools/eagle2kicad_pcb.py, tools/symbol_synth.py, tools/wbs_home.py, viewer.html

- **Did:** 3 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: KiCad files drawn on the site (KiCanvas) with KiCad's own checks: ERC on 1,810 schematics, DRC on 67 boards (kicad-cli, tools/kicad_checks.py)

Usage:

```sh
python3 tools/kicad_checks.py --help
python3 tools/kicad_checks.py --only CONSOLE.EuroConsole       # check one repo's files (repeat --only for more)
python3 tools/kicad_checks.py                                  # every public repo, changed files only
python3 tools/kicad_checks.py --force --jobs 4                 # check everything again, 4 at a time
```

Tutorial:

1. Commit the KiCad file in its repo clone first: only committed files are checked, by blob id.
2. Make sure the repo is a registered submodule (in .gitmodules); private repos are never checked.
3. Run with --only <repo> for a quick look; the last lines name the files kicad-cli could not check.
4. Open PAGES/KiCad-Checks.html (and the file in viewer.html) and read the violations; fix the data, not the output.
5. Run without --only before committing _catalog/kicad_checks/ (with --only the index keeps rows of files that
   may since have gone).

Source: [kicad_checks.py](kicad_checks.py)

</details>

<details id="t-tools-make-advertisements-repo-py"><summary><code>make_advertisements_repo.py</code> — Fill the ADVERTISEMENTS repo clone with the ads, brochures and press, each picture with its note beside it.</summary>

Walks the archive's 2026/ADVERTISEMENTS folder (the pipeline's working tree) for pictures and PDFs. A file the site's build bans, or that is private (make_site.py's is_banned and PRIVATE_SRC), is left out. Each kept file is hard-linked into the clone (copied when a hard link is not possible; one already there is kept), and its note is written beside it as <file>.md, scrubbed of logins and e-mail addresses by make_site.scrub. Then the repo's README.md and .gitignore (tools/module.gitignore) are written.

- **Reads:** 2026/ADVERTISEMENTS/** (pictures, PDFs and their .md notes); tools/pipeline/make_site.py (ban list, scrub)
- **Writes:** the ADVERTISEMENTS clone (wbs_home.repo_dir('ADVERTISEMENTS')): the pictures (hard links), <file>.md notes, README.md, .gitignore
- **Status:** one-off (done 2026-11-27: built WardBeckSystems/ADVERTISEMENTS from the archive)
- **Rerun:** safe: existing pictures are kept, notes, README and .gitignore are overwritten with the same content
- **Needs:** standard library only (imports tools/pipeline/make_site.py)
- **Related:** tools/pipeline/make_site.py, tools/pipeline/make_ad_timeline.py, tools/wbs_home.py

- **Did:** 5 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 -I tools/make_advertisements_repo.py --help
python3 -I tools/make_advertisements_repo.py --dry-run    # count what it would file and leave out, nothing written
python3 -I tools/make_advertisements_repo.py              # file the pictures and notes into the clone
```

Tutorial:

1. Only needed again when new ads or press are added to 2026/ADVERTISEMENTS by the pipeline.
2. Run --dry-run and compare the counts with the clone (`git -C <clone> ls-files | wc -l`).
3. Run it, then `git -C <clone> status` to see the new pictures and notes; check a note has no e-mail address.
4. Commit and push in the clone (as WardBeckSystems), then record its gitlink in WBSps.ca with an explicit path.

Source: [make_advertisements_repo.py](make_advertisements_repo.py)

</details>

<details id="t-tools-make-console-series-pages-py"><summary><code>make_console_series_pages.py</code> — Write the console series pages, PAGES/Series-<name>.md and .html, for Renaissance, R2K and R2K Cool Grey.</summary>

The facts of each series (what it is, read from its manuals; dated evidence; sizes; modules; specifications) are in SERIES below, each with where it was read. The files come from 2026/Consoles/Models/R series (Renaissance)/<folder> (the pipeline's working tree; the same folders are in the CONSOLE.MODEL.R-series-Renaissance clone), each series taking the files its 'take' rule picks; web thumbnails (<name>_small beside <name>) and traced copies are left out. Each page shows a large lead picture, the manuals split by section (tools/explode_manual.py, read from the clone's section READMEs), then every photo, drawing and manual as a Google Drive tile with its note, then the text. The .html is the markdown rendered into the chrome of PAGES/Project-R2K.html. The consoles index gets a "Console series" section, index.html rows for R2K and R2K Cool Grey after R1400, the project pages a link, and the CONSOLE.MODEL.R2K clone's README a "The console" block.

- **Reads:** 2026/Consoles/Models/R series (Renaissance)/**; 2026/_catalog/drive/*.json (Drive ids, make_drive_links.py); _catalog/exploded.json; the CONSOLE.MODEL.R-series-Renaissance clone (section READMEs); PAGES/Project-R2K.html
- **Writes:** PAGES/Series-Renaissance, Series-R2K, Series-R2K-Cool-Grey (.md and .html); PAGES/Consoles.md/.html (the section); index.html (series rows); PAGES/Project-Renaisance.* and Project-R2K.* (a link, once); README.md of the CONSOLE.MODEL.R2K clone (the block between <!-- console: --> markers)
- **Status:** active
- **Rerun:** safe: the pages are rewritten whole and every inserted section or row is replaced, not doubled
- **Needs:** python package markdown
- **Related:** tools/explode_manual.py, tools/make_project_repos.py, tools/pipeline/make_drive_links.py, tools/wbs_home.py

- **Did:** 5 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: R2K: the manuals exploded by section, and the console on the index

Usage:

```sh
python3 tools/make_console_series_pages.py --help
python3 tools/make_console_series_pages.py      # write the three series pages and the links to them
```

Tutorial:

1. Change a fact in SERIES (with its source in the archive), or add files to the series' folders.
2. If a manual was split since, run tools/explode_manual.py first so its sections show here.
3. Run it; it prints each page with its file count. Open PAGES/Series-R2K.html: lead picture, sections, tiles.
4. Check `git diff --stat` touches only the pages named above; commit WBSps.ca with explicit paths and the
   CONSOLE.MODEL.R2K clone's README in its own repo.

Source: [make_console_series_pages.py](make_console_series_pages.py)

</details>

<details id="t-tools-make-job-repos-py"><summary><code>make_job_repos.py</code> — Sort every Ward-Beck console and intercom job in 2026/Consoles by job number, into the Console and Intercom repos.</summary>

Jobs are named YY#### (two-digit year, four-digit number): 5-digit numbers as written in the 1970s and early 1990s (73035, 94021) are padded (730035, 940021), and folders of the same job are merged. A job is an intercom when its name and its drawings' names say so (INTERCOM, MicroCOM, MiniCOM, IFB, matrix, communications system, crosspoint ...) more than they say console; INTERCOM_JOBS / CONSOLE_JOBS settle the rest by hand. Media are hard links to the archive's own files and stay offline (tools/module.gitignore); every file git would keep (the .md notes) is replaced by the published site's copy (PUBLISHED: private and banned files left out, logins and e-mail addresses scrubbed), and one not on the site is left out. Each job gets a README; each repo a README and jobs.csv. Console folders with no job number go under Console/_other/. The helpers (collect, kind_of, files_of, page, safe, yr, SRC, PUBLISHED, REPOS, TOP) are what tools/make_project_repos.py builds on: since 2026-11-26 every project is its own repo (CONSOLE.*, INTERCOM.*) and Console / Intercom are submodule indexes, so this script's own run is history.

- **Reads:** 2026/Consoles/<decade>/<job folders>; 2026/timelines/data/jobs.csv (years); PUBLISHED (Products/Consoles, the site's old copy: gone now, see Status)
- **Writes:** (old layout) Console/ and Intercom/ at the WBSps.ca root: every job folder, README.md, jobs.csv, .gitignore, after emptying them (only .git, .gitignore, .gitmodules are kept)
- **Status:** library (imported by tools/make_project_repos.py); its own run is one-off (done 2026-11-26: the job-number Console and Intercom repos), superseded by tools/make_project_repos.py. Console/ and Products/ are gone, so a real run stops with a message; --dry-run still counts the jobs.
- **Rerun:** a real run empties and rebuilds Console/ and Intercom/ at the root (the old layout): do not, use tools/make_project_repos.py
- **Needs:** standard library only; git
- **Related:** tools/make_project_repos.py, tools/make_console_series_pages.py, tools/wbs_home.py

- **Did:** 4 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/make_job_repos.py --help
python3 tools/make_job_repos.py --dry-run     # count the jobs by kind (console / intercom) and the folders with no
                                              # job number, nothing written
python3 tools/make_job_repos.py               # stops: the old Console/ folder is gone (see tools/make_project_repos.py)
```

Tutorial:

1. To see how the archive's job folders group and sort, run --dry-run: it reads 2026/Consoles only.
2. To build the project repos, use tools/make_project_repos.py (it imports this module's helpers).
3. To file a job by hand as intercom or console, add its number to INTERCOM_JOBS or CONSOLE_JOBS here; both
   tools follow it.

Source: [make_job_repos.py](make_job_repos.py)

</details>

<details id="t-tools-make-module-readmes-py"><summary><code>make_module_readmes.py</code> — Write the README.md of each module repo: its folders, its data, and every picture shown from Google Drive.</summary>

For a module folder (2026/Modules/<CAT>/<M>, a link into the module's clone; a clone path is turned into that link): the title (module_repo_names.title), the first year in its file names, a link to its wiki page, a table of the kind folders that hold something (tools/module_layout.py), the forum, Specifications and Circuit description block (between <!-- module data --> markers), then a section per kind: every picture and PDF as a Drive thumbnail linked to its Drive copy (from 2026/_catalog/drive, made by make_drive_links.py; files shared privately listed as links, files not on Drive left out), the RTO-144 pin table from RTO.json, the KiCad and SOFTWARE files. Web thumbnails (<x>_small beside <x>) and traced copies are not shown. With --insert, only the data block is put into a README already in a clone. readme(), load_drive() and pin_table() are also used by regen_module_readmes.py and pinout_build.py.

- **Reads:** the module folders (tools/modules_home.py) and their files: RTO.json, Specifications.json, CircuitDescription.json, FORUM.md, OCR/; 2026/_catalog/drive/*.json (Drive ids)
- **Writes:** <module>/README.md (whole; with --insert only the block between the module-data markers)
- **Status:** active (also a library: imported by tools/regen_module_readmes.py and tools/pinout_build.py)
- **Rerun:** safe: each README is rewritten from the module's files; --insert replaces its own block
- **Needs:** standard library only
- **Related:** tools/regen_module_readmes.py, tools/module_layout.py, tools/modules_home.py, tools/pinout_build.py, tools/forum_quotes.py, tools/module_specs.py

- **Did:** 11 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/make_module_readmes.py --help
python3 tools/make_module_readmes.py 2026/Modules/AMPLIFIERS/M124        # one module's README
python3 tools/make_module_readmes.py --insert <clone> ...               # only the forum/specs/circuit block
python3 tools/make_module_readmes.py                                    # every module's README
```

Tutorial:

1. Refresh what the README shows first: the Drive map (tools/pipeline/make_drive_links.py), RTO.json
   (tools/pinout_build.py), Specifications.json / CircuitDescription.json (tools/module_specs.py), FORUM.md
   (tools/forum_quotes.py).
2. Run it for one module and read the README on GitHub's preview or a markdown viewer: thumbnails load, the
   counts in the folder table match the folders.
3. For every module use tools/regen_module_readmes.py (it also commits and pushes each clone).
4. Otherwise commit and push in each clone, then record its gitlink in WBSps.ca with an explicit path.

Source: [make_module_readmes.py](make_module_readmes.py)

</details>

<details id="t-tools-make-module-svg-gallery-py"><summary><code>make_module_svg_gallery.py</code> — svg.html: every module and its SVGs on one page, with the PODs and R2K modules from their simulator art.</summary>

Each module shows its front panel (MECHANICAL/<M> - front panel.svg, from 2026/_catalog/panels via module_extras.py) or, when it has none, its best traced drawing as a stand-in; folded under it, every traced drawing ("<scan> (EXTRACTED).svg" beside its scan in SCHEMATICS / MECHANICAL / PINOUTS) and the scans with no traced SVG yet (linked to viewer.html). Below the modules: every POD (front and rear) and every R2K module, drawn from the simulator art in each device repo's SIMULATION/assets (siumulation-plugins/_manifest.json "dir"). A search box and a filter (with a panel / no panel / drawings not traced) work in the page. Every link is relative to where the page is written.

- **Reads:** the module folders (2026/Modules/<CAT>/<M> links to the clones, tools/modules_home.py) and their kind folders; siumulation-plugins/_manifest.json and each SIMULATION/assets/; the PRODUCTS.PODS and CONSOLE.MODEL.R2K clones (tools/wbs_home.py)
- **Writes:** the page, by default Products/Modules/svg.html (or --out PATH)
- **Status:** broken (its home Products/Modules/ was removed 2026-12-04 with the rest of Products/ and the page with it; it refuses the default until the user chooses a new home: pass --out). Fixed 2026-12-06: the POD and R2K sections crashed on the many simulator asset folders and read the gone 2026/Products/PODS and Consoles/.
- **Rerun:** safe: the page is written whole each time
- **Needs:** standard library
- **Related:** tools/make_panels.py, tools/module_extras.py, tools/modules_home.py, tools/make_symbol_showcase.py

- **Did:** 8 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/make_module_svg_gallery.py --help
python3 tools/make_module_svg_gallery.py --dry-run                    # the counts the page would show; nothing written
python3 tools/make_module_svg_gallery.py --out PAGES/Module-SVGs.html # write the page there (links made relative to it)
```

Tutorial:

1. Decide where the page lives on the site (Products/ is gone); pass that path with --out every time.
2. Run after new panels or traces (tools/make_panels.py, tools/module_extras.py), then the site skin
   (tools/pipeline/page_chrome.py) if the page should wear it.
3. Open the page: modules with no front panel show "no front panel yet"; use the filter to list them.
4. Commit the page with an explicit path.

Source: [make_module_svg_gallery.py](make_module_svg_gallery.py)

</details>

<details id="t-tools-make-panels-py"><summary><code>make_panels.py</code> — A front panel as vectors for every module: 2026/_catalog/panels/<M>.svg (module_extras.py links each one into the module repo as MECHANICAL/<M> - front panel.svg).</summary>

Each panel comes from the best thing in the archive that shows the module's face, in this order: cad CorelDRAW / CAD panel art (tools/panels.json "cad": an SVG already converted from the .cdr / .dwg) traced a front-panel drawing the drawing tracer turned into vectors ("<drawing> (EXTRACTED).svg": FRONT PANEL, ESCUTCHEON, FACE PLATE, SILK, PANEL LAYOUT): its line work and lettering, cropped to the panel layout a -04- module layout (or other mechanical drawing) that draws the front panel, cropped the same way drawing such a drawing not traced yet: the crop traced here (tools/pipeline/trace_svg.cjs, line-art preset) photo a front photo or data-sheet picture: the face squared up from four corners (tools/panels.json "quad") and traced from its light/dark edges none nothing in the archive shows the panel: a plain outline, marked data-from="none", with a small note The crop is found by shape: two long parallel edges closed top and bottom, tall and narrow (a module), with the most drawn parts (knobs, keys, meters, lettering) inside. tools/panels.json overrides any module: a source file, a box (fractions of the upright sheet), four corners of a photo, panel art, or "none" with the reason; "long" draws a whole-console sheet larger so the one strip cut out of it keeps its detail; "note" is kept as data-note. Console modules (the M900 series, built into Renaissance consoles) are drawn under the console job's number, so the console drawings in 2026/Consoles whose title names the module are searched too, with the "layouts" tools/m900_series.json lists. Every panel is portrait (a panel drawn sideways is stood up); <svg data-from="<repo>/<path>" data-kind="<kind>"> records where it came from. It never draws a control or legend that is not in the source.

- **Reads:** the module folders (2026/Modules/<CAT>/<M> links to the clones, tools/modules_home.py) and their kind folders; 2026/Consoles; 2026/timelines/wbs_timeline.db (scan rotations, read only); tools/panels.json; tools/m900_series.json. Paths in panels.json and m900_series.json are '<repo>/<path in the repo>', found with tools/wbs_home.py (an entry still naming a 2026/ path is read from 2026/).
- **Writes:** 2026/_catalog/panels/<M>.svg (only when it changed); --report a TSV; --sheet contact-sheet PNGs; --propose numbered candidate PNGs and a JSON of boxes for tools/panels.json
- **Status:** active (built 2026-11-25; M900 console drawings added 2026-11-25)
- **Rerun:** safe: each panel is rebuilt from its sources and written only when the SVG text changed; slow (traces scans)
- **Needs:** numpy, opencv-python (cv2), Pillow, cairosvg (--sheet); node (tools/pipeline/trace_svg.cjs, for untraced drawings)
- **Related:** tools/wbs_home.py, tools/module_extras.py, tools/module_models.py, tools/symbol_synth.py, tools/panels.json, tools/m900_series.json, tools/pipeline/trace_svg.cjs, tools/make_module_svg_gallery.py

- **Did:** 7 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
python3 tools/make_panels.py --help
python3 tools/make_panels.py M460A --list                  # the candidate drawings of a module, best first; nothing written
python3 tools/make_panels.py M460A --dry-run               # build its panel and say what it came from; nothing written
python3 -I tools/make_panels.py                            # every module
python3 -I tools/make_panels.py M460A M462 --sheet /tmp/panels.png --report /tmp/panels.tsv
python3 -I tools/make_panels.py M460A --propose /tmp/m460a # numbered boxes to choose from, for tools/panels.json
```

Tutorial:

1. Run --list for a module to see which drawings it would try; then --dry-run to see the kind and source chosen.
2. If the choice is wrong, use --propose OUT, look at OUT_00.png, and copy the right box from OUT.json into
   tools/panels.json under the module's code ("src" + "box", or "quad" for a photo, or "none" with the reason).
3. Run it for the modules you changed with --sheet to look at the result; then run tools/module_extras.py to link
   the panels into the module repos, and tools/module_models.py / tools/symbol_synth.py, which use them.
4. A missing source in panels.json (moved by a recategorization) shows as an error line and a blank outline:
   point the entry at the file's new '<repo>/<path in the repo>' (ref() in this file prints that form).

Source: [make_panels.py](make_panels.py)

</details>

<details id="t-tools-make-project-repos-py"><summary><code>make_project_repos.py</code> — Every console and intercom project in 2026/Consoles as its own repository, homed in its family's index repo.</summary>

The projects come from tools/make_job_repos.py (job numbers YY####, merged): CONSOLE.<job>-<client> for a console job, INTERCOM.<job>-<client> for an intercom job (MicroCOM, MiniCOM, matrices, IFB), CONSOLE.MODEL.<model> for a console model, CONSOLE.<name> for a project with no job number, and one per project folder of the photo piles. What may be public is decided by the site's own gate, tools/pipeline/make_site.py: a file on its ban list (private originals, e-mail, "DO NOT UPLOAD" ...) stays out, and every note (.md) goes in scrubbed of logins and e-mail addresses. Files are staged as hard links (STAGE_DIR, default /tmp/project-stage), the repo is created on GitHub (backing off under GitHub's creation limit) and cloned INSIDE its index repo (CONSOLE/Console/<project folder>, INTERCOM/Intercom/...: the index is the one home of its projects, user 2026-12-06), and tools/distribute_to_repo.py commits and pushes. --index then registers every project in WardBeckSystems/Console and WardBeckSystems/Intercom (.gitmodules + gitlink = the clone's pushed HEAD), rewrites their README and jobs.csv, and commits and pushes. It only adds and updates: it never removes a project or a checkout. WBSps.ca registers only the two index repos.

- **Reads:** 2026/Consoles (make_job_repos.SRC); the ban list and scrubber of tools/pipeline/make_site.py; tools/project_repos.json and project_repos_extra.json; the index repos' .gitmodules; GitHub (gh)
- **Writes:** GitHub repos CONSOLE.* / INTERCOM.* / CONSOLE.MODEL.* (created, committed, pushed) and their clones inside CONSOLE/Console or INTERCOM/Intercom; tools/project_repos.json; with --index the Console and Intercom repos (README.md, jobs.csv, .gitmodules, gitlinks: committed and pushed) and _catalog/index_homes.js (for 404.html)
- **Status:** active (337 project repos made 2026-11-27; homed in the index repos 2026-12-06)
- **Rerun:** projects already in project_repos.json are skipped; --index is idempotent (a project whose clone has unpushed commits is left at its old gitlink and reported); --dry-run stages and counts only, and with --index shows what would change (no commit, no push)
- **Needs:** gh (logged in as WardBeckSystems), git, tools/distribute_to_repo.py; network
- **Related:** tools/make_job_repos.py, tools/distribute_to_repo.py, tools/wbs_home.py, tools/one_copy.py, tools/project_repos.json

- **Did:** 7 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/make_project_repos.py --help
python3 tools/make_project_repos.py --dry-run                 # files each project would get; stages in STAGE_DIR, then removes
python3 tools/make_project_repos.py --only CONSOLE.940238-X   # make one project's repo (inside its index)
python3 tools/make_project_repos.py --index --dry-run         # what the index repos would gain or update
python3 tools/make_project_repos.py --index                   # register + refresh the indexes (commit + push)
```

Tutorial:

1. A new project started as a repo (not from 2026/Consoles): clone it inside CONSOLE/Console (or
   INTERCOM/Intercom) under its project folder name, add it to tools/project_repos_extra.json with its kind,
   title, job, year, folders, files and sha, then run --index.
2. Before --index, check `gh auth status` is WardBeckSystems (RULEBOOK 6.5): it commits and pushes the indexes.
3. After --index, record the index repos' new gitlinks in WBSps.ca (git commit -- <index path>) and push.
4. Check with `python3 tools/one_copy.py`: every project checked out once, inside its index.

Source: [make_project_repos.py](make_project_repos.py)

</details>

<details id="t-tools-make-subassemblies-py"><summary><code>make_subassemblies.py</code> — Sub-assemblies: every SA14-nnn board assembly its own repo, SUBASSEMBLY.SA14-nnn-<Title>, with a README.</summary>

gather() puts together everything known of each SA14-nnn (issues A, B ... are the same board and go in one repo): PAGES/Register-Circuit-boards-SA14-nnn.md the drawings' title blocks: title, year, drawings, "Used in" modules Engineering/PCB/14-nnn*/board.json the Tango / Eagle boards converted to KiCad; the folder the original file was found in names the module or product it was made for Engineering/ORCAD/*SA14-nnn* OrCAD schematics, netlists and BOMs (orcad.json title) (Engineering/ is the Engineering repo's clone.) scan_variants() walks every repo clone for drawings numbered 14-nnn-tt-sss (in the name, or read off the drawing: tools/dwg_number_audit.tsv) or named SA14-nnnX: sss is the variant (001 = SA14-nnn, 002 = A, 003 = B ...). Each repo gets a README: title, years, Used in, the kind folders that hold something, Boards (each linked to its page on the site, tools/engineering/link_subassemblies.py), OrCAD sets, and the Variants table with every drawing linked on GitHub (RECOVERY.* named, not linked). A repo whose title got better since the last run is renamed (its clone folder moved). --copy-drawings also duplicates each sub-assembly's drawings (with their traced/EXTRACTED/OCR/KiCad companions), OrCAD sets and AutoCAD drawings into its repo from the repos they come from: one copy of each file per repo; the originals stay (the user asked for copies in two places).

- **Reads:** PAGES/Register-Circuit-boards-SA14-nnn.md; the Engineering clone (PCB/, ORCAD/); every repo clone (tools/wbs_home.py); tools/dwg_number_audit.tsv; tools/module.gitignore
- **Writes:** each SUBASSEMBLY.SA14-nnn-<Title> clone: README.md, .gitignore (when missing), the clone folder renamed when the title changed; tools/subassemblies.json (repo -> sa, title, used, boards, orcad: read by tools/engineering/link_subassemblies.py); with --copy-drawings the copied files and tools/subassembly_copies.tsv
- **Status:** active (built 2026-11-27; boards linked to their pages 2026-12-06)
- **Rerun:** rewrites every SA README whole, renames clone folders, rewrites tools/subassemblies.json. Do not run it unasked: on 2026-12-06 a full rerun would have cut the "Used in" lists from 126 entries to 41 (45 repos shorter), because the register's Used in links now point at the module clones instead of <M>.md pages and gather() only took .md links. That parsing is fixed (every link on the line counts: a read-only gather() now rebuilds tools/subassemblies.json exactly), but the READMEs' variant scan has not been rerun since: run --dry-run and compare with tools/subassemblies.json first. The README footer it writes links WBSps.Kuzub.com.
- **Needs:** standard library
- **Related:** tools/engineering/link_subassemblies.py, tools/audit_dwg_numbers.py, tools/apply_dwg_names.py, tools/wbs_home.py, tools/make_transformers.py

- **Did:** 8 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: PCB boards ↔ sub-assembly repos: each board's page, README and card link its SUBASSEMBLY.SA14-nnn repo; each repo's boards link their pages

Usage:

```sh
python3 tools/make_subassemblies.py --help
python3 tools/make_subassemblies.py --dry-run                   # one line per SA (used, boards, orcad, drawings); nothing written
python3 tools/make_subassemblies.py                             # every SA repo's README, tools/subassemblies.json
python3 tools/make_subassemblies.py --copy-drawings --dry-run   # also list the drawings it would copy in
python3 tools/make_subassemblies.py --copy-drawings             # also copy the drawings into each SA repo
```

Tutorial:

1. Run --dry-run and compare its "used" column with tools/subassemblies.json: a list that got shorter means a
   source lost a link (the register, a board.json "source"); fix the source, not the README.
2. Run it, then tools/engineering/link_subassemblies.py (it reads subassemblies.json to link boards and repos).
3. Look at two or three SA READMEs (git -C <clone> diff), then commit inside each changed clone.
4. --copy-drawings walks every clone and hashes files: slow. Read the dry-run list before copying; RULEBOOK 1.7
   allows these copies (sub-assembly drawings in two places), so never dedupe them afterwards.

Source: [make_subassemblies.py](make_subassemblies.py)

</details>

<details id="t-tools-make-symbol-showcase-py"><summary><code>make_symbol_showcase.py</code> — PAGES/Symbols.html: the showcase of every module's synthesized drawings (tools/symbol_synth.py).</summary>

It lists every module repo whose KICAD/ folder holds the synthesized <M>.pptx, with its title, category and contact count (RTO.json), and writes one page: a player that steps through the modules (symbol, front panel, back panel side by side, every 4.5 s, arrow keys and space), then every module as a card in its category's colour with links to its files (the KiCad symbol, the PowerPoint deck, the Visio document, the DXF and the SVG). The page's head and style are taken from PAGES/Test-Procedures.html so it wears the site's paper skin; the drawings are linked from the clones.

- **Reads:** the module clones (tools/symbol_synth.py modules(): KICAD/<M>.pptx, <M>-front-panel.svg, RTO.json); PAGES/Test-Procedures.html (the page shell); symbol_synth.CATEGORY_COLOURS
- **Writes:** PAGES/Symbols.html
- **Status:** active (first built 2026-11-28; linked from the home page)
- **Rerun:** safe: the page is rewritten whole each time (hand edits to it are lost)
- **Needs:** standard library (imports tools/symbol_synth.py)
- **Related:** tools/symbol_synth.py, tools/kicad_checks.py, tools/make_panels.py

- **Did:** 2 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Home page: Symbols, a showcase of every module's synthesized symbol with its front and back panels (PAGES/Symbols.html)

Usage:

```sh
python3 tools/make_symbol_showcase.py --help
python3 tools/make_symbol_showcase.py --dry-run          # how many modules the page would show; nothing written
python3 tools/make_symbol_showcase.py                    # write PAGES/Symbols.html
```

Tutorial:

1. Run after tools/symbol_synth.py has made or remade symbols (a module shows only once its .pptx exists).
2. Open PAGES/Symbols.html in a browser: the player should step through the modules; click a card to show it.
3. A missing front panel shows "No picture ... in the archive yet": that is tools/make_panels.py's to find.
4. Commit PAGES/Symbols.html with an explicit path.

Source: [make_symbol_showcase.py](make_symbol_showcase.py)

</details>

<details id="t-tools-make-tools-readme-py"><summary><code>make_tools_readme.py</code> — Write tools/README.md: the catalogue of every tool that builds the site, with a tutorial for each.</summary>

Each tool documents itself in one shape (a purpose line, a function paragraph, the labelled lines Reads / Writes / Status / Rerun / Needs / Related, then Usage and Tutorial blocks); this reads those docstrings (Python) or leading comment blocks (shell, JavaScript) and adds what git says each tool did, followed across the 2026-12-06 move from 2026/timelines/, the Engineering repo's _tools/ and siumulation-plugins/tools/. The README gets a table per folder (status, purpose, result, history) and a folding tutorial per tool.

- **Reads:** every .py .sh .js .cjs .mjs under tools/ (not node_modules, not the pipeline's state links); git log of this repo and the Engineering repo; tools/pipeline/logs and run_all.sh for pipeline scripts never committed
- **Writes:** tools/README.md (only that file)
- **Status:** active
- **Rerun:** safe: the README is written fresh each time from the tools themselves
- **Needs:** standard library only; git
- **Related:** tools/wbs_home.py, RULEBOOK.md

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/make_tools_readme.py --help
python3 tools/make_tools_readme.py --dry-run     # the counts by status, nothing written
python3 tools/make_tools_readme.py               # rewrite tools/README.md
```

Tutorial:

1. Add or change a tool; give it the tutorial docstring (copy the shape from any tool here, e.g. wbs_home.py).
2. Run this with --dry-run: a tool counted under "—" has no Status line yet.
3. Run it for real, look at the tool's row and its tutorial in tools/README.md, commit both with explicit paths.

Source: [make_tools_readme.py](make_tools_readme.py)

</details>

<details id="t-tools-make-transformers-py"><summary><code>make_transformers.py</code> — The Transformers repo (WardBeckSystems/Transformers): every Ward-Beck transformer type, a folder each.</summary>

It reads the three transformer registers (PAGES/Register-*-transformers-*.md): for each type its title, year, who drew it, the modules it is used in and its drawings. Each type gets a folder with its drawings copied in (the picture and its .md note beside it) and a README; the repo README gets a table of every type, and FOOTPRINTS/ the PCB pad footprints. Pictures are found in the repo clones first (tools/wbs_home.py), then the site, then 2026/. Copied, not moved: the originals stay. No empty folders. Transformers/60-n Input/60-14/ Transformers/70-n Output/70-8/ Transformers/80-n Power/80-10/ Transformers/FOOTPRINTS/

- **Reads:** PAGES/Register-Input-transformers-60-n.md, -Output-transformers-70-n.md, -Power-transformers-80-n.md; the pictures they link (repo clones, the site, 2026/) and their .md notes; 2026/PARTS/Footprints/Transformer #footprint/; tools/module.gitignore
- **Writes:** in the Transformers clone: <group>/<type>/README.md and the drawings (+ .md notes), FOOTPRINTS/, README.md, .gitignore (only when missing)
- **Status:** active (built 2026-11-27; rerun when a register gains a type or a drawing)
- **Rerun:** safe: READMEs rewritten; a drawing or note already there is not copied again; footprints are copied over
- **Needs:** standard library
- **Related:** tools/wbs_home.py, PAGES/Transformers.html, tools/make_subassemblies.py

- **Did:** 4 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/make_transformers.py --help
python3 tools/make_transformers.py --dry-run          # every type, its drawings found and where used; nothing written
python3 tools/make_transformers.py                    # build the Transformers clone's folders and READMEs
```

Tutorial:

1. Run --dry-run: each line is a type with the number of drawings found; a type with 0 drawings has links in
   the register that no longer resolve (fix the register's links, e.g. with tools/relink_media.py).
2. Run it, then look at the clone's README.md and one type's folder.
3. Commit and push inside the Transformers clone (tools/wbs_home.py repo_dir('Transformers')).

Source: [make_transformers.py](make_transformers.py)

</details>

<details id="t-tools-mech-parts-py"><summary><code>mech_parts.py</code> — Mechanical (Metal Shop) parts filed into each product's repo, and its parts table synthesized from them.</summary>

The data is <repo>/MECHANICAL/parts.json: one entry per WBS-CUSTOM / Metal Shop part the product uses (part number, name, catalogue name, RoHS, shop group, product). --import reads a Metal Shop catalogue list (path / part / catalogue name / description, columns 3+ spaces or a tab apart), finds the owning repo and product of each part from its part number (RULES, first match wins) and merges it into that repo's parts.json. Then, for every repo holding a parts.json, it writes MECHANICAL/README.md (the parts table, by product) and a <!-- mechanical --> block in the repo README pointing at it. Parts whose owner can't be told from the part number are reported, not filed.

- **Reads:** every clone under Github.WardBeckSystems (tools/wbs_home.py) and its MECHANICAL/parts.json; with --import, a Metal Shop catalogue list (text)
- **Writes:** <repo>/MECHANICAL/parts.json (--import only), <repo>/MECHANICAL/README.md, the <!-- mechanical --> block of <repo>/README.md (added before "Part of the Ward-Beck..." or the closing ---, else at the end)
- **Status:** active (first run 2026-12-05: the Metal Shop catalogue filed into the PRODUCTS.*, CONSOLE.MODEL.R2K and M7000 repos)
- **Rerun:** safe: the READMEs are rewritten from parts.json each time; --import merges by part number (a part already filed is replaced by the new line, nothing else is lost)
- **Needs:** standard library
- **Related:** tools/wbs_home.py, tools/make_subassemblies.py

- **Did:** 2 commits, 2026-12-05 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-05: tools/mech_parts.py: Metal Shop parts filed into each product's repo (MECHANICAL/parts.json → MECHANICAL/README.md)

Usage:

```sh
python3 tools/mech_parts.py --help
python3 tools/mech_parts.py --dry-run                     # repos it would rewrite; nothing written
python3 tools/mech_parts.py --import LIST --dry-run       # where each listed part would be filed; nothing written
python3 tools/mech_parts.py --import LIST                 # file the list into the repos' parts.json, then synthesize
python3 tools/mech_parts.py                               # synthesize every repo that has MECHANICAL/parts.json
```

Tutorial:

1. Export the Metal Shop catalogue list as text (one part a line, columns 3+ spaces or a tab apart).
2. Run --import LIST --dry-run and read the "NO OWNER" lines: add a rule to RULES (and product_of when the product
   comes from the number) for each family that should have a home.
3. Run --import LIST; then look at one repo's MECHANICAL/README.md and the "Mechanical parts" section of its README.
4. To correct a part, edit its repo's MECHANICAL/parts.json and run without --import: never edit the README.
5. Commit inside each changed repo (MECHANICAL/parts.json, MECHANICAL/README.md, README.md).

Source: [mech_parts.py](mech_parts.py)

</details>

<details id="t-tools-merge-folders-py"><summary><code>merge_folders.py</code> — Merge the split Google Drive download folders (WBSps.ca-20260906T145600Z-1-*) into one WBSps.ca folder.</summary>

Google Drive delivered the archive as 35 zip parts, each unpacked into its own WBSps.ca-20260906T145600Z-1-NNN folder. This walks each part (its inner WBSps.ca/ folder when it has one) and moves every file into the same relative path under WBSps.ca/. When the file is already there the bigger copy wins: a bigger incoming file replaces it, otherwise the incoming one is deleted. Each part folder is removed once merged.

- **Reads:** <repo root>/WBSps.ca-20260906T145600Z-1-*/ (the unpacked Drive parts; none are left now)
- **Writes:** <repo root>/WBSps.ca/ (the merged tree); deletes the merged part folders and the smaller duplicates
- **Status:** one-off (done 2026-11-18: the 35 parts of the 2026-09-06 Drive takeout merged into one archive folder; moved from the archive root to tools/ 2026-12-06)
- **Rerun:** harmless with no part folders present (it finds none and stops); with parts present it MOVES and DELETES files (smaller duplicates are unlinked, not sent to the Trash), so run --dry-run first
- **Needs:** standard library
- **Related:** tools/apply_audit.py, tools/audit_images.py

- **Did:** 3 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/merge_folders.py --help
python3 tools/merge_folders.py --dry-run          # parts found and what each file would do; nothing written
python3 tools/merge_folders.py                    # merge every part into WBSps.ca/ and remove the parts
```

Tutorial:

1. Only for a new Drive takeout that arrives split: unpack every zip part beside the repo root, keeping the
   WBSps.ca-<timestamp>-1-NNN folder names, and set --pattern if the timestamp differs.
2. Run --dry-run: "move" files are new, "replace" a smaller copy, "drop" an incoming copy that is not bigger.
3. Run it, then check the counts it prints. RULEBOOK 5.2 says duplicates go to the Trash: this script predates
   that rule and deletes them, so keep the zips until the merge is checked.

Source: [merge_folders.py](merge_folders.py)

</details>

<details id="t-tools-module-extras-py"><summary><code>module_extras.py</code> — What the pipeline knows about a module, filed into the module's own repo.</summary>

For each module (the 2026/Modules/<CAT>/<M> links to the clones, tools/modules_home.py) it hard-links in what other tools made, so one set of bytes serves both: <drawing> (EXTRACTED).svg beside every traced scan ("<pdf> p<N> (EXTRACTED).svg" beside a traced PDF): the tracer's vectors (2026/_traces/<sha16>.svg), found through wbs_timeline.db by the scan's sha256, so every filed copy of the same bytes gets it KICAD/<drawing>.kicad_sch a KiCad schematic of each extracted electrical drawing (-01- functional, -02- schematic, -09- wiring), made by tools/pipeline/trace_cad.cjs in one batch at the end KICAD/<M>.kicad_sym the module symbol (Engineering/RTO-144/<M>/ or Engineering/KICAD/) KICAD/PCB <board>/ the module's KiCad PCB projects (Engineering/PCB/<board> - <M>/) MECHANICAL/<M> - front panel.svg the front panel as vectors (2026/_catalog/panels, tools/make_panels.py) PINOUTS/ the RTO-144 connector and connections drawings (Engineering/RTO-144, Engineering/IO) RTO.json the RTO-144 edge connector pin by pin: signal, kind, pair and polarity, how sure, where read (Engineering/IO/<M>.pins.json merged with Engineering/RTO-144/<M>/<M>.rto144.json) A module whose pinout pictures have been read (<kind>/*.pinout.json) gets neither RTO.json nor the symbol from here: tools/pinout_build.py makes those. Engineering/ is the Engineering repo's clone (tools/wbs_home.py).

- **Reads:** 2026/timelines/wbs_timeline.db (files, traces, trace_pages; read only); 2026/_traces/*.svg; 2026/_catalog/panels/<M>.svg; the Engineering repo clone (IO/, RTO-144/, KICAD/, PCB/); the module clones
- **Writes:** in each module clone: the (EXTRACTED).svg links, KICAD/, PINOUTS/, MECHANICAL/<M> - front panel.svg, RTO.json; 2026/timelines/logs/kicad_pairs.json, then the KiCad schematics node trace_cad.cjs makes from it
- **Status:** active (run by tools/pipeline/run_all.sh after every rebuild)
- **Rerun:** safe and incremental: a link already pointing at the same file is left alone, RTO.json is written only when it changes; a file of the same name that differs is REPLACED by the link (hand edits there are lost)
- **Needs:** node (tools/pipeline/trace_cad.cjs, for the KiCad schematics); standard library otherwise
- **Related:** tools/modules_home.py, tools/module_layout.py, tools/make_panels.py, tools/pinout_build.py, tools/symbol_synth.py, tools/pipeline/trace_cad.cjs, tools/pipeline/run_all.sh

- **Did:** 7 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/module_extras.py --help
python3 tools/module_extras.py --dry-run                     # counts of what it would link and write; nothing written
python3 tools/module_extras.py                               # every module
python3 tools/module_extras.py 2026/Modules/AMPLIFIERS/M124  # one or more modules (their 2026/Modules link paths)
```

Tutorial:

1. Run after the pipeline has traced new drawings or after make_panels.py / the Engineering repo changed (the
   pipeline's run_all.sh does it for you).
2. Run --dry-run first: the counts per kind ({svg, kicad, pinouts, rto, panel}) say how much would change.
3. Pass module folders as their 2026/Modules/<CAT>/<M> link paths, not the clone paths: the database keys are
   2026-relative.
4. After a run, look at a module's PINOUTS/ and RTO.json, and open one new KICAD/*.kicad_sch in KiCad; then commit
   inside the module repos.

Source: [module_extras.py](module_extras.py)

</details>

<details id="t-tools-module-layout-py"><summary><code>module_layout.py</code> — Where a file goes inside a module folder: the one shared rule for every archive script.</summary>

A module repo (MODULES.<CAT>.<M>-<Function>) keeps its files in kind folders. kind_of() reads a file's name (drawing number first: the tt in nnn-tt-sss is the kind of drawing, 03/04 mechanical, 01/02/06/07/09 schematics, 08 manuals), its extension, the folder it came from and, for a picture, its colour, and answers the folder it belongs in. note_for() and note_target() map a file to its .md note (OCR/<name>.md) and back; module_files() lists a module's archive files in either layout (sorted into kind folders, or loose). The folders: README.md, index.html, RTO.json the module's front page and its RTO-144 pinout stay at the top SCHEMATICS/ schematics, component layouts, CAD, tracings, "<drawing> (EXTRACTED).svg" vectors MECHANICAL/ front panels, cover plates, metalwork, "<Mxxx> - front panel.svg" PINOUTS/ pinouts, connector layouts and rear views, RTO-144 connection sheets KICAD/ KiCad schematics, the module symbol and its family, PCB projects MANUALS/ manuals and manual pages, price lists, documents, ads PHOTOS/ photographs of the device SOFTWARE/ program listings, firmware, the plugin/ crate OCR/ the .md note (date, origin, OCR text) of every file above module_dir_of() and note_for() recognise a module folder by a ".../Modules/<CAT>/<M>/" path: the 2026/Modules link farm (tools/modules_home.py), as the pipeline uses it. A path inside a clone under Github.WardBeckSystems/MODULES/ is not seen as a module folder, so its note is put beside the file.

- **Reads:** tools/module_manuals.txt (pages found by their content to be manual pages); the picture itself (Pillow) when colourful() must tell a photo from a paper scan; a note's "Original file" line (origin_of)
- **Writes:** nothing (a library: it only answers where things go)
- **Status:** library (imported by tools/sort_module_folders.py, render_cad_pdfs.py, make_module_readmes.py, engineering/make_catalog.py, and pipeline/build.py, make_contents.py, make_packages.py, make_site.py, folder_index.py, make_training.py, refresh_notes.py, make_curve_notes.py, make_html.py, make_wiki.py)
- **Rerun:** nothing to rerun; importing it only reads tools/module_manuals.txt
- **Needs:** standard library; Pillow for colourful() (without it every picture counts as a scan)
- **Related:** tools/sort_module_folders.py, tools/modules_home.py, tools/wbs_home.py, tools/module_extras.py

- **Did:** 5 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Products/Modules: the 382 module repos moved from 2026/Modules into Products/Modules/<CATEGORY>/<Mxxx> (submodules); 147,661 links pointed there (tool…

Usage:

```sh
python3 tools/module_layout.py --help
python3 tools/module_layout.py FILE [FILE ...]      # print the kind folder each file name belongs in
import sys; sys.path.insert(0, 'tools'); from module_layout import KINDS, kind_of, note_for, module_files
```

Tutorial:

1. Before filing a new file into a module repo, ask: python3 tools/module_layout.py "1977 - 457-04-005 - FRONT
   PANEL.jpg" prints MECHANICAL. A wrong answer is fixed here (the word lists, BY_TYPE), never by hand-filing.
2. A manual page that its name does not give away goes in tools/module_manuals.txt (one file name a line).
3. After changing a rule, run tools/sort_module_folders.py --dry-run to see which files would move.
4. Keep every public name (KINDS, TOP, kind_of, note_for, note_target, module_files, module_dir_of, origin_of,
   is_note, traced_source, colourful, MANUAL_FILES ...): the pipeline imports them.

Source: [module_layout.py](module_layout.py)

</details>

<details id="t-tools-module-models-py"><summary><code>module_models.py</code> — A 3-D model (JSON, then STL) of every module whose front panel or mechanics are drawn in the archive.</summary>

A module is taken when its MECHANICAL folder holds a traced mechanical drawing ("(traced).json"), an AutoCAD file, or its front panel was drawn from one (make_panels.py kinds cad / traced / layout / drawing). The model (format "wbs-model/1", mm, x right / y up from the panel's lower-left corner, z out of the face): size w x h of the front panel, d behind it: the module's TECHNICAL DATA "Dimensions" (Specifications.json) when it prints them, else the drawing sheet's scale (a 1:1 drawing), else 41 mm wide (1.6", the common module) and the drawn panel's proportions; "size_from" says which panel t (3.2 mm, 1/8" aluminium) holes the closed shapes the front-panel drawing draws, found by rendering the panel SVG (<M> - front panel.svg) and taking the white regions enclosed by ink, and the solid ink dots: a circle up to 12.7 mm is a through hole (jack, lamp, switch, screw), a bigger one a control (a 9.5 mm bushing hole and a knob of the drawn size); a rectangle 3 mm or more a side is a cut-out (meter window, key, display) knobs the controls above, {x, y, r} body "card" (a PC card down the middle, the module's depth) or "chassis" (a panel wider than 100 mm) A module whose front panel is not drawn anywhere gets the panel blank. Nothing is drawn that the drawing does not draw. tools/stl/make_stl.mjs then makes <M>.stl from each model JSON.

- **Reads:** every MODULES.* clone (tools/wbs_home.py): MECHANICAL/<M> - front panel.svg, *(traced).json, *.dwg, Specifications.json, README.md
- **Writes:** <module>/MECHANICAL/<M>.model.json and the "## 3-D model" section of <module>/README.md in each clone; 2026/_catalog/models/<CAT>.<M>-<Function>.json and index.json (the STL viewer's data, 2026/stl.html)
- **Status:** active (first run 2026-11-27: 194 modules)
- **Rerun:** safe: every output is rewritten from the drawings; with module codes given, index.json is left as it was
- **Needs:** python packages cairosvg, opencv-python (cv2), numpy, Pillow; node for tools/stl/make_stl.mjs afterwards
- **Related:** tools/stl/make_stl.mjs, tools/make_panels.py, tools/module_specs.py, tools/regen_module_readmes.py, tools/pipeline/make_wiki.py (reads index.json)

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/module_models.py --help
python3 tools/module_models.py --dry-run                  # the size, holes and knobs found per module; nothing written
python3 tools/module_models.py                            # every module, then: node tools/stl/make_stl.mjs
python3 tools/module_models.py M124 M460A                 # only these modules (index.json kept)
python3 tools/module_models.py M124 --debug /tmp/models   # also a PNG per module of what was found
```

Tutorial:

1. Run after new front panels (tools/make_panels.py, then module_extras.py) or new Specifications.json.
2. Try one module with --debug DIR and look at the PNG: red circles are holes and knobs, green boxes cut-outs,
   the blue box the panel. Wrong finds are fixed in the drawing or the thresholds here, not in the JSON.
3. Run it for every module, then node tools/stl/make_stl.mjs for the STLs; open one STL in a viewer.
4. Commit inside the module repos (MECHANICAL/<M>.model.json, <M>.stl, README.md).

Source: [module_models.py](module_models.py)

</details>

<details id="t-tools-module-repo-names-py"><summary><code>module_repo_names.py</code> — Module repo names: WardBeckSystems/MODULES.<CAT>.<M>-<Function-Words>, from the module's function.</summary>

The function of each module lives in tools/module_names.tsv (module<TAB>function, from the manuals, title blocks, brochures and price lists). repo_name() turns it into the repo name (a module with no known function keeps the bare MODULES.<CAT>.<M>); title() gives "<M> <function>" for page titles. Run on its own it renames the repos on GitHub and sets their descriptions (gh api PATCH), or with --local points .gitmodules, the submodule config and each clone's origin at the new names.

- **Reads:** tools/module_names.tsv; .gitmodules (the module submodules); GitHub (gh repo list, for the remote rename)
- **Writes:** remote: each module repo's name and description on GitHub. --local: .gitmodules, the submodule.<path>.url git config of WBSps.ca, and the origin URL of each clone (renaming the clone folder is tools/wbs_home.py's and tools/nest_home.py's job, not this one's)
- **Status:** library (imported by tools/make_module_readmes.py for title()); its renames were done 2026-11-26/27, run again when tools/module_names.tsv gains or changes a function
- **Rerun:** idempotent: a repo already at its name is patched to the same name and description; --local skips submodules whose URL is already right (but rewrites .gitmodules every time, unchanged when nothing moved)
- **Needs:** gh, logged in as an account that may rename WardBeckSystems repos (the remote rename only); git
- **Related:** tools/make_module_readmes.py, tools/modules_home.py, tools/wbs_home.py, tools/module_names.tsv

- **Did:** 5 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/module_repo_names.py --help
python3 tools/module_repo_names.py --dry-run          # renames it would make on GitHub (reads gh repo list); nothing changed
python3 tools/module_repo_names.py --local --dry-run  # submodule URLs it would re-point; nothing changed
python3 tools/module_repo_names.py                    # rename on GitHub and set the descriptions
python3 tools/module_repo_names.py --local            # point .gitmodules and each clone's origin at the new names
```

Tutorial:

1. Add or correct the module's line in tools/module_names.tsv (module, a tab, its function in plain words).
2. Run --dry-run and read the "old -> new" lines: only the modules you changed should appear.
3. Run it (as WardBeckSystems: RULEBOOK 6.5), then --local, then move the clone folder to its new name
   (tools/wbs_home.py nest) and commit .gitmodules with an explicit path (git commit -- .gitmodules).
4. Rebuild the module READMEs (tools/make_module_readmes.py) so their titles follow.

Source: [module_repo_names.py](module_repo_names.py)

</details>

<details id="t-tools-module-specs-py"><summary><code>module_specs.py</code> — A module's TECHNICAL DATA and CIRCUIT DESCRIPTION, read from its own manuals, as data in its repo.</summary>

For each module it finds the module's documents in the archive's OCR database (those filed in the module's folder, then those whose code is the module), reads every page's text (the spell-checked text where there is one), and parses the TECHNICAL DATA sheet (label: value lines, sub-items, numbers with units) and the CIRCUIT DESCRIPTION section (paragraphs under their sub-headings, over up to six pages). The sheet that names the module with the most good lines wins; the other manuals that carry one are listed under "also_in". OCR slips that are always the same (t0 -> to, d8m -> dBm, mpedance -> impedance, letters spaced apart) are put right; the rest is kept as read, with the page to check it against. A circuit description is kept only when it is 40+ words and 60 % of them are dictionary words.

- **Reads:** 2026/timelines/wbs_timeline.db (files, documents, pages, pages_spell; read only); /usr/share/dict word lists; the module list (tools/modules_home.py)
- **Writes:** <module>/Specifications.json and <module>/CircuitDescription.json in each module clone (only where one is found)
- **Status:** active (first run 2026-11-26; tools/make_module_readmes.py shows both in the module README)
- **Rerun:** safe: both files are rewritten from the database each time (hand edits to them are lost: fix the OCR instead)
- **Needs:** standard library; /usr/share/dict/american-english or british-english (wamerican / wbritish) for the word checks
- **Related:** tools/make_module_readmes.py, tools/modules_home.py, tools/forum_quotes.py, tools/module_models.py

- **Did:** 4 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Products/Modules: the 382 module repos moved from 2026/Modules into Products/Modules/<CATEGORY>/<Mxxx> (submodules); 147,661 links pointed there (tool…

Usage:

```sh
python3 tools/module_specs.py --help
python3 tools/module_specs.py --dry-run                      # what it finds per module; nothing written
python3 tools/module_specs.py                                # every module (codes R?M<digit>...)
python3 tools/module_specs.py 2026/Modules/AMPLIFIERS/M124   # one or more modules (their 2026/Modules link paths)
```

Tutorial:

1. Run after the pipeline has OCR'd new manual pages (or improved the spell-checked text).
2. Try one module with --dry-run and compare its "spec" line with the manual page it names.
3. Run it, then tools/make_module_readmes.py to show the data in the READMEs; commit inside the module repos.
4. A wrong value is fixed at its source (the OCR text, or FIXES / KNOWN here), never in the JSON.

Source: [module_specs.py](module_specs.py)

</details>

<details id="t-tools-modules-home-py"><summary><code>modules_home.py</code> — The list of module repos, and the 2026/Modules/<CAT>/<M> link farm that lets the pipeline find them.</summary>

Every module repo is a submodule cloned in WBSps.ca/Github.WardBeckSystems/MODULES/ (in its category's folder when ten or more share it: MODULES/<CAT>/MODULES.<CAT>.<M>[-Function]; tools/wbs_home.py). The pipeline thinks in <CAT>/<M> (the catalog db stores 2026-relative dests like Modules/AMPLIFIERS/M124/...), so 2026/Modules is a gitignored folder of links, 2026/Modules/<CAT>/<M> -> the clone. modules() reads the module submodules out of .gitmodules; ensure_farm() makes the missing links, re-points the wrong ones and removes the links of modules no longer registered. Tools list modules with module_dirs() (the link paths, so path[-2:] is (CAT, M)) and never glob Products/.

- **Reads:** .gitmodules (the module submodules and their clone paths)
- **Writes:** 2026/Modules/<CAT>/<M> symbolic links to the clones (and nothing else: a real folder there stops it)
- **Status:** library (imported by tools/sort_module_folders.py, make_panels.py, make_module_svg_gallery.py, module_extras.py, module_specs.py, make_module_readmes.py, regen_module_readmes.py, verify_repos.py, forum_quotes.py, build_plugins.py, export_cpp_modules.py, recategorize_modules.py, move_relink.py, fix_module_pages.py); also run on its own to rebuild the links
- **Rerun:** safe and idempotent: links already right are left alone; module_dirs() runs ensure_farm() every time
- **Needs:** standard library
- **Related:** tools/wbs_home.py, tools/module_layout.py, tools/module_repo_names.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/modules_home.py --help
python3 tools/modules_home.py --dry-run          # links it would make, re-point or remove; nothing written
python3 tools/modules_home.py                    # (re)build the 2026/Modules/<CAT>/<M> links
```

Tutorial:

1. Run it after a module repo is registered, renamed or moved to another category (.gitmodules changed).
2. Run --dry-run first: "make" lines are new modules, "remove" lines modules no longer in .gitmodules.
3. "is a real folder, not a link" means files were left in 2026/Modules/<CAT>/<M>: move them into the clone
   (tools/wbs_home.py repo_dir) first, then run again.
4. In code: modules_home.modules() -> [(cat, code, clone)], module_dirs() -> link paths, module_dir('M124').

Source: [modules_home.py](modules_home.py)

</details>

<details id="t-tools-move-relink-py"><summary><code>move_relink.py</code> — After a folder of the site moved, fix every link the move broke.</summary>

OLD NEW pairs (paths from the WBSps.ca root) are moves that happened: a page now under NEW was under OLD, and links to OLD/... now go to NEW/.... Every page (.html .md .js .json .css .svg) git knows (tracked or untracked, not ignored) is read; each relative link (href= / src= "...", markdown ](...), viewer.html?f=...) is resolved from where the page was before the move. If its target moved, or the page did, the link is written again relative to where the page is now. Absolute site URLs (wbsps.ca/..., wardbecksystems.github.io/WBSps.ca/...) are mapped too. A link into the old 2026/Modules/<CAT>/<CODE>/... tree is found in the module's clone (by name, following [DWG ...] renames from tools/dwg_renames.tsv). A link whose new target does not exist is left as it was. --map MAP.json {old: new} links only (nothing moved; e.g. a wiki page that now lives in its device's folder, or "2026": "" for the published copy at the root); a new ending in "/" links the folder. --skip DIR leave the pages under DIR as they are. --in DIR also read the pages inside the submodules under DIR; their changes are left for each repo to commit.

- **Reads:** every page of WBSps.ca (git ls-files), MAP.json, tools/dwg_renames.tsv, the module clones (tools/modules_home.py)
- **Writes:** the changed pages, in place (WBSps.ca's own, and with --in the pages inside submodules)
- **Status:** active (used for every site move: 2026/ -> root, Products/Modules, Products/Consoles, 2026-11-27)
- **Rerun:** yes; a link that already points at its file is left alone, so a second run changes nothing
- **Needs:** git; standard library only
- **Related:** tools/relink_media.py, tools/audit_site.py, tools/fix_link_parens.py, tools/move_submodules_home.py

- **Did:** 6 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Viewer links through 2026/viewer.html: f= paths are from the viewer's folder (47,730 module links ../Products/Modules/…, 344 console links back to Con…

Usage:

```sh
python3 tools/move_relink.py --help
python3 tools/move_relink.py OLD NEW [OLD NEW ...] --dry-run   # count the pages and links it would change
python3 tools/move_relink.py OLD NEW [OLD NEW ...] [--map MAP.json] [--skip DIR] [--in DIR]
```

Tutorial:

1. Move the folder first (git mv, or the tool that moves it); this only rewrites links.
2. Run with --dry-run and read the counts: "N pages read, M changed, L links rewritten".
3. Run without --dry-run, then look at a few changed pages in git diff and open one in a browser.
4. If it says submodules have changed pages, commit those in each repository (cd into the clone).
5. Check what is still broken with tools/audit_site.py; fix the rest with tools/relink_media.py.

Source: [move_relink.py](move_relink.py)

</details>

<details id="t-tools-move-submodules-home-py"><summary><code>move_submodules_home.py</code> — Register submodules at their clone in WBSps.ca/Github.WardBeckSystems/ (the one local copy, tools/wbs_home.py).</summary>

For every submodule whose path is under a PREFIX: find its clone (the repo name, or the repo name plus its -Function suffix after a GitHub rename), check the clone holds the submodule's recorded commit and has no uncommitted changes, then move the gitlink in the index to the clone's path at the clone's HEAD and give .gitmodules the new path and the clone's own origin URL. The old checkout is left on disk (trash it after checking: tools/trash_log.csv).

- **Reads:** .gitmodules, WBSps.ca's index (gitlinks), every clone under WBSps.ca/Github.WardBeckSystems (wbs_home.repos)
- **Writes:** .gitmodules (staged), the index (gitlinks moved), tools/submodule_moves.json {old path: new path}
- **Status:** one-off (done 2026-11-27: the 382 module submodules registered at their clones; Products/Modules emptied)
- **Rerun:** yes; a submodule already at its clone is not under the old PREFIX, so nothing happens to it
- **Needs:** git; standard library only
- **Related:** tools/wbs_home.py, tools/nest_home.py, tools/move_relink.py, tools/public_links.py

- **Did:** 4 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/move_submodules_home.py --help
python3 tools/move_submodules_home.py PREFIX [PREFIX ...] --dry-run   # what would move, nothing written
python3 tools/move_submodules_home.py Products/Modules Products/Console  # move them (stages the change)
```

Tutorial:

1. Clone every repo first into its place (tools/wbs_home.py nest()) and push each clone, so it holds the commit.
2. Run with --dry-run; every SKIP line says why (no clone, clone behind the recorded commit, uncommitted work).
3. Run it, then `git diff --cached --stat`; commit only .gitmodules and the moved gitlinks (git commit -- <paths>:
   other sessions share the index).
4. Fix the links: tools/move_relink.py --map tools/submodule_moves.json. Then trash the old checkouts and log them.

Source: [move_submodules_home.py](move_submodules_home.py)

</details>

<details id="t-tools-nest-home-py"><summary><code>nest_home.py</code> — Re-file the clones in WBSps.ca/Github.WardBeckSystems where tools/wbs_home.py says they belong.</summary>

Names repeated ten or more times are kept in a folder (MODULES/<CAT>/, CONSOLE/, CONSOLE/MODEL/, INTERCOM/, SUBASSEMBLY/, PRODUCTS/). For each clone not where wbs_home.nest() puts it: the folder is moved; a registered submodule's gitlink is moved in the index (update-index, so it is the same commit) and its .gitmodules section renamed. .gitignore's block for the clones is written again: one `!` line per family folder and per registered top-level repo, and the unregistered (private) clones inside family folders named so they stay ignored. Links in WBSps.ca's own tracked text files that name a moved repo's old folder (Github.WardBeckSystems/<repo>/... and its %2F-encoded form) are pointed at the new one.

- **Reads:** every clone under WBSps.ca/Github.WardBeckSystems, WBSps.ca's index, .gitmodules, .gitignore, tracked text files
- **Writes:** moves clone folders; the index (gitlinks), .gitmodules, .gitignore, the relinked text files, tools/nest_moves.json
- **Status:** active (first run 2026-11-28; run again when a new family reaches ten repos)
- **Rerun:** yes; with every clone in place it moves nothing (it still rewrites .gitignore's clone block, same content)
- **Needs:** git; standard library only
- **Related:** tools/wbs_home.py, tools/move_submodules_home.py, tools/public_links.py, tools/sim_home.py

- **Did:** 2 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/nest_home.py --help
python3 tools/nest_home.py --dry-run      # how many clones would move, and the first twelve
python3 tools/nest_home.py                # move them, fix .gitmodules / .gitignore / links
```

Tutorial:

1. Run --dry-run after cloning new repos. "0 clones to move" means nothing to do.
2. Make sure no other session is working inside a clone that will move, then run it.
3. Commit only what it lists: .gitmodules, .gitignore, the moved gitlinks and the relinked files
   (git commit -- <paths>; tools/nest_moves.json has the list). The submodules themselves do not change.
4. Pages inside the submodules still name old places: run tools/public_links.py for those.

Source: [nest_home.py](nest_home.py)

</details>

<details id="t-tools-one-copy-py"><summary><code>one_copy.py</code> — Audit the disk against git: every repository checked out exactly once, where its index says it lives.</summary>

The user's rule (2026-12-06): "the physical disk represents the git — folders are git repos, no duplicates, reference one another", and "the index repositories are the home for the submodules". This walks the workspace for every git checkout (a `.git` folder or file), groups them by GitHub URL and reports: DUPLICATE the same repository checked out in more than one folder (with each copy's state: commit, ahead / behind, uncommitted files), so the stale copies can be retired; NOT HOME a repository an index repo lists as its submodule (Console, Intercom, ...) checked out somewhere other than inside that index at the path the index gives; EMPTY a submodule folder of an index that holds no checkout (only the gitlink); DOUBLE REF a repository registered both by WBSps.ca and by an index repo (the index should be the only one).

- **Reads:** every .git under the WBSps.ca root (node_modules, site/ and symlinks skipped); each .gitmodules
- **Writes:** nothing (a report on stdout; --json for machines)
- **Status:** active
- **Rerun:** safe, read-only; about 2 s (no network unless --fetch)
- **Needs:** git; standard library only
- **Related:** tools/wbs_home.py (repo_dir finds clones, index homes first), tools/verify_repos.py, tools/pages_build.py

- **Did:** 1 commit, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Index repos are the home of their projects: Console and Intercom hold every CONSOLE.* / INTERCOM.* clone

Usage:

```sh
python3 tools/one_copy.py --help
python3 tools/one_copy.py                 # the report; exit 1 when anything is out of place
python3 tools/one_copy.py --fetch         # fetch each duplicate first so ahead / behind is current
python3 tools/one_copy.py --json > x.json
```

Tutorial:

1. Run it after moving or cloning repos. A clean run prints "one copy of everything" and exits 0.
2. DUPLICATE: keep the registered copy (or the index's); before retiring another copy, its line must say
   "clean, nothing unpushed" (commit or push anything else first). Retire with `gio trash`, never rm.
3. NOT HOME / EMPTY: move the checkout into the index folder at the path shown (`mv`; every clone has its own
   .git folder, so a rename is enough), then commit the index's gitlink and push it.
4. DOUBLE REF: drop the registration from WBSps.ca (`git rm --cached` + its .gitmodules entry); the index repo
   is the one home, WBSps.ca references the index.

Source: [one_copy.py](one_copy.py)

</details>

<details id="t-tools-pages-build-py"><summary><code>pages_build.py</code> — Build the published site: WBSps.ca and every public submodule at its recorded commit, small files only.</summary>

GitHub Pages cannot take the whole archive (the module repos alone are 36 GB; a Pages site is ~1-10 GB). So the site holds the pages and every file up to --max-bytes (pages, notes, SVG, traced JSON, KiCad, small pictures). A larger file stays in its repository, and 404.html sends a link to it on to the file on GitHub. No submodule is checked out: each is fetched at its gitlink's commit with --filter=blob:limit (big blobs never download), and its small blobs are written straight from git (cat-file --batch). A local clone that already holds the commit is read instead (no network). The projects of an index repo (Console, Intercom) are read through it; other nested submodules, symlinks and LFS pointers are skipped, and so are DXF drawings and Rust build output (OFF_SITE). Repos registered only for their device simulations publish SIMULATION/ alone (SITE_PART). The site's own code (html, js, css) is never capped.

- **Reads:** WBSps.ca HEAD (git ls-tree), .gitmodules, each submodule at its gitlink (local clone or GitHub fetch)
- **Writes:** OUT/ (the site tree, plus OUT/.nojekyll); prints the file count and size of the build
- **Status:** active (runs in CI: .github/workflows/pages.yml, `_site --max-bytes 1000000 --jobs 16`)
- **Rerun:** yes; writes over files in OUT, never deletes from it (start from an empty OUT for a clean build)
- **Needs:** git; network for submodules with no local clone
- **Related:** tools/public_links.py (imports SITE_PART), tools/audit_site.py, 404.html, .github/workflows/pages.yml

- **Did:** 7 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Index repos are the home of their projects: Console and Intercom hold every CONSOLE.* / INTERCOM.* clone

Usage:

```sh
python3 tools/pages_build.py --help
python3 tools/pages_build.py OUT --dry-run              # count WBSps.ca's own files and list the submodules
python3 tools/pages_build.py OUT [--max-bytes 2000000] [--jobs 8] [--only SUBMODULE-PATH ...]
```

Tutorial:

1. Commit first: the build reads HEAD and the recorded gitlinks, not the working tree.
2. To test one repo, build into a scratch folder (`--only WBSps.ca/Github.WardBeckSystems/Engineering`) with the
   CI's --max-bytes 1000000, and open the files it wrote.
3. Read the last line: the site's size must stay under the 10 GB Pages limit (a 10.70 GB site was refused).
4. Every "LEFT OUT" line is a submodule that could not be read (private, gone, commit not pushed): fix it, or
   its pages are missing from the site.
5. CI runs it on every push to main; the Actions log shows the same lines.

Source: [pages_build.py](pages_build.py)

</details>

<details id="t-tools-pinout-build-py"><summary><code>pinout_build.py</code> — Build each module's RTO.json (its pinout) and KiCad symbol from the readings of its pinout pictures.</summary>

Every pinout picture has a reading beside it, `<picture>.pinout.json` (format: tools/pinout_schema.md). For each module this merges: (1) the readings of its own pictures (PINOUTS/, then the other kind folders), (2) the readings of other modules' pictures whose title names it (`applies_to`: a variant), and (3) the RTO-144 sheet (Engineering repo, RTO-144/<code>/<code>.rto144.json) as a check only. The result is `RTO.json`: every contact (connector, pin, signal, kind, port, polarity, which pictures read it, whether the sheet agrees), the ports, the inserts as send / return pairs, the straps and every disagreement. The README's "RTO-144 pinout" section is rewritten, and the symbol family is synthesized from RTO.json by tools/symbol_synth.py (inputs left, outputs right, inserts as send / return blocks, power on top, grounds at the bottom). A full run (no CODE given) also writes the decision tree page: how a picture becomes RTO.json, the rules, and everything to check.

- **Reads:** <module clone>/{PINOUTS,MANUALS,SCHEMATICS,MECHANICAL,PHOTOS}/*.pinout.json, the Engineering repo's RTO-144/
- **Writes:** per module: RTO.json, README.md (pinout section), KICAD/ (via symbol_synth); full run: Engineering/PINOUTS.md and Engineering/PINOUTS.html at the site root
- **Status:** active (rerun after reading new pinout pictures)
- **Rerun:** yes; overwrites RTO.json, the README section, the symbol family and the PINOUTS pages
- **Needs:** python packages that tools/symbol_synth.py needs for its outputs (python-pptx, ezdxf ...); KiCad to check symbols
- **Related:** tools/symbol_synth.py, tools/pinout_schema.md, tools/make_module_readmes.py, tools/kicad_checks.py, tools/wbs_home.py

- **Did:** 8 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Links: every link on the site delivers something

Usage:

```sh
python3 tools/pinout_build.py --help
python3 tools/pinout_build.py --dry-run          # (= --check) read and merge, print each module, write nothing
python3 tools/pinout_build.py M462 M466          # rebuild these modules only (no PINOUTS pages)
python3 tools/pinout_build.py                    # every module with readings, and the PINOUTS pages
```

Tutorial:

1. Read a new pinout picture into <picture>.pinout.json beside it (schema "wbs-pinout/1", tools/pinout_schema.md).
2. Run `--check M462` and read its line: pins, ports, inserts, conflicts, and whether the RTO-144 sheet agrees.
3. Run `M462` to write it, then look at RTO.json's to_check list and open the symbol (KICAD/M462.kicad_sym, the SVG).
4. Check the symbols with tools/kicad_checks.py, then commit inside the module's repo.
5. Now and then run with no codes to refresh Engineering/PINOUTS.html (the list of everything to check).

Source: [pinout_build.py](pinout_build.py)

</details>

<details id="t-tools-place-wp-manuals-py"><summary><code>place_wp_manuals.py</code> — Render the H drive's Word Perfect manuals to PDF and file each with the sub-assemblies and modules it belongs to.</summary>

Every .WP file in the ENGINEERING.RD-H-Drive repo's "Word Perfect Manuals" folder is listed in a fixed table here (year from the text's own date, code, title, and the repos it belongs to). LibreOffice renders them all to PDF in one headless run; then each PDF and a copy of the original (.wp) go into the MANUALS/ folder of every repo named (SUBASSEMBLY.SA14-nnn, MODULES..., PRODUCTS...), or into a product folder of the DOCUMENTS repo, as "YEAR - CODE - TITLE.pdf / .wp". The originals stay in the H drive copy. A .WP file not in the table stops the run.

- **Reads:** <ENGINEERING.RD-H-Drive>/Word Perfect Manuals/*.WP; the clones (tools/wbs_home.py)
- **Writes:** <repo>/MANUALS/YEAR - CODE - TITLE.{pdf,wp} in each repo named; tools/wp_manuals_placed.txt (every file written)
- **Status:** one-off (done 2026-11-27: the 30 H drive Word Perfect manuals placed with their sub-assemblies and modules)
- **Rerun:** yes; renders again and overwrites the same files (the repos then show no change unless LibreOffice differs)
- **Needs:** LibreOffice (soffice) on PATH
- **Related:** tools/wbs_home.py, tools/module_layout.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/place_wp_manuals.py --help
python3 tools/place_wp_manuals.py --dry-run     # where each manual would go, nothing rendered or copied
python3 tools/place_wp_manuals.py               # render with LibreOffice and copy into the repos
```

Tutorial:

1. A new .WP file in the H drive folder: add a row to the table in placements() (year, code, title, repos).
2. Run --dry-run and check every target folder.
3. Run it; open a few PDFs to see LibreOffice read the Word Perfect text, then commit and push each repo touched
   (tools/wp_manuals_placed.txt lists them).

Source: [place_wp_manuals.py](place_wp_manuals.py)

</details>

<details id="t-tools-psd-sweep-sh"><summary><code>psd_sweep.sh</code> — Turn the PSDs a repo already holds into JPEGs, then commit and push that repo.</summary>

For each CLONE given: if it holds any .psd, tools/psd_to_jpg.py --git converts every one (flattened, at most 4000 px and 1 MB) and stages the change; a .gitattributes line that sent *.psd to Git LFS is dropped; everything but PSDs is staged, committed ("PSDs are JPEGs now") and pushed to origin. A clone with no PSD is skipped; a failed conversion is reported and that clone left uncommitted.

- **Reads:** each CLONE's *.psd files
- **Writes:** X.jpg beside each X.psd (the PSD deleted), notes renamed .psd.md -> .jpg.md; a commit pushed in each CLONE
- **Status:** one-off (done 2026-11-26: every console PSD a JPEG); still works for a repo that gets new PSDs
- **Rerun:** yes; a clone with no PSD left is skipped
- **Needs:** ImageMagick (convert, identify), git with push rights to the repos
- **Related:** tools/psd_to_jpg.py, tools/distribute_to_repo.py, tools/shrink_jpegs.py

- **Did:** 2 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-26: PSDs are dead: every console PSD is a JPEG of its flattened image (notes renamed .psd.md -> .jpg.md); tools/psd_to_jpg.py, psd_sweep.sh; distribute_to…

Usage:

```sh
tools/psd_sweep.sh --help
tools/psd_sweep.sh --dry-run CLONE...     # list the PSDs that would be converted; nothing written or pushed
tools/psd_sweep.sh CLONE...               # convert, commit and push each clone
```

Tutorial:

1. Give clone folders (paths from WBSps.ca, e.g. WBSps.ca/Github.WardBeckSystems/CONSOLE/CONSOLE.730050).
2. Run --dry-run first; make sure no other session has uncommitted work in those clones (it stages with add -A).
3. Run it; each "swept" line is the pushed commit, each "FAIL" a clone to look at by hand.
4. Open a few JPEGs to check the flattened image looks like the PSD did.

Source: [psd_sweep.sh](psd_sweep.sh)

</details>

<details id="t-tools-psd-to-jpg-py"><summary><code>psd_to_jpg.py</code> — Turn every Photoshop .psd into a .jpg of its flattened image, so the archive holds no PSDs.</summary>

Each X.psd under the PATHs becomes X.jpg (X (from psd).jpg when an X.jpg is already there): flattened, at most 4000 px on the long side and about 1 MB, metadata stripped. The JPEG is checked (it opens and has the PSD's shape) before the PSD is deleted. Its note X.psd.md is renamed X.jpg.md (git mv when git tracks it) and its text points at the JPEG; --notes-root also renames the note's copy in another tree with the same layout. --git stages the change in the file's repo (git rm --cached the PSD, git add the JPEG); the caller commits.

- **Reads:** every *.psd under each PATH (and its .psd.md note)
- **Writes:** X.jpg beside each X.psd; deletes X.psd; renames X.psd.md -> X.jpg.md; with --git, stages in the file's repo
- **Status:** active (called by tools/distribute_to_repo.py before moving PSDs, and by tools/psd_sweep.sh)
- **Rerun:** yes; a PATH with no PSD left does nothing (exit 1 when any conversion failed)
- **Needs:** ImageMagick (convert, identify); git for --git
- **Related:** tools/psd_sweep.sh, tools/distribute_to_repo.py, tools/shrink_jpegs.py

- **Did:** 3 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Big files to 1 MB (user): tools/shrink_jpegs.py, psd_to_jpg.py makes JPEGs at most 4000 px and 1 MB; hard drive recovery done and trashed (logged)

Usage:

```sh
python3 tools/psd_to_jpg.py --help
python3 tools/psd_to_jpg.py PATH... --dry-run     # list the PSDs and their sizes, nothing written
python3 tools/psd_to_jpg.py PATH... [--git] [--notes-root DIR]...
```

Tutorial:

1. Run --dry-run on the folder or clone to see how many PSDs there are and how big.
2. Run it (with --git inside a repo). Large PSDs take a while; ImageMagick's limits are raised for them.
3. Read the last line: "converted N, failed M". A failed PSD is left as it was; open it by hand.
4. Look at a few JPEGs against the PSD's layers before committing: a flatten can hide a layer that was off.

Source: [psd_to_jpg.py](psd_to_jpg.py)

</details>

<details id="t-tools-public-links-py"><summary><code>public_links.py</code> — Point every link on the repos' own pages at the public site, at each file's place now.</summary>

The pages inside WBSps.ca's public submodules (module, console, product repos: their index.html, OCR/index.html ...) were written with relative links (../../../viewer.html?f=..., ../../../PAGES/...). The repos then moved (into MODULES/<CAT>/, CONSOLE/ ...: tools/nest_home.py) and media moved out of Products/, DOCUMENTS/, Consoles/ into repos, so those links went nowhere. Each link is found again: (1) where it points as written, from the page (viewer links also from the viewer's folder, the root and 2026/), or with its leading ../ dropped, from the root; (2) through the repo moves (tools/nest_moves.json, tools/submodule_moves.json) and any Github.WardBeckSystems/<repo>/... whose repo now sits elsewhere; (3) by file name among the published files: the one in the page's own repo, else the one sharing the most of the path. Only files git tracks count (WBSps.ca's own and each public submodule's), since only those are published. A relative link that already reaches its file is left alone. Found links become https://wardbecksystems.github.io/ WBSps.ca/... (viewer links keep the viewer); a file over the site's size limit, a DXF, Rust build output, or outside a simulation repo's SIMULATION/ goes to GitHub (blob for a link, raw for an embedded picture). A link found nowhere is left as it was and counted.

- **Reads:** WBSps.ca's tracked files and every checked-out submodule's (git ls-files), tools/nest_moves.json, tools/submodule_moves.json, SITE_PART from tools/pages_build.py
- **Writes:** the .html pages inside the submodules, in place (left for each repo to commit); logs/public_links.repos.txt
- **Status:** active (first run 2026-12-04; run after repos or media move)
- **Rerun:** yes; links already public and correct stay the same, so a second run changes nothing
- **Needs:** git; standard library only
- **Related:** tools/pages_build.py, tools/nest_home.py, tools/relink_media.py, tools/audit_site.py

- **Did:** 3 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-04: Links: the repos' pages link the public site, at each file's place now (tools/public_links.py)

Usage:

```sh
python3 tools/public_links.py --help
python3 tools/public_links.py --dry-run [--only SUBMODULE-PATH ...]   # count the pages and links it would change
python3 tools/public_links.py [--only SUBMODULE-PATH ...] [--max-bytes 1000000]
```

Tutorial:

1. Make sure the clones are where they belong (tools/nest_home.py --dry-run says 0 to move).
2. Run --dry-run; read the counts and the "not found" list (the top 20 missing link roots).
3. Run it, then commit and push each repo named in logs/public_links.repos.txt, and record the new gitlinks in
   WBSps.ca (only once each repo is pushed).
4. --max-bytes must match the Pages build (.github/workflows/pages.yml uses 1000000): a bigger file is linked to
   GitHub, not the site.

Source: [public_links.py](public_links.py)

</details>

<details id="t-tools-qc-links-py"><summary><code>qc_links.py</code> — QC test for links: every link in the given HTML / Markdown pages leads somewhere real, or the test fails.</summary>

Generic: works on any static site or docs tree, not only WBSps.ca. Each page's links (href, src, srcset, Markdown [text](url) and ![alt](url)) are resolved on disk against the page's folder, or against the site root for links that start with "/" or with one of the site's own URLs (--site). A link fails when its target is missing, exists only in another letter case (static hosts such as GitHub Pages are case-sensitive), or is on disk but not published (git ignores or does not track it). A #fragment that names no id/name on the target page is a warning (--strict: a fail). External links are skipped unless --external, which asks each host politely (HEAD, paced per host, one retry on 429).

- **Reads:** the pages given (files or folders), or the pages git sees changed (--changed / --since); git ls-files for what is published; the network only with --external
- **Writes:** nothing, unless --json FILE (every finding); prints a summary and each failure
- **Status:** active
- **Rerun:** safe: read-only
- **Needs:** standard library only; git for --changed / --since / the unpublished check (skipped outside a git repo)
- **Related:** tools/audit_site.py, tools/public_links.py, tools/relink_media.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Index repos are the home of their projects: Console and Intercom hold every CONSOLE.* / INTERCOM.* clone

Usage:

```sh
python3 tools/qc_links.py --help
python3 tools/qc_links.py --changed                         # pages changed in the working tree (the quick gate)
python3 tools/qc_links.py --since origin/main               # pages changed since a commit (before a push)
python3 tools/qc_links.py index.html PAGES/                 # given pages / folders
python3 tools/qc_links.py PAGES/ --site https://wardbecksystems.github.io/WBSps.ca/ --site https://wbsps.ca/
python3 tools/qc_links.py docs/ --root docs --external --json /tmp/links.json
```

Tutorial:

1. After writing or moving pages, run it on what changed: `--changed` (or `--since origin/main` before pushing).
   Exit status 0 = every link resolves; 1 = failures (listed: page → link → why); 2 = bad arguments.
2. Fix each failure at its source (the tool that wrote the page, or the data), regenerate, run again.
3. Before a big push, run it on whole folders; add --external for a polite sample of outside links.
4. For WBSps.ca the full audit (front doors, Pages build, live crawl) is tools/audit_site.py; this is the fast,
   local gate it can't be.
5. In a hook or CI: `python3 tools/qc_links.py --since origin/main || exit 1`.

Source: [qc_links.py](qc_links.py)

</details>

<details id="t-tools-recategorize-modules-py"><summary><code>recategorize_modules.py</code> — Move modules to another category: the GitHub repo, its clone, the submodule, and the text that names the category.</summary>

Each row (code, from, to) of tools/module_categories.tsv is one module. Two cases: rename (no `to` repo yet): GitHub repo MODULES.<from>.<M>-<Fn> renamed MODULES.<to>.<M>-<Fn> (GitHub redirects the old name); the clone moved to where tools/wbs_home.py puts the new name; origin URL, gitlink and .gitmodules moved; "(<from>)" / Category-<from> / Modules/<from>/<M> in its pages and its GitHub description changed; committed and pushed. merge (a `to` repo exists: the same module twice): every file only the <from> copy has (README.md and index.html are rebuilt, not copied) goes into the <to> repo, committed and pushed; a file both have but different is kept as the <to> one and listed; the <from> repo is archived on GitHub, its submodule removed, its clone trashed (gio trash, logged in tools/trash_log.csv).

- **Reads:** tools/module_categories.tsv, the module clones (tools/modules_home.py), 2026/_catalog/drive/*.json (Drive keys)
- **Writes:** GitHub (repo rename / archive / description), the clones (moved, committed, pushed), WBSps.ca's index and .gitmodules (staged), tools/module_category_moves.tsv (appended), tools/submodule_moves.json, tools/trash_log.csv
- **Status:** one-off (done 2026-11-27: 107 UNSORTED modules sorted into their categories)
- **Rerun:** only with new rows: a module already moved has no <from> clone and is skipped ("no ... clone registered")
- **Needs:** git, gh (logged in as WardBeckSystems, network), gio (trash)
- **Related:** tools/modules_home.py, tools/wbs_home.py, tools/apply_module_moves.py, tools/move_relink.py, tools/make_category_pages.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/recategorize_modules.py --help
python3 tools/recategorize_modules.py --dry-run [CODE ...]   # each module's rename / merge plan, nothing changed
python3 tools/recategorize_modules.py [CODE ...]             # do it (all rows, or only these codes)
```

Tutorial:

1. Add rows "CODE<TAB>FROM<TAB>TO" to tools/module_categories.tsv (categories as in the repo names: FILTERS, METER ...).
2. Run --dry-run CODE and read the plan: a rename, or a merge with "N files copied, M differ".
3. Run it for those codes. Each "FAILED" line is a module to finish by hand; "DIFFERS" lines are files to compare.
4. Then run, in order: tools/modules_home.py, tools/apply_module_moves.py --moves tools/module_category_moves.tsv,
   tools/move_relink.py --map tools/submodule_moves.json, tools/make_category_pages.py; commit only those paths.

Source: [recategorize_modules.py](recategorize_modules.py)

</details>

<details id="t-tools-regen-module-readmes-py"><summary><code>regen_module_readmes.py</code> — Rebuild every module repo's README from its files, then commit and push each clone.</summary>

For each module (tools/modules_home.py module_dirs(), or only the CODEs given): pull the clone, rebuild README.md with tools/make_module_readmes.py readme() (only folders that hold something, real file counts, no Drive to-do lines), put its 3-D model section back from MECHANICAL/<code>.model.json (tools/module_models.py readme_section), and git rm the kind-folder READMEs that only said "The pictures are on Google Drive". A clone whose README changed is committed and pushed; one already ahead of origin is pushed. A module merged into another (its clone gone) is skipped.

- **Reads:** every module clone (via the 2026/Modules/<CAT>/<M> links), MECHANICAL/<code>.model.json, the Drive catalogue (make_module_readmes.load_drive)
- **Writes:** README.md in each module clone (drive-only kind READMEs removed), a commit in each changed clone, pushed
- **Status:** active (first run 2026-11-27; run after changing make_module_readmes.py or module_models.py)
- **Rerun:** yes; a README that comes out the same is not committed
- **Needs:** git with push rights to the WardBeckSystems module repos (network)
- **Related:** tools/make_module_readmes.py, tools/module_models.py, tools/modules_home.py, tools/pinout_build.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: One page per module: PAGES/<module>.html and .md (710) are redirects to the module's own page in its repo (M923A-H to M923), the full copies trashed; …

Usage:

```sh
python3 tools/regen_module_readmes.py --help
python3 tools/regen_module_readmes.py --dry-run [CODE ...]    # count drive-only READMEs; no git (2026/Modules links
                                                              # are still refreshed by modules_home)
python3 tools/regen_module_readmes.py --no-push M424 M462     # rebuild and commit, push nothing
python3 tools/regen_module_readmes.py                         # every module: rebuild, commit, push
```

Tutorial:

1. Make sure no other session has uncommitted work in the module clones (it stages README.md and commits).
2. Try one module with --no-push and read its README on disk and in `git -C <clone> show`.
3. Run for all; "PUSH FAILED" lines are clones to pull and push by hand. The last line counts the repos changed.
4. Then record the new gitlinks in WBSps.ca (git commit -- <paths>) once every clone is pushed.

Source: [regen_module_readmes.py](regen_module_readmes.py)

</details>

<details id="t-tools-relink-media-py"><summary><code>relink_media.py</code> — Point the site's broken links at where the files live now.</summary>

The media of WBSps.ca (photos, scans, drawings, PDFs, zips) was moved into the WardBeckSystems repos (clones in WBSps.ca/Github.WardBeckSystems); the pages still linked the old local paths, which GitHub Pages does not have. For every link tools/audit_site.py finds broken in the published pages: case the file is published in another letter case -> the published spelling (relative link) site path the site has it under another path (too many ../) -> that path, relative missing / the file is in a public WardBeckSystems repo -> that repo: pictures, scripts, styles and frames unpublished by raw.githubusercontent.com (Git LFS files by media.githubusercontent.com), links to the file's page on github.com _previews/<path>.jpg a generated thumbnail of a moved picture -> the picture itself, as above A file is found in the repos by its name (exact, then any letter case), then by the longest run of folder names it shares with the old path; then by its drawing number or its name without date / model prefixes (renamed files). A tie between repos, or a match on a common name alone, is left and listed. Private repos are never linked (visitors would get a 404); those links are listed. viewer.html?f=<old path> links keep their path: the old path -> repo path map is written to _catalog/moved/ (16 shards), and the viewer draws the file from GitHub. It changes only broken links, so a second run changes nothing.

- **Reads:** the published pages (tools/audit_site.py), every clone's origin tree (git ls-tree), repo visibility from GitHub (gh repo list), _catalog/exploded.json (tools/explode_manual.py)
- **Writes:** the pages with broken links, in place; _catalog/moved/<0-f>.json; with --report, a JSON of fixed / left links
- **Status:** active (run by tools/pipeline/run_all.sh after page_chrome.py)
- **Rerun:** yes; idempotent (only broken links change; the moved map is merged)
- **Needs:** git, gh (logged in, network: repo visibility)
- **Related:** tools/audit_site.py, tools/move_relink.py, tools/public_links.py, tools/explode_manual.py, viewer.html

- **Did:** 7 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Viewer: every file opens, wherever it lives now; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/relink_media.py --help
python3 tools/relink_media.py --dry-run --report /tmp/relink.json   # what it would fix, nothing written to the site
python3 tools/relink_media.py                                       # fix the links, write _catalog/moved/
```

Tutorial:

1. Push the repos first: only what GitHub has (origin/<branch>) counts, so unpushed files are not found.
2. Run --dry-run with --report and read the reasons ("ambiguous", "name only", "private repo", "not in any repo").
3. Run it, then commit the changed pages and _catalog/moved/ (git commit -- <paths>).
4. Check the rest with tools/audit_site.py (politely: Pages answers 429 when hit too fast).

Source: [relink_media.py](relink_media.py)

</details>

<details id="t-tools-render-cad-pdfs-py"><summary><code>render_cad_pdfs.py</code> — Render a PDF beside every CAD file in the archive, so each one can be read without the CAD program.</summary>

FOO.DWG -> FOO.pdf AutoCAD DWG (R12..2010) : LibreDWG dwg2dxf -> ezdxf -> PDF FOO.SchDoc -> FOO.pdf Altium / Protel DXP schematic (own renderer) FOO.sch (Eagle XML) -> FOO.pdf Eagle 6+ schematic, one page per sheet (own renderer) FOO.cdr -> FOO.pdf CorelDRAW artwork (LibreOffice / libcdr, headless) <board>.GTL/.GBL/... -> <board> GERBERS.pdf one PDF per Gerber job: top view, bottom view, then every layer and drill file on its own page (gerbonara) Each item renders in its own worker process (--jobs at once, --timeout each). A PDF beside the source that this script did NOT make is never touched (those are original plots); ours carry Creator "WBS render_cad_pdfs". Only sources newer than their PDF are redone (--force: all). Two sources sharing a name in one folder give FOO.dwg.pdf / FOO.sch.pdf. Each PDF gets a FOO.pdf.md sidecar (what it is, how it was made, parts / layers / text) where tools/module_layout.py note_for() puts notes (beside the file; in a module repo's kind folder, in <M>/OCR/), and the source's own .md gets a "Rendered PDF" line. Not rendered (no open-source reader): P-CAD 2002 / ACCEL binary .sch, OrCAD Capture .DSN, OrCAD SDT .sch; kicad-cli 9 opens only native .kicad_sch and GerbView has no command line.

- **Reads:** every .dwg / .SchDoc / .sch / .cdr / Gerber + drill file under ROOT
- **Writes:** FOO.pdf (or <job> GERBERS.pdf) beside each source, FOO.pdf.md sidecars, a line in the source's .md; one row per item appended to render_cad_pdfs.log.tsv at the WBSps.ca root
- **Status:** active
- **Rerun:** yes; skips PDFs that are up to date and never overwrites a PDF it did not make (--force redoes its own)
- **Needs:** LibreDWG dwg2dxf, LibreOffice (cdr), a venv with ezdxf>=1.3, gerbonara, olefile, PyMuPDF (made by --setup; the script re-runs itself under it); network once for --setup
- **Related:** tools/module_layout.py (note_for), tools/kicad_checks.py, tools/engineering/ (KiCad conversions)

- **Did:** 5 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/render_cad_pdfs.py --help
python3 tools/render_cad_pdfs.py --setup                      # once: build LibreDWG into ~/.local, make the venv
python3 tools/render_cad_pdfs.py ROOT --dry-run               # list what it would render, nothing written
python3 tools/render_cad_pdfs.py ROOT [--only dwg,gerber,sch,cdr] [--jobs 8] [--force] [--limit 20]
python3 tools/render_cad_pdfs.py --one FILE_OR_GERBER_DIR     # render one item (for testing)
```

Tutorial:

1. Run --setup once on a new machine (it downloads and builds LibreDWG 0.13.4).
2. Run with --dry-run on a clone or folder (e.g. a module repo's SCHEMATICS/) and read the counts per kind.
3. Try --one on a single file and open the PDF: compare it with the source (a rendering, not an original plot).
4. Run the folder; "FAIL" lines and the log's note column say what went wrong. Then commit in each repo.

Source: [render_cad_pdfs.py](render_cad_pdfs.py)

</details>

<details id="t-tools-run-suite-py"><summary><code>run_suite.py</code> — Smoke-test the Rust image and data suite end to end, then open its web dashboard.</summary>

Builds rust_image_data_suite (cargo build --release) when its binary is missing, writes a small text sample and a synthetic test image (PNG with Pillow, else a PPM), runs `rust_image_data_suite run-all` on them and prints a summary of its JSON report: OCR, image analysis, SVG vectorising, photo identification, word analysis and the sorting benchmarks. Then it starts the suite's API server (`serve`, dashboard from public/extractors/dist) on the port unless one is already listening, and opens it in the default browser.

- **Reads:** rust_image_data_suite/ (the Rust project, untracked at the WBSps.ca root), public/extractors/dist (dashboard)
- **Writes:** rust_image_data_suite/data_samples.txt, test_image.png (or .ppm), report_output.json; the release binary when it has to build; starts a background server process
- **Status:** active (developer check of the Rust suite; not part of the site build)
- **Rerun:** yes; overwrites the three sample / report files, reuses a server already on the port
- **Needs:** cargo (Rust) to build; Pillow optional (PPM fallback); a browser
- **Related:** rust_image_data_suite/, public/extractors/

- **Did:** 3 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/run_suite.py --help
python3 tools/run_suite.py                 # build if needed, run-all, print the report, serve on 26303 and open it
python3 tools/run_suite.py 8080            # the same, server on port 8080 (or set RUST_PORT)
```

Tutorial:

1. Install Rust (cargo) once; the first run compiles the suite in release mode, which takes a few minutes.
2. Run it and read the report: every sorting algorithm should say "Verified YES".
3. The dashboard opens in the browser; the server keeps running in the background (stop it by its PID).

Source: [run_suite.py](run_suite.py)

</details>

<details id="t-tools-screenshot-mjs"><summary><code>screenshot.mjs</code> — Screenshot a page in headless Chrome, safely next to other sessions: look at what you built before calling it done.</summary>

Starts its own Chrome on a random DevTools port with a fresh profile (so no shared port, no cached service worker, no other session clicking your page), optionally serves a folder on a random local port, loads the URL, waits, and writes a PNG — the whole page area or a clipped region, at any pixel scale. Chrome and the server stop after.

- **Reads:** the URL (http(s)://, or a path inside --serve DIR), the network only if the page asks for it
- **Writes:** the PNG given by --out (default ./screenshot.png); a temporary profile, removed afterwards
- **Status:** active
- **Rerun:** safe: writes only the PNG
- **Needs:** Node 22+ (built-in fetch / WebSocket); google-chrome or chromium (or CHROME=/path); python3 for --serve
- **Related:** tools/qc_links.py, tools/audit_site.py

- **Did:** 1 commit, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
node tools/screenshot.mjs --help
node tools/screenshot.mjs https://wbsps.ca/ --out /tmp/home.png
node tools/screenshot.mjs index.html#p51 --serve . --size 1500x1000 --out /tmp/p51.png
node tools/screenshot.mjs dist/#filters --serve /tmp/build --scale 2 --clip 800,780,1220,1300 --wait 6000
```

Tutorial:

1. Build to a scratch folder (never share another session's dev server or port), then --serve it.
2. Pick a window --size like the user's screen; --scale 2 or 3 with --clip to read small text.
3. Open the PNG (an image viewer, or Claude's Read tool) and look: alignment, overlaps, clipping, colours.
4. Pages that poll or animate never go idle: --wait is a fixed delay, not "network idle".
5. Apps that drive hardware or a local daemon (e.g. the XTM talking to the Audio Tap) still talk to it from
   headless Chrome: don't script clicks that switch real things on.

Source: [screenshot.mjs](screenshot.mjs)

</details>

<details id="t-tools-scrub-tracked-py"><summary><code>scrub_tracked.py</code> — Scrub the text files WBSps.ca still tracks under 2026/, the way the site build scrubs the site copy.</summary>

It borrows the ban list and scrub() of tools/pipeline/make_site.py. Every file git tracks under 2026/ is checked: a banned or private file is untracked (git rm --cached; the file stays on disk and gets a /path line in .gitignore), and every other text file is rewritten without e-mail addresses, logins or passwords.

- **Reads:** git ls-files -- 2026 in WBSps.ca; the ban list and private-file rules of tools/pipeline/make_site.py
- **Writes:** the scrubbed text files in place; .gitignore (banned paths appended); the git index (git rm --cached)
- **Status:** one-off (done 2026-11-27: 90 files scrubbed, 86 banned/private files untracked; 2026/ is no longer tracked, so a rerun finds nothing)
- **Rerun:** safe; a scrubbed file scrubs to itself, an untracked file is no longer listed
- **Needs:** git; tools/pipeline/make_site.py (imported)
- **Related:** tools/pipeline/make_site.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/scrub_tracked.py --help
python3 tools/scrub_tracked.py --dry-run          # what it would scrub and untrack, nothing written
python3 tools/scrub_tracked.py                    # scrub in place, untrack banned files, extend .gitignore
```

Tutorial:

1. Only useful if files under 2026/ are tracked again (git ls-files -- 2026). Today there are none.
2. Run --dry-run first and read the scrub / untrack lists (the first 15 of each are printed).
3. Run it, then look at git diff and the new lines at the end of .gitignore before committing those paths
   (git commit -- <paths>: other sessions share the index).

Source: [scrub_tracked.py](scrub_tracked.py)

</details>

<details id="t-tools-shrink-jpegs-py"><summary><code>shrink_jpegs.py</code> — Bring JPEGs that are too big down to about 1 MB each (the user: "they should be 1 MB").</summary>

For each path in a list file, a JPEG over 1,000,000 bytes is resized to at most 4000 px on its long side, its metadata stripped, and ImageMagick picks the quality so the file is at most 1 MB (jpeg:extent). The new file replaces the old one only if it came out under 1.05 MB. Then each repo the files belong to gets one commit of just those files, and is pulled (rebase) and pushed.

- **Reads:** LIST.txt (one JPEG path per line); the JPEGs; each file's git repo
- **Writes:** the JPEGs in place (a .shrink.jpg temp beside each while it works); a commit in every repo touched, pushed unless --no-push
- **Status:** active (first run 2026-11-28: big drawings in the repos)
- **Rerun:** safe; a file already at 1 MB or less is skipped. The originals are overwritten: keep original scans out of the list unless the user asked for them to be shrunk (RULEBOOK 5.1)
- **Needs:** ImageMagick (convert), git; push rights to the repos (as WardBeckSystems)
- **Related:** tools/psd_to_jpg.py, tools/audit_images.py, tools/apply_audit.py

- **Did:** 2 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Big files to 1 MB (user): tools/shrink_jpegs.py, psd_to_jpg.py makes JPEGs at most 4000 px and 1 MB; hard drive recovery done and trashed (logged)

Usage:

```sh
python3 tools/shrink_jpegs.py --help
python3 tools/shrink_jpegs.py LIST.txt --dry-run       # which files are over 1 MB, nothing written
python3 tools/shrink_jpegs.py LIST.txt --no-push       # shrink and commit in each repo, do not push
python3 tools/shrink_jpegs.py LIST.txt                 # shrink, commit, pull --rebase and push each repo
```

Tutorial:

1. Make the list, e.g. find <repo> -iname '*.jpg' -size +1000k > /tmp/big.txt (tools/audit_images.py finds them too).
2. Check each repo in the list has no staged work of someone else's: the commit takes only the listed files, but
   git add stages them in that repo's index.
3. Run --dry-run, then --no-push, and look at a few results (sharp enough? still readable?) before pushing.
4. A line FAILED means convert could not reach 1 MB; that file is left as it was.

Source: [shrink_jpegs.py](shrink_jpegs.py)

</details>

<details id="t-tools-sim-home-py"><summary><code>sim_home.py</code> — Keep each device simulation in its device's repository, and the simulator's catalogue pointing at it.</summary>

The user (2026-12-04): "these simulations should live on the repo of the device". So each plugin lives at <repo>/SIMULATION/<id>.js, its preview at <repo>/SIMULATION/<id>.png and its art in <repo>/SIMULATION/assets/ (one folder per repo: devices of a series share it). WBSps.ca keeps the simulator itself: siumulation.html, siumulation-index.html and siumulation-plugins/ (plugins.js, _manifest.json, wiki_links.js, _template.js); its tools are in tools/simulation/. siumulation-plugins/_manifest.json names each plugin's "repo"; this tool writes its "dir", that repo's SIMULATION/ folder as the site serves it, from tools/wbs_home.py. A plugin finds its art with SIM.art(id), which reads "dir" from the catalogue, so a repo can move without editing the plugin.

- **Reads:** siumulation-plugins/_manifest.json; the clones under WBSps.ca/Github.WardBeckSystems (tools/wbs_home.py); for move: plugins, previews/ and assets/ still left in siumulation-plugins/
- **Writes:** _manifest.json ("dir" of every entry); move: the plugins, previews and art into <repo>/SIMULATION/ (git init of a repo not cloned yet); move and readme: the Simulations section of each repo's README.md (between the <!-- simulations --> markers)
- **Status:** active (dirs, readme); move is one-off (done 2026-12-04: the plugins moved into 29 device repos)
- **Rerun:** safe; dirs and readme rewrite the same text, move finds nothing left to move
- **Needs:** standard library only (git for a new repo); node to rebuild the catalogue afterwards
- **Related:** tools/wbs_home.py, tools/nest_home.py, tools/simulation/build_catalog.js, tools/simulation/make_previews.js

- **Did:** 4 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/sim_home.py --help
python3 tools/sim_home.py dirs --dry-run     # which "dir" values and READMEs would change, nothing written
python3 tools/sim_home.py dirs               # refresh every "dir" in _manifest.json
python3 tools/sim_home.py readme             # refresh "dir", then each repo's Simulations section
python3 tools/sim_home.py move               # refresh "dir", move what is left in siumulation-plugins/, then readme
```

Tutorial:

1. After tools/nest_home.py moves clones into family folders, run `dirs`, then node tools/simulation/build_catalog.js
   so plugins.js follows; open siumulation-index.html and check a few plugins still find their art.
2. After adding a plugin to _manifest.json (with its "repo"), run `readme` so the repo's README lists it.
3. `move` is only for a plugin dropped into siumulation-plugins/ the old way: it rewrites its asset paths to
   SIM.art(id) and moves it, its preview and its art (NO OWNER lines: art whose plugin it cannot tell; add it to OWNER).
4. Commit in each device repo and in WBSps.ca with explicit paths.

Source: [sim_home.py](sim_home.py)

</details>

<details id="t-tools-smoke-test-py"><summary><code>smoke_test.py</code> — Check that the live sites answer after a deploy: WBSps.ca, XTM.WBSps.ca and the GitHub Pages mirror.</summary>

It looks up the three host names, then fetches a fixed list of pages and files (ENDPOINTS) eight at a time, with a 6 s timeout each, and prints one line per URL: pass or fail, HTTP status, time and size. A summary line (and every failure) is appended to logs/smoke_test.log. The exit code is 1 if anything failed, so a deploy script can stop on it.

- **Reads:** the network: DNS and HTTPS/HTTP of the ENDPOINTS below
- **Writes:** logs/smoke_test.log (appended; git-ignored)
- **Status:** active (run by tools/deploy.sh after the XTM deploy)
- **Rerun:** safe; read-only apart from the log line
- **Needs:** standard library only; network access
- **Related:** tools/deploy.sh, tools/audit_site.py

- **Did:** 5 commits, 2026-11-22 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-22: refactor(test): streamline smoke test into a lean ~80-line runner with concise check-in log

Usage:

```sh
python3 tools/smoke_test.py --help
python3 tools/smoke_test.py                    # check every endpoint, print the report, append to the log
```

Tutorial:

1. Run it after a deploy (tools/deploy.sh does), or when the site seems down.
2. Read the first line: OK (n/n passed) or FAIL. Each failing URL has its error in [ ].
3. GitHub Pages may answer 429 when hit fast; run again before chasing a single 429.
4. When a page moves or goes, update ENDPOINTS here (they must exist at the site root: check the file in the repo).

Source: [smoke_test.py](smoke_test.py)

</details>

<details id="t-tools-sort-module-folders-py"><summary><code>sort_module_folders.py</code> — Sort the loose files of each module folder into its kind folders.</summary>

The kind folders are SCHEMATICS/ MECHANICAL/ PINOUTS/ MANUALS/ PHOTOS/ SOFTWARE/ KICAD/ OCR/. For every file at a module's top level it asks tools/module_layout.py which kind it is (from its name, its .md note's origin and its siblings), and every .md note goes to OCR/. With --apply it moves them: git mv for files the module repo tracks (in batches), a plain rename for the media the repo ignores. It fixes the relative links inside the moved notes, makes a kind folder only when something goes in it, and appends old -> new paths (relative to 2026/) to tools/module_moves.tsv so the database and the site can follow (tools/apply_module_moves.py). ABOUT (what each kind folder holds) is also imported by tools/make_module_readmes.py.

- **Reads:** each module folder (2026/Modules/<CAT>/<M>, links to the clones, from tools/modules_home.py), its .md notes
- **Writes:** with --apply: the moved files and fixed notes in each module repo (git mv stages them there), tools/module_moves.tsv (appended). Even without --apply, tools/modules_home.py refreshes the 2026/Modules links
- **Status:** one-off (done 2026-11-25: every module folder sorted by kind); ABOUT is a library (imported by make_module_readmes)
- **Rerun:** safe; a sorted module has nothing at its top level to move. module_moves.tsv is appended, never rewritten
- **Needs:** git; tools/module_layout.py, tools/modules_home.py
- **Related:** tools/module_layout.py, tools/modules_home.py, tools/apply_module_moves.py, tools/make_module_readmes.py

- **Did:** 5 commits, 2026-11-25 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-27: Products/Modules: the 382 module repos moved from 2026/Modules into Products/Modules/<CATEGORY>/<Mxxx> (submodules); 147,661 links pointed there (tool…

Usage:

```sh
python3 tools/sort_module_folders.py --help
python3 tools/sort_module_folders.py --dry-run                  # counts per kind and random samples, nothing moved
python3 tools/sort_module_folders.py --apply                    # sort every module folder
python3 tools/sort_module_folders.py --apply 2026/Modules/AMPLIFIERS/M124    # just these folders
```

Tutorial:

1. Use it when files land loose at the top of module folders again (a new scan batch, a recovered drive).
2. Run the dry run and read the samples per kind: a drawing filed under MANUALS means module_layout.kind_of needs a
   rule, not a hand move. --samples sets how many per kind (default 15, or the N environment variable).
3. Run --apply on one module first, check its folders and that its notes' links still open.
4. Run tools/apply_module_moves.py so the database and site follow, then commit in each module repo with explicit paths.

Source: [sort_module_folders.py](sort_module_folders.py)

</details>

<details id="t-tools-sort-rd-drive-py"><summary><code>sort_rd_drive.py</code> — Sort folders of the R&D drive repos (ENGINEERING.RD-H-Drive, ENGINEERING.RD-APK) into the repos they belong to.</summary>

Each rule in RULES names a source folder (a repo and a path in it) and maps each file under it to a repo and a path there. Generated folder pages (index.html) are skipped; a file whose content (MD5) the target repo already tracks anywhere is not copied again; a name that is already there with other content is listed as a CLASH and not copied. The copies are committed in each target repo with explicit paths, then pulled (rebase) and pushed, unless the repo has no remote yet or holds earlier unpushed commits. --rm then git rms a source folder in its R&D repo (committed, not pushed) once every rule for it ran clean.

- **Reads:** the R&D drive clones and every target repo's tracked files (via tools/wbs_home.py)
- **Writes:** copied files + a commit in each target repo (pushed when safe); with --rm, a removal commit in the R&D repo
- **Status:** one-off (done 2026-11-27: REN TV Console -> M920/M921/M923/M926/M927 and the R-series model, M7XX -> M703D/M719, M82X_OLD -> M8205, POD_OLD -> PRODUCTS.PODS, D2000 and D8212F -> their PRODUCTS repos, APK folders -> EuroConsole, Engineering, ADVERTISEMENTS)
- **Rerun:** safe; files already in the target (same content) are skipped, clashes are never overwritten
- **Needs:** git; push rights to the target repos (as WardBeckSystems)
- **Related:** tools/wbs_home.py, tools/create_repos.py, tools/distribute_to_repo.py

- **Did:** 5 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/sort_rd_drive.py --help
python3 tools/sort_rd_drive.py --dry-run          # per rule: to copy / already there / clashes; nothing written
python3 tools/sort_rd_drive.py ren-m920 m719      # only these rules: copy, commit, push
python3 tools/sort_rd_drive.py --rm               # every rule, then remove the folders that are fully sorted
```

Tutorial:

1. To sort another R&D folder, add a rule to RULES (source folder -> function(rel) giving (repo, path in repo), or
   None to skip a file) and, if the source folder should go afterwards, its entry in RM.
2. Run --dry-run with the rule's name. Resolve every CLASH by hand (which copy is the real one?) before going on.
3. Run it without --dry-run; check each target repo's new commit. A repo with someone's unpushed commits is
   committed, not pushed: push it once its owner agrees.
4. Run --rm with every rule of that folder named; push the R&D repo yourself.

Source: [sort_rd_drive.py](sort_rd_drive.py)

</details>

<details id="t-tools-split-parts-py"><summary><code>split_parts.py</code> — Split the long lists of PARTS onto their own wiki sheets, so PARTS.html stays a small page (user, 2026-12-06).</summary>

From PARTS.md (made by the inventory pipeline, tools/pipeline/make_parts.py, and tools/internal_parts.py) it takes two sections: "Parts by device" becomes PAGES/Parts-by-device.md (.html), a section per device linked to the device's wiki page; "Full parts list" becomes PAGES/Parts-<category>.md (.html), one sheet per top category (WBS-CUSTOM, Passive, Electromechanical, Semiconductor, Hardware; the small ones together as Other). In PARTS.md and PARTS.html each section becomes a short list of its sheets, with an id so #parts-by-device and #full-parts-list still land there, and a marker comment so a section already split is left as it is. The sheets are rendered like every wiki sheet (tools/internal_parts.render_wiki).

- **Reads:** PARTS.md, PARTS.html (site root); PAGES/<device>.md (to link a device's page when it has one)
- **Writes:** PAGES/Parts-by-device.md/.html, PAGES/Parts-<category>.md/.html; PARTS.md and PARTS.html rewritten in place
- **Status:** active (first run 2026-12-06: PARTS.html 485 KB -> 49 KB)
- **Rerun:** safe; a split section carries the marker and is skipped. Run it after anything rebuilds PARTS.md / PARTS.html
- **Needs:** standard library only; tools/internal_parts.py and tools/pipeline/make_html.py (the wiki renderer)
- **Related:** tools/internal_parts.py, tools/pipeline/make_parts.py, tools/pipeline/make_html.py

- **Did:** 3 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/split_parts.py --help
python3 tools/split_parts.py --dry-run          # which sections are still whole, nothing written
python3 tools/split_parts.py                    # split them, write the sheets, rewrite PARTS.md/.html
```

Tutorial:

1. Run it right after the parts pipeline (tools/pipeline/make_parts.py) or tools/internal_parts.py rebuilds PARTS.
2. Read the last line: which sections it split and how big PARTS.html is now (it should be well under 100 KB).
3. Open PARTS.html and one of the PAGES/Parts-*.html sheets; check the #parts-by-device and #full-parts-list links.
4. A KeyError on a section title means PARTS.md renamed its ## heading: update the titles in main().

Source: [split_parts.py](split_parts.py)

</details>

<details id="t-tools-symbol-sheets-py"><summary><code>symbol_sheets.py</code> — Draw a module's pages (symbol, front panel, back panel) as SVG, a PowerPoint deck and a Visio document.</summary>

tools/symbol_synth.py builds each page as a list of primitives in millimetres, y up (KiCad's sense), and hands the pages here; one set of writers draws any of them, so the three formats always agree: ('rect', x0, y0, x1, y1, fill, line, width, name) fill / line: '#rrggbb' or None ('line', x0, y0, x1, y1, colour, width, name) ('circle', cx, cy, r, fill, line, width) ('text', x, y, text, size, colour, anchor, rot, bold) size: the em in mm; anchor start / middle / end; rot: degrees, ccw ('image', png, x0, y0, x1, y1, name) a picture (PNG file) filling the box svg(page, title) returns the SVG text (a PNG is embedded as base64); pptx(pages, path, title, footer) writes one 16:9 slide per page, every part an editable shape, upright when most pages are tall; vsdx(pages, path, title) writes the Visio package by hand (the parts Visio and LibreOffice read), a picture as a PNG in visio/media/.

- **Reads:** only what it is given (the primitives; the PNG files named by image primitives)
- **Writes:** the .pptx / .vsdx at the path it is given (svg() returns text; the caller writes it)
- **Status:** library (imported by tools/symbol_synth.py)
- **Rerun:** safe; the same pages give the same files (zip entries dated 2026-01-01)
- **Needs:** python-pptx (pptx only); everything else standard library
- **Related:** tools/symbol_synth.py, tools/make_symbol_showcase.py

- **Did:** 2 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Each module's KICAD/: beside the symbol, a PowerPoint deck and a Visio document of the symbol, front panel and back panel, with SVGs (170 modules)

Usage:

```sh
python3 tools/symbol_sheets.py --help       # this text; the drawing is done through tools/symbol_synth.py

import symbol_sheets as sh
open('x.svg', 'w').write(sh.svg(prims, 'title'))
sh.pptx([('heading', prims)], 'x.pptx', 'title', 'footer line')
sh.vsdx([('heading', prims)], 'x.vsdx', 'title')
```

Tutorial:

1. To change how every module's drawings look, change the writer here, then run tools/symbol_synth.py on one module
   (python3 tools/symbol_synth.py M124) and look at all three outputs (RULEBOOK 4: PowerPoint and Visio through
   LibreOffice to PDF; the SVG in Chrome).
2. A new kind of primitive needs a branch in bbox(), svg(), pptx() and vsdx(), or the formats will disagree.
3. Say what was not checked: LibreOffice opens the .vsdx, Microsoft Visio may not have been tried.

Source: [symbol_sheets.py](symbol_sheets.py)

</details>

<details id="t-tools-symbol-synth-py"><summary><code>symbol_synth.py</code> — Synthesize every module's symbol and panels from its repository's own data: KiCad, SVG, DXF, PowerPoint and Visio.</summary>

Two steps, both per module repository (WBSps.ca/Github.WardBeckSystems/MODULES/…/MODULES.<CAT>.<M>-<Function>, found through tools/wbs_home.py): 1. Data. RTO.json in the repo is the module's pinout. When it lacks a connector on its pins (the older, derived files) or the repo has none, it is filled from the archive's other readings of the same connector: the RTO-144 sheet (<M>.rto144.json, checked against the schematics) and the I/O pin reading (<M>.pins.json). Each is read from the module repo's own PINOUTS/ folder, where the sheets now live; the Engineering repo's RTO-144/<M>/ and IO/ copies are only a fallback for a module whose sheet has not been moved yet. A variant (variant_of) takes its base module's sheet, from that module's repo. Each pin then has connector, pin, signal, kind, port and polarity. A newer RTO.json (made by tools/pinout_build.py from the pinout pictures) is kept as it is: it is the best reading. 2. Drawings, from RTO.json alone, all from one layout (inputs left, outputs right, power top, grounds bottom, each port's + / - together, no-connects hidden, on the 2.54 mm grid), coloured by the module's category (CATEGORY_COLOURS) and pins by kind (PIN_COLOURS). The pages are drawn by tools/symbol_sheets.py. Every output says it was synthesized and from what. Edit RTO.json (or the readings it is made from), never the outputs. A module with no pinout read anywhere gets no symbol; it is listed (RULEBOOK 2.4: never invent pins).

- **Reads:** each module repo's RTO.json, PINOUTS/<M>.rto144.json, PINOUTS/<M>.pins.json and MECHANICAL/<M> - front panel.svg (tools/make_panels.py); fallback: Engineering/RTO-144/<M>/<M>.rto144.json, Engineering/IO/<M>.pins.json
- **Writes:** RTO.json (filled, when it changed) and in KICAD/: <M>.kicad_sym, <M>.pptx and <M>.vsdx (symbol, front panel, back panel), <M>-symbol.svg, <M>-symbol.dxf, <M>-front-panel.svg, <M>-back-panel.svg. The first outputs' <M>-symbol.pptx/.vsdx are removed, and an output that was a link (into Engineering) becomes the module's own file
- **Status:** active (the one symbol generator, RULEBOOK 2.2; synth_one is also called by tools/pinout_build.py, and tools/make_symbol_showcase.py imports modules, title_of, rel, CATEGORY_COLOURS)
- **Rerun:** safe; the outputs are rewritten from the data each time. Nothing is committed: commit in each module repo. The .dxf and .pptx carry a fresh timestamp / GUIDs each run: when nothing else changed, git checkout them
- **Needs:** ezdxf, python-pptx; Inkscape (front panel PNG, run with a clean environment); tools/wbs_home.py, tools/symbol_sheets.py
- **Related:** tools/symbol_sheets.py, tools/pinout_build.py, tools/make_panels.py, tools/kicad_checks.py, tools/make_symbol_showcase.py, tools/wbs_home.py

- **Did:** 5 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: tools/symbol_synth.py reads each module's RTO-144 sheet and I/O pins from its own PINOUTS/ folder; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/symbol_synth.py --help
python3 tools/symbol_synth.py --check            # what would change (RTO.json filled, modules drawn), nothing written
python3 tools/symbol_synth.py M124 M460          # these modules: data, then every drawing
python3 tools/symbol_synth.py --data-only        # fill every RTO.json, draw nothing
python3 tools/symbol_synth.py                    # every module
```

Tutorial:

1. After a pinout changes (RTO.json, an RTO-144 sheet, an I/O reading), run --check, then the module codes concerned.
2. Look at what it made (RULEBOOK 4): the -symbol.svg and -back-panel.svg in Chrome, the .pptx and .vsdx through
   LibreOffice to PDF, the .dxf with ezdxf's drawing add-on. Then tools/kicad_checks.py reads every symbol back.
3. A module listed under "no pinout data" needs its pinout read (tools/pinout_build.py from the pinout pictures),
   not made up.
4. Commit the KICAD/ folder and RTO.json in each module repo (explicit paths), then refresh the showcase
   (tools/make_symbol_showcase.py).

Source: [symbol_synth.py](symbol_synth.py)

</details>

<details id="t-tools-tools-repo-sh"><summary><code>tools_repo.sh</code> — Keep tools/ and its private home repo, "WBSps.ca Site building tools", in step.</summary>

The private repo WardBeckSystems/WBSps.ca-Site-building-tools is the home of every site-building tool (user, 2026-12-06); WBSps.ca keeps tools/ as a public mirror, because the GitHub Pages build runs tools/pages_build.py and a private repo cannot be a submodule of the public site. git subtree carries tools/ and its history both ways.

- **Reads:** WBSps.ca's history of tools/; the private repo on GitHub (network)
- **Writes:** push: the private repo's main; pull: a merge commit in WBSps.ca bringing its changes into tools/
- **Status:** active
- **Rerun:** safe: push only adds commits (fails if the private repo has changes WBSps.ca lacks: pull first)
- **Needs:** git (with subtree), network, the WardBeckSystems GitHub login
- **Related:** tools/make_tools_readme.py, tools/README.md, .github/workflows/pages.yml

- **Did:** 1 commit, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: tools/tools_repo.sh: tools/ in step with its private home, WardBeckSystems/WBSps.ca-Site-building-tools (push / pull / status via git subtree)

Usage:

```sh
tools/tools_repo.sh --help
tools/tools_repo.sh status      # what each side has that the other lacks
tools/tools_repo.sh push        # WBSps.ca tools/ -> the private repo (after committing tool changes here)
tools/tools_repo.sh pull        # the private repo -> WBSps.ca tools/ (after edits made in its own clone)
```

Tutorial:

1. Change tools in WBSps.ca/tools as usual; regenerate the catalogue (python3 tools/make_tools_readme.py);
   commit with explicit paths and push WBSps.ca.
2. Run `tools/tools_repo.sh push`: the private repo gets the same commits (only their tools/ part).
3. Edited a clone of the private repo instead? Push it there, then `tools/tools_repo.sh pull` here (a merge
   commit touching only tools/), check `git show --stat HEAD`, push WBSps.ca.
4. `status` first when unsure; never force-push either side.

Source: [tools_repo.sh](tools_repo.sh)

</details>

<details id="t-tools-verify-repos-py"><summary><code>verify_repos.py</code> — Check that every file of every WardBeckSystems clone is on GitHub, and count what is still left in the source folders.</summary>

For each clone (eight at a time) it fetches origin and compares: files in the folder, files in GitHub's main, uncommitted changes, commits not pushed, ignored files (kept on disk only) and LFS objects not uploaded. OK means local HEAD is origin's main, nothing is uncommitted and no LFS object is waiting (GitHub refuses a push with missing content, so HEAD == origin/main means GitHub holds every committed file). A repo that is not OK is BUSY if a distribute/build run is working in it right now (or its index is locked), else CHECK. Then, for each source folder in SOURCES that still exists, it counts the files not yet in a repo.

- **Reads:** every clone under WBSps.ca/Github.WardBeckSystems (tools/wbs_home.py) or under G_DIR; git fetch from GitHub; the module list in .gitmodules (tools/modules_home.py); the source folders in SOURCES
- **Writes:** nothing in the repos (git fetch updates their origin refs); --out FILE.tsv when given
- **Status:** active (written 2026-11-26 for the move into repos; the check before a local copy is deleted)
- **Rerun:** safe; read-only apart from the fetch
- **Needs:** git, git-lfs (for repos with LFS), pgrep; network access to GitHub
- **Related:** tools/wbs_home.py, tools/modules_home.py, tools/distribute_to_repo.py, tools/REORGANIZE.md

- **Did:** 5 commits, 2026-11-26 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-11-28: Github.WardBeckSystems: names repeated ten or more times in a folder (user): MODULES/<CAT>/, CONSOLE/(MODEL/), INTERCOM/, SUBASSEMBLY/, PRODUCTS/

Usage:

```sh
python3 tools/verify_repos.py --help
python3 tools/verify_repos.py                              # every clone, then the leftovers
python3 tools/verify_repos.py --repos Engineering PHOTOS   # just these repos
python3 tools/verify_repos.py --out /tmp/repos.tsv         # also a table, one row per repo
```

Tutorial:

1. Run it before deleting or trashing any local copy (RULEBOOK 1, tools/REORGANIZE.md): only an OK repo is safe.
2. Read the CHECK lines: uncommitted files (first three shown), unpushed commits, LFS objects not uploaded.
   Fix them in that repo (commit explicit paths, push as WardBeckSystems), then run again.
3. BUSY means another run is filling the repo now: wait and run again.
4. "kept on disk only (ignored)" lists repos whose ignored files exist nowhere else: decide whether they matter.
5. The last block counts files still in the old source folders; zero means that folder is empty of archive data.

Source: [verify_repos.py](verify_repos.py)

</details>

<details id="t-tools-wbs-home-py"><summary><code>wbs_home.py</code> — Where each WardBeckSystems repository lives in the official local copy, WBSps.ca/Github.WardBeckSystems.</summary>

Every tool that needs a clone asks here instead of building the path by hand. It scans the home folder (three levels down) for folders holding .git, and knows the nesting rule (user, 2026-11-28): a family of ten or more repos sharing the part of the name before the first dot gets a folder of that name, and inside it a group of ten or more sharing the next part gets one too. The repo's own folder keeps its full GitHub name: MODULES/AMPLIFIERS/MODULES.AMPLIFIERS.M124-Line-Amplifier (MODULES: 349; MODULES.AMPLIFIERS: 62) MODULES/MODULES.COMPUTERS.M5200-… (MODULES.COMPUTERS: 5, under ten) CONSOLE/MODEL/CONSOLE.MODEL.L1202A CONSOLE/CONSOLE.730050 SUBASSEMBLY/SUBASSEMBLY.SA14-293 INTERCOM/INTERCOM.… PRODUCTS/PRODUCTS.PODS CONSOLE/Console, INTERCOM/Intercom a family's index repo goes in its family's folder (Console and CONSOLE would clash where case does not count: macOS, Windows) Engineering, PHOTOS, Premote.WBSps.ca … everything else at the top

- **Reads:** the folders under WBSps.ca/Github.WardBeckSystems (only names and .git markers; scanned on first use, cached)
- **Writes:** nothing
- **Status:** library (imported by most tools: symbol_synth, sim_home, verify_repos, sort_rd_drive, nest_home, pinout_build, relink_media, distribute_to_repo, make_project_repos, audit_images, …)
- **Rerun:** safe; repos(refresh=True) rescans after clones move
- **Needs:** standard library only
- **Related:** tools/nest_home.py, tools/modules_home.py, tools/module_layout.py, tools/sim_home.py

- **Did:** 3 commits, 2026-11-28 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: Index repos are the home of their projects: Console and Intercom hold every CONSOLE.* / INTERCOM.* clone

Usage:

```sh
python3 -c "import sys; sys.path.insert(0, 'tools'); import wbs_home; print(wbs_home.repo_dir('Engineering'))"

from wbs_home import HOME, repo_dir, nest, repos
HOME                                                -> WBSps.ca/Github.WardBeckSystems (absolute)
repos()                                             -> {repo name: absolute folder} of every clone
repo_dir('MODULES.AMPLIFIERS.M124-Line-Amplifier')  -> its folder (absolute), wherever it is now
nest(name)                                          -> where a repo of that name belongs (relative to HOME)
rel(name)                                           -> its path from the WBSps.ca root (WBSps.ca/Github.WardBeckSystems/…)
families()                                          -> the family folders (MODULES, CONSOLE, …)
path_re()                                           -> regex: group 1 the repo, group 2 the path in it
```

Tutorial:

1. In a tool in tools/: put tools/ on sys.path (sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))))
   and `import wbs_home`. Never join HOME and a repo name yourself: the clone may sit in a family folder.
2. For a repo not cloned yet, repo_dir() returns where it belongs (nest), so a tool can clone or git init there.
3. After tools/nest_home.py re-files clones in the same run, call repos(refresh=True).
4. To read a repo name out of a stored path or link, use path_re().match(...) instead of splitting on '/'.

Source: [wbs_home.py](wbs_home.py)

</details>

### tools/pipeline/

<details id="t-tools-pipeline-archive-store-py"><summary><code>pipeline/archive_store.py</code> — Keep 2026/ the master copy of the archive, with WBSps.env only a drop folder that is empty between runs.</summary>

Every original file the archive ever held keeps its archive path (the key the database, the Drive links and the notes use) and one home in 2026/: the copy build.py filed, the same bytes filed elsewhere, or, for what the filing rules do not place, a sorted folder (Engineering/H drive, WEBSITE HISTORY, DOCUMENTS/Members, _inbox, _private ...). The table `originals` (src relative to WBSps.env, sha256, size, home relative to 2026/, how) records it, and sidecars (.meta.json, .exif.json, .ocr.json, .md beside an original) are kept in 2026/_sidecars/<archive path>. Four commands: view lay the archive out in WBSps.env again as hard links to the homes (no disk space), so every stage of run_all.sh reads it as before; files already there (new material) are left alone. settle every file in WBSps.env gets a home: new material is sorted in, filed copies become the home, a home a rebuild removed is linked again. Stops (exit 1) if any original is left without a home. clear empty WBSps.env: only files whose bytes are safe in their home are removed; anything else stops it. check every original's home exists with its size (with --hash, also its SHA-256). ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root), ENV is WBSps.ca/WBSps.env, DB is tools/pipeline/wbs_timeline.db (a link to 2026/timelines/wbs_timeline.db). 2026/Modules/<CAT>/<M> are links into the module repos in Github.WardBeckSystems/, so a home there is inside the module's repo.

- **Reads:** ENV (the drop folder), ROOT (2026/), DB tables originals and files
- **Writes:** view: hard links in ENV; settle: new homes in ROOT, ROOT/_sidecars, table originals, 2026/timelines/data/originals.csv; clear: deletes files (and empty folders) from ENV; check: nothing
- **Status:** active (run_all.sh: view first, settle twice, check, clear last)
- **Rerun:** yes, idempotent; view and settle never overwrite a home, clear removes only what is safe elsewhere
- **Needs:** standard library only
- **Related:** tools/pipeline/run_all.sh, tools/pipeline/build.py, tools/pipeline/make_everything.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/archive_store.py --help
python3 tools/pipeline/archive_store.py settle ENV ROOT DB --dry-run   # what it would sort in, nothing written
python3 tools/pipeline/archive_store.py check ENV ROOT DB --hash       # every home there, bytes compared
```

Tutorial:

1. run_all.sh calls it; by hand use the same three paths: WBSps.ca/WBSps.env, WBSps.ca/2026, tools/pipeline/wbs_timeline.db.
2. To add new material, drop it in WBSps.env and run run_all.sh; settle sorts what build.py did not file into _inbox/ etc.
3. Before trusting a clear, run "check" (add --hash after a disk move): it must report "problems: none".
4. If settle or clear stops, read the files it lists, give them a home (or fix the rule in RULES/PRIVATE), run again.
5. data/originals.csv is the readable list of every original and where it lives.

Source: [pipeline/archive_store.py](pipeline/archive_store.py)

</details>

<details id="t-tools-pipeline-audio-catalog-py"><summary><code>pipeline/audio_catalog.py</code> — Catalogue the archive's audio recordings so the wiki can list them: table `audio` and data/audio.csv.</summary>

Walks the archive for .wav and .mp3 files (each distinct file once, by SHA-256) and reads their headers, no decoding: WAV / BWF gives duration, sample rate, bit depth, channels and the Broadcast-WAV `bext` description, originator and origination date; MP3 gives a duration estimate from size and bitrate and the ID3v1 / ID3v2 title and artist. The table is dropped and written again on every run.

- **Reads:** ARCHIVE_DIR (WBSps.ca/WBSps.env during run_all.sh), skipping /compiled/ folders
- **Writes:** DB table audio (replaced), OUT_DIR/data/audio.csv (OUT_DIR is tools/pipeline, so 2026/timelines/data/audio.csv)
- **Status:** active (run_all.sh, after the curve notes)
- **Rerun:** yes; the table and the CSV are rebuilt from scratch each time
- **Needs:** standard library only
- **Related:** tools/pipeline/run_all.sh, tools/pipeline/archive_store.py, tools/pipeline/make_wiki.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/audio_catalog.py --help
python3 tools/pipeline/audio_catalog.py ARCHIVE_DIR DB OUT_DIR --dry-run   # count the recordings, nothing written
python3 tools/pipeline/audio_catalog.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline   # rebuild it
```

Tutorial:

1. run_all.sh runs it with the drop folder laid out (archive_store.py view); by hand, lay the view out first.
2. Check the printed line: N distinct audio files, H hours. A big drop means the archive view is incomplete.
3. make_wiki.py turns the table into the Recordings wiki page; open data/audio.csv to see each file's facts.

Source: [pipeline/audio_catalog.py](pipeline/audio_catalog.py)

</details>

<details id="t-tools-pipeline-audit-rotation-py"><summary><code>pipeline/audit_rotation.py</code> — Find the drawing scans that are turned on their side or upside down, so they can be shown upright. Rotates nothing.</summary>

For every drawing image (a drawing number in its name, or filed in a module's SCHEMATICS / MECHANICAL / PINOUTS folder) EasyOCR finds the text and the script measures how its lines run: lines that run up and down mean the sheet is turned 90 degrees one way or the other. The largest pieces of text are then read under each turn (0, 90, 180, 270) and scored by how confidently they read and how many title-block words they give (WARD-BECK, DRN, SCALE, ISSUE ...). The turn that reads best is the verdict; a close call is "unsure". rotate = degrees counter-clockwise that make it upright. Only drawings not audited before are read, unless --redo. ROOT_2026 is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root); the files table's dest paths are relative to it.

- **Reads:** DB table files (dest, sha256), the images under ROOT_2026 (2026/Modules/... are links into the module repos)
- **Writes:** DB table rotation_audit (sha256, dest, width, height, boxes, tall, verdict, rotate, scores, margin, sample), tools/pipeline/data/rotation_audit.csv, ROOT_2026/rotation_audit.html (every suspect shown turned, to check by eye)
- **Status:** active (run_all.sh, new drawings only; scan_one.py imports SIDE and score())
- **Rerun:** yes; audited drawings are skipped (--redo reads them all again); the CSV and the page are rewritten
- **Needs:** the OCR venv: easyocr, torch, numpy, Pillow (2026/extractors/ocr_tool/venv-gpu); OCR_GPU=1 for the GPU
- **Related:** tools/pipeline/make_rotation.py, tools/pipeline/reread_turned.py, tools/pipeline/scan_one.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/audit_rotation.py --help
python3 tools/pipeline/audit_rotation.py DB ROOT_2026 --dry-run   # how many drawings would be read, nothing written
python3 tools/pipeline/audit_rotation.py DB ROOT_2026 --report    # the CSV and the page again from the table, no OCR
OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/audit_rotation.py tools/pipeline/wbs_timeline.db 2026
```

Tutorial:

1. Run after build.py has filed the drawings (the files table); run_all.sh does it on every rebuild.
2. To try it on a few first: AUDIT_SAMPLE=50 (a spread across the archive) in the environment.
3. Open 2026/rotation_audit.html: each suspect is shown as it would look turned. A wrong one goes in
   data/rotation_overrides.json; make_rotation.py then shows the rest upright on the site.

Source: [pipeline/audit_rotation.py](pipeline/audit_rotation.py)

</details>

<details id="t-tools-pipeline-bom-ocr-py"><summary><code>pipeline/bom_ocr.py</code> — Turn the parts lists in scanned manuals into structured rows (ref, part, value, part number) for the BOM table.</summary>

It picks the OCR'd pages whose text has a parts-list heading (PARTS LIST, REFERENCE DESIGNATOR, BILL OF MATERIALS, COMPONENT LIST), at least three C/R/Q references, and a device that has no structured parts list yet. Each page is rendered (pdftoppm, 200 dpi) or opened, read again with EasyOCR word boxes (cached in ocr_boxes), the words grouped into rows by height, and the rows that start with a reference designator (C12, R4, Q2, IC1, CR3, T1, J2 ...) kept. The board comes from an SA14-nnn / 14-nnn / n-nnn number on the page. ROOT_2026 is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root); a page whose file is not filed there is read from WBSps.ca/WBSps.env.

- **Reads:** DB tables pages, documents, files, bom; the filed PDFs and images under ROOT_2026
- **Writes:** DB tables ocr_boxes (word boxes per page) and bom_ocr (board, device, source "sha#page", ref, part, value, manufacturer, mpn, line); make_bom.py merges bom_ocr into bom
- **Status:** active (run_all.sh, with the GPU venv; failures do not stop the run)
- **Rerun:** yes; pages already in bom_ocr are skipped and cached boxes are reused
- **Needs:** the OCR venv (easyocr, torch, Pillow; public/extractors/ocr_tool/venv-gpu), pdftoppm (poppler-utils); OCR_GPU=1 for the GPU
- **Related:** tools/pipeline/make_bom.py, tools/pipeline/ocr_media.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/bom_ocr.py --help
python3 tools/pipeline/bom_ocr.py DB ROOT_2026 --dry-run   # how many parts-list pages it would read, nothing written
OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/bom_ocr.py tools/pipeline/wbs_timeline.db 2026
```

Tutorial:

1. Run after OCR has filled the pages table and make_bom.py has made bom once (it skips devices that have one).
2. Watch "parts-list pages i/n, r component rows": 0 rows on many pages means the row grouping is off for that layout.
3. Then run make_bom.py to merge bom_ocr into bom and data/bom.csv; check a device's parts list on its wiki page.

Source: [pipeline/bom_ocr.py](pipeline/bom_ocr.py)

</details>

<details id="t-tools-pipeline-build-py"><summary><code>pipeline/build.py</code> — File every archive copy under its module, product, console or job, named YEAR - CODE - title, and record it all.</summary>

Stage 3 of the pipeline. It walks the archive view (WBSps.env, laid out by archive_store.py) and classifies each kept file by its folder and name: a job number (73065, 790236: the first two digits are the year), a module code (M460, RM405), a product (AMS2-N, POD16, microCOM ...), an advertisement, a console folder, a placed WBS Photos-1-001 drawing, or an OCR'd scan whose text names a known device. Years come from the dates found in each file (find_dates.py), the original file dates (file_dates.py), job numbers, the title blocks and make_dates_infer.py; undated variants borrow their family's year. With --apply each file is hard-linked into OUT_ROOT with a .md note beside it (module notes in OCR/), and the database tables are rebuilt. OUT_ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root): 2026/Modules/<CATEGORY>/<Mxxx>/<KIND>/<YEAR - Mxxx - title.ext> + OCR/<same name>.md (KIND: tools/module_layout.py) 2026/Products/<SERIES>/<model>/..., 2026/Consoles/Models/<model>/... 2026/Consoles/<decade>/<job# - name>/<YEAR - job# - title.ext> + <same name>.md 2026/Consoles/<decade or _undated>/<console name>/..., 2026/ADVERTISEMENTS/..., 2026/DOCUMENTS/... 2026/Modules/<CAT>/<M> are links to the module repos in Github.WardBeckSystems/MODULES/..., so module files land in their repo; a code with no repo gets a plain folder there.

- **Reads:** ARCHIVE_DIR (WBSps.ca/WBSps.env), DB tables documents, pages, dates, file_mtimes, prices, title_blocks, 2026/Engineering/Scans/*/scans.db, data/inferred_years.json, data/wbs_photos_1_001_titleblocks.json, projects.json (here), manual_inventory.json beside WBSps.env
- **Writes:** with --apply: files + .md notes under OUT_ROOT; DB tables modules, jobs, job_modules, files, projects (dropped and rebuilt), documents.path for PDFs. --db-only: the tables, no files. Neither: a plan printed, nothing written
- **Status:** active (run_all.sh; scan_one.py imports products_in, codes_in, device_folder, category, safe)
- **Rerun:** yes, run_all.sh moves the old Products/Consoles/ADVERTISEMENTS/DOCUMENTS/PHOTOS trees aside first; existing names get " (2)"; notes are overwritten
- **Needs:** standard library; tools/module_layout.py
- **Related:** tools/pipeline/run_all.sh, tools/pipeline/archive_store.py, tools/pipeline/find_dates.py, tools/module_layout.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/build.py --help
python3 tools/pipeline/build.py WBSps.env 2026 tools/pipeline/wbs_timeline.db --dry-run   # the plan only (hashes the whole view)
python3 tools/pipeline/build.py WBSps.env 2026 tools/pipeline/wbs_timeline.db --apply     # file everything, rebuild tables
```

Tutorial:

1. Do not run --apply by hand on a live tree: run_all.sh lays out the view, sets the old trees aside, runs this,
   then carries module repos and RTO-144 sheets over and settles every original (archive_store.py).
2. Run without --apply first: read "files to copy", "modules dated" and "by top folder" against the last run_all.log.
3. A file in the wrong place: fix the rule here (CATEGORIES, PRODUCT_SERIES, PLACED data, projects.json), not the tree.

Source: [pipeline/build.py](pipeline/build.py)

</details>

<details id="t-tools-pipeline-cam-js"><summary><code>pipeline/cam.js</code> — cam.js: draw Ward-Beck's board manufacturing files and pen plots live in the browser, with no stored renders.</summary>

window.WbsCam, bundled by esbuild from 2026/extractors/src/camDraw.ts (npm run build:cad). apertures(text) reads a D-code table (Tango .APT / .REP, CADSTAR FILM.USR, RS-274X %AD); gerber(text, ap, unit) a photoplot layer; excellon(text) an NC drill tape; hpgl(text) a pen plot; boardSvg(layers) stacks the layers into one SVG; plotSvg(plot) draws a plot; LAYER_COLOURS gives each layer role its colour. Engineering/CAM and Engineering/Plots pages (cam_template.html) use it.

- **Reads:** the Gerber, drill, aperture and HPGL files a page fetches (Engineering/CAM/<board>/, cam.json beside them)
- **Writes:** nothing; returns SVG markup to the page
- **Status:** runtime (served on the site as _catalog/cam.js; import_cam.py copies it there from tools/pipeline)
- **Rerun:** n/a; this file is build output: edit camDraw.ts and rebuild, never this file
- **Needs:** a browser; to rebuild, Node and esbuild in 2026/extractors
- **Related:** tools/pipeline/import_cam.py, tools/pipeline/cam_template.html, tools/pipeline/make_site.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<script src="../../_catalog/cam.js"></script>   then WbsCam.boardSvg(...) / WbsCam.plotSvg(...)
(cd 2026/extractors && npm run -s build:cad)     # rebuild from camDraw.ts
```

Tutorial:

1. Change the drawing in 2026/extractors/src/camDraw.ts, then run npm run -s build:cad there.
2. The build writes 2026/timelines/cam.js (package.json still points at ../timelines); copy it over this file
   and put this header back, then run import_cam.py so _catalog/cam.js is refreshed.
3. Open an Engineering/CAM board page and check every layer toggles and lines up with the drill holes.

Source: [pipeline/cam.js](pipeline/cam.js)

</details>

<details id="t-tools-pipeline-convert-media-py"><summary><code>pipeline/convert_media.py</code> — Convert the archive images OCR cannot open (Photoshop, PICT, Canon raw, WordPerfect and CorelDRAW art) into PNGs.</summary>

ImageMagick converts .psd .pct .pict .cr2 .bmp (first layer, flattened, at most 2400 px); LibreOffice converts .wpg and .cdr in batches of 30, and also CorelDRAW backups (.bak, .$$$) recognised by their RIFF/CDR header. Each PNG is named by the first 12 hex digits of its original's SHA-256, and the table `converted` ties it back to the original so ocr_media.py can read it and its text be traced to the right file. Originals already converted are skipped.

- **Reads:** ARCHIVE_DIR (WBSps.ca/WBSps.env), skipping forum / attachments / gallery / compiled folders
- **Writes:** OUT_DIR/<sha12>.png (normally tools/pipeline/data/converted, i.e. 2026/timelines/data/converted), DB table converted (orig_sha, orig_path relative to ARCHIVE_DIR, png_path, png_sha)
- **Status:** active (by hand, before ocr_media.py, when new art arrives; not in run_all.sh)
- **Rerun:** yes; converted originals are skipped, a PNG of the same name is overwritten
- **Needs:** ImageMagick (convert), LibreOffice (libreoffice --headless)
- **Related:** tools/pipeline/ocr_media.py, tools/pipeline/archive_store.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/convert_media.py --help
python3 tools/pipeline/convert_media.py ARCHIVE_DIR DB OUT_DIR --dry-run   # how many it would convert, nothing written
python3 tools/pipeline/convert_media.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline/data/converted
```

Tutorial:

1. Lay the archive view out first (archive_store.py view), so WBSps.env holds every original.
2. Run it; a PNG that did not appear means the converter could not read that file (try it by hand to see why).
3. Then run ocr_media.py: it reads the converted PNGs and stores their text against the original.

Source: [pipeline/convert_media.py](pipeline/convert_media.py)

</details>

<details id="t-tools-pipeline-drive-lookup-js"><summary><code>pipeline/drive_lookup.js</code> — drive_lookup.js: find a file's copy on the archive's Google Drive lazily, so pages can show scans the site does not carry.</summary>

Only the 1-in-256 slice of the Drive map that holds a path is fetched (_catalog/drive/xx.json, made by make_drive_links.py; the slice is FNV-1a over the path's UTF-8 bytes, low byte), and only when it is needed. driveLookup(path) -> Promise<[id, resourceKey, public?] | null> path: a 2026 path, or ../WBSps.env/<archive path> driveThumb(d, size) a Drive thumbnail URL for a lookup result wbsRepoRaw(src) the raw GitHub URL of a file in a WardBeckSystems repo clone path, or null wbsOff(img) an <img> that did not load (the scan is not on the website): its Drive copy, else its repo on GitHub, else a card wbsTurn(img) an <img data-rot="90|180|270"> that loaded: redrawn upright (counter-clockwise) so it fits its box

- **Reads:** _catalog/drive/<xx>.json beside this script (fetched), Google Drive thumbnails
- **Writes:** nothing; changes the <img> elements it is given
- **Status:** runtime (served on the site as _catalog/drive_lookup.js; make_drive_links.py copies it to 2026/_catalog)
- **Rerun:** n/a
- **Needs:** a browser
- **Related:** tools/pipeline/make_drive_links.py, tools/engineering/make_catalog.py, tools/pipeline/wbs_drawings.js

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<script src="_catalog/drive_lookup.js"></script>
<img src="<path>" data-f="<2026 path>" data-size="320" onerror="wbsOff(this)">
<img src="<path>" data-rot="90" onload="wbsTurn(this)">
```

Tutorial:

1. Edit it here, then copy it to the site's _catalog/drive_lookup.js (make_drive_links.py copies it into 2026/_catalog).
2. If shard_of() in make_drive_links.py changes, change shardOf here the same way, or every lookup misses.
3. Check a page with a scan that is not published: it should show the Drive thumbnail or the GitHub link.

Source: [pipeline/drive_lookup.js](pipeline/drive_lookup.js)

</details>

<details id="t-tools-pipeline-extract-cad-py"><summary><code>pipeline/extract_cad.py</code> — Read the text inside the archive's CAD / EDA files (labels, title blocks, part values) into the timeline database, without OCR.</summary>

Each kind is read its own way: .dxf TEXT / MTEXT / ATTRIB / block-attribute values (ezdxf; printable strings if ezdxf fails) .dwg printable strings (AutoCAD R11/R12 keeps text as plain bytes) .pcb Tango-PCB COMP / TEXT / NET records; binary P-CAD: printable strings .brd Eagle XML texts, element names and values, signal names .plt / .hpg HPGL plotter labels (LB...^C); lettering drawn as pen strokes has no text to recover .dsn / .sch OrCAD printable and UTF-16 strings Backups and files without an extension (.bak .$$$ .dbk .wrk .old .tmp) are recognised by their first bytes. One `pages` row per file (method 'cad'); identical files are read once.

- **Reads:** ARCHIVE_DIR (WBSps.ca/WBSps.env, and tools/pipeline/data/unzipped for zip contents; run_all.sh runs both)
- **Writes:** DB tables documents (category 'cad') and pages (method 'cad'); new files only
- **Status:** active (run_all.sh, after extract_office.py)
- **Rerun:** yes, resumable: a file already stored (same SHA-256) is skipped
- **Needs:** ezdxf (python package) for DXF; otherwise standard library
- **Related:** tools/pipeline/extract_office.py, tools/pipeline/unzip_all.py, tools/pipeline/import_cam.py, tools/pipeline/import_orcad.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/extract_cad.py --help
python3 tools/pipeline/extract_cad.py ARCHIVE_DIR DB --dry-run   # how many new CAD files, nothing written
python3 tools/pipeline/extract_cad.py WBSps.env tools/pipeline/wbs_timeline.db
python3 tools/pipeline/extract_cad.py tools/pipeline/data/unzipped tools/pipeline/wbs_timeline.db
```

Tutorial:

1. Lay the archive view out first (archive_store.py view) and unpack the zips (unzip_all.py); run_all.sh does both.
2. It prints "N CAD / EDA files read"; a page that says "[unreadable: ...]" names the error for that file.
3. find_dates.py and make_mentions.py then use the text (dates in title blocks, module numbers on drawings).

Source: [pipeline/extract_cad.py](pipeline/extract_cad.py)

</details>

<details id="t-tools-pipeline-extract-docs-py"><summary><code>pipeline/extract_docs.py</code> — Read the text of every Word (.docx) document in the archive into the timeline database, so it can be dated and searched.</summary>

A .docx is a zip: the text of word/document.xml, then its headers and footers, is taken with the tags stripped (one `pages` row per document, method 'docx'). The document's own created / modified dates from docProps/core.xml are kept in documents.pdf_creation_date as "created=... modified=...". Word lock files (~$...) and the old site's forum, attachments, gallery and compiled folders are skipped.

- **Reads:** ARCHIVE_DIR (WBSps.ca/WBSps.env during run_all.sh)
- **Writes:** DB tables documents (category 'docx') and pages (method 'docx'); new documents only
- **Status:** active (run_all.sh, right after archive_store.py view)
- **Rerun:** yes, resumable: a document already stored (same SHA-256) is skipped
- **Needs:** standard library only
- **Related:** tools/pipeline/extract_office.py, tools/pipeline/extract_cad.py, tools/pipeline/find_dates.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/extract_docs.py --help
python3 tools/pipeline/extract_docs.py ARCHIVE_DIR DB --dry-run   # how many new documents, nothing written
python3 tools/pipeline/extract_docs.py WBSps.env tools/pipeline/wbs_timeline.db
```

Tutorial:

1. Lay the archive view out first (archive_store.py view); run_all.sh does both.
2. It prints "N Word documents read"; 0 on a rerun is normal (nothing new).
3. find_dates.py then reads the new text for dates.

Source: [pipeline/extract_docs.py](pipeline/extract_docs.py)

</details>

<details id="t-tools-pipeline-extract-office-py"><summary><code>pipeline/extract_office.py</code> — Read the text of every non-PDF document in the archive (WordPerfect, Word, spreadsheets, web pages, email, code) into the database.</summary>

No OCR is needed for these. WordPerfect .wp/.wpd, Word .doc, .rtf and Excel .xls go through LibreOffice (headless, batches of 40; spreadsheets to CSV). The rest is read directly: .xlsx (all sheets, via xlsx_read.py), .txt .csv .md (the notes beside archive files) and engineering text (PIC / 8051 assembler, listings, configs, netlists, reports, BASIC / C source) as is, binary-looking files skipped; .htm/.html with tags stripped; .svg/.xml the text between tags; .eml its From / To / Date / Subject and body. One `pages` row per file (method 'office'); identical files read once.

- **Reads:** ARCHIVE_DIR (WBSps.ca/WBSps.env, and tools/pipeline/data/unzipped for zip contents; run_all.sh runs both)
- **Writes:** DB tables documents (category 'office') and pages (method 'office'); new files only
- **Status:** active (run_all.sh, after unzip_all.py)
- **Rerun:** yes, resumable: a file already stored (same SHA-256) is skipped
- **Needs:** LibreOffice (libreoffice --headless) for .wp/.wpd/.doc/.rtf/.xls; tools/pipeline/xlsx_read.py
- **Related:** tools/pipeline/extract_docs.py, tools/pipeline/extract_cad.py, tools/pipeline/xlsx_read.py, tools/pipeline/unzip_all.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/extract_office.py --help
python3 tools/pipeline/extract_office.py ARCHIVE_DIR DB --dry-run   # how many new files, nothing written
python3 tools/pipeline/extract_office.py WBSps.env tools/pipeline/wbs_timeline.db
python3 tools/pipeline/extract_office.py tools/pipeline/data/unzipped tools/pipeline/wbs_timeline.db
```

Tutorial:

1. Lay the archive view out first (archive_store.py view) and unpack the zips (unzip_all.py); run_all.sh does both.
2. Close any LibreOffice window first: a running instance can make the headless conversion return nothing.
3. It prints "N documents read (M through LibreOffice)"; "[LibreOffice could not read this file]" marks a failure.

Source: [pipeline/extract_office.py](pipeline/extract_office.py)

</details>

<details id="t-tools-pipeline-extract-text-py"><summary><code>pipeline/extract_text.py</code> — Stage 1: pull the page text out of every module and product PDF into the timeline database, OCR where there is none.</summary>

A PDF whose first three pages give more than 300 letters and digits has a text layer and is read in full with pdftotext (method 'text'). A scanned PDF is rendered (pdftoppm, 150 dpi, grey) and read with EasyOCR on the CPU in WORKERS processes (method 'ocr'): by default only the first 2 and last 4 pages, where the cover / copyright and the drawing title blocks are; with --all, every page. Category and code come from the path under each DIR (<CATEGORY>/<CODE>/...). RTO-144 connection sheets are skipped. Symbolic links are followed, because 2026/Modules/<CAT>/<M> are links into the module repos in Github.WardBeckSystems/.

- **Reads:** each DIR (normally WBSps.ca/2026/Modules and 2026/Products: the pipeline's working tree, not the site)
- **Writes:** DB tables documents and pages (created if missing); new pages only
- **Status:** active (by hand or ocr_queue2.sh, before run_all.sh; ocr_media.py does the other scans)
- **Rerun:** yes, resumable: documents are known by SHA-256, pages already stored are skipped
- **Needs:** pdfinfo, pdftotext, pdftoppm (poppler-utils); for OCR the OCR venv (easyocr, torch)
- **Related:** tools/pipeline/ocr_media.py, tools/pipeline/ocr_queue2.sh, tools/pipeline/find_dates.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/extract_text.py --help
python3 tools/pipeline/extract_text.py DB WORKERS DIR [DIR ...] --dry-run   # count new PDFs, nothing written
2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/extract_text.py tools/pipeline/wbs_timeline.db 3 --all 2026/Modules 2026/Products
```

Tutorial:

1. Use the OCR venv's python (easyocr is only there); WORKERS 3 suits an 8-core machine.
2. It prints how many pages it queued for OCR, then "OCR i/n" every 25 pages; it can be stopped and run again.
3. Afterwards run find_dates.py and then run_all.sh, so the new text dates and names the files.

Source: [pipeline/extract_text.py](pipeline/extract_text.py)

</details>

<details id="t-tools-pipeline-extractors-py"><summary><code>pipeline/extractors.py</code> — List the archive's extractors in run_all.sh order, with what each does and what it has found so far, as JSON.</summary>

Each step has its script, a plain description and a count query against the timeline database (pages of text, date mentions, files filed, title blocks read ...). The database is opened read-only; a table that is missing gives a null count. The extractor suite (2026/extractors, a local Vite app) shows this as its Extractors panel: GET /api/extractors runs "python3 -I extractors.py".

- **Reads:** DB (default tools/pipeline/wbs_timeline.db, a link to 2026/timelines/wbs_timeline.db), read-only
- **Writes:** nothing; JSON on stdout: [{step, script, what, count, unit}, ...]
- **Status:** active (the extractor suite's /api/extractors; its vite.config.ts still runs it from 2026/timelines)
- **Rerun:** yes, read-only
- **Needs:** standard library only
- **Related:** tools/pipeline/run_all.sh, tools/pipeline/file_facts.py, tools/pipeline/scan_one.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/extractors.py --help
python3 tools/pipeline/extractors.py                 # JSON for the default database
python3 tools/pipeline/extractors.py path/to/other.db
```

Tutorial:

1. Run it any time; it is quick and changes nothing. Pipe it through "python3 -m json.tool" to read it.
2. A count of null means that table does not exist yet: that stage has not run on this database.
3. When a stage is added to run_all.sh, add its row to STEPS here too.

Source: [pipeline/extractors.py](pipeline/extractors.py)

</details>

<details id="t-tools-pipeline-file-dates-py"><summary><code>pipeline/file_dates.py</code> — Recover the original modification dates of archive files from their Google Drive downloads, matched by SHA-256.</summary>

The copies in WBSps.env were re-copied and show 2026, but a Google Drive download keeps each file's original modification time (1995 for a DOS-era PCB file, say), on disk and inside the downloaded .zip files. This walks the given folders and zips, hashes every file dated before 2026-01-01 (newer is a copy or download date, ignored) and stores (sha256, mtime, year, name, source) in table `file_mtimes`. build.py then dates engineering files by it ("original file date").

- **Reads:** the download folders and .zip files named on the command line (they were in ~/Downloads)
- **Writes:** DB table file_mtimes (created if missing; rows added, never removed)
- **Status:** one-off (done 2026-10-18: 1,830 original dates, 1980-2024, from the H drive, ADVERTISEMENTS and WBS-INVENTORY downloads)
- **Rerun:** yes, safe: INSERT OR IGNORE on (sha256, mtime); run it again on any new Drive download
- **Needs:** standard library only
- **Related:** tools/pipeline/build.py, tools/pipeline/make_dates_infer.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/file_dates.py --help
python3 tools/pipeline/file_dates.py DB DIR_OR_ZIP [...] --dry-run   # count the dated entries, nothing written
python3 tools/pipeline/file_dates.py tools/pipeline/wbs_timeline.db ~/Downloads/ADVERTISEMENTS-2026...zip
```

Tutorial:

1. Download the folder from Google Drive (zip or unpacked); do not open or copy the files first (that resets dates).
2. Run it on the folder or zip; it prints how many entries it read and how many match files filed in 2026/.
3. Run build.py (run_all.sh) again so the files get their original dates.

Source: [pipeline/file_dates.py](pipeline/file_dates.py)

</details>

<details id="t-tools-pipeline-file-facts-py"><summary><code>pipeline/file_facts.py</code> — Show everything the archive's extractors know about one filed file, as JSON, for the extractor suite's inspector.</summary>

Given a path relative to 2026/ (the pipeline's working tree, as in the files table), it looks the file up and gathers, from every table that exists: its pages of text, title blocks, rotation verdict, dates, modules it names, viewer hover boxes, manual sections, parts list, Google Drive copy (with view / preview links) and the models it is filed under. The database is opened read-only. A path that is not filed gives {"dest": ..., "filed": false}. The extractor suite (2026/extractors) calls it for GET /api/file?path=.

- **Reads:** DB (default tools/pipeline/wbs_timeline.db), read-only
- **Writes:** nothing; JSON on stdout
- **Status:** active (the extractor suite's /api/file; its vite.config.ts still runs it from 2026/timelines)
- **Rerun:** yes, read-only
- **Needs:** standard library only
- **Related:** tools/pipeline/extractors.py, tools/pipeline/build.py, tools/pipeline/scan_one.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/file_facts.py --help
python3 tools/pipeline/file_facts.py "Modules/AMPLIFIERS/M124/MANUALS/1968 - M124 - WBS_M124_Docs.pdf"
python3 tools/pipeline/file_facts.py PATH --db path/to/other.db
```

Tutorial:

1. Copy a path from data/files.csv (the dest column) or from the site URL below 2026/.
2. Run it and pipe through "python3 -m json.tool"; "filed": false means build.py did not file that path.
3. Empty lists mean that stage found nothing for this file, or has not run yet.

Source: [pipeline/file_facts.py](pipeline/file_facts.py)

</details>

<details id="t-tools-pipeline-final-queue-sh"><summary><code>pipeline/final_queue.sh</code> — After the archive-wide GPU OCR: the photos inside zips, prices, title-block parsing, then the full rebuild (run_all.sh).</summary>

Waits until no GPU ocr_media.py is running, then runs in turn: ocr_media.py on data/unzipped (photos found inside zips), prices.py, title_blocks.py parse and run_all.sh. A failed step does not stop the next. ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root); ARCHIVE is WBSps.ca/WBSps.env.

- **Reads:** wbs_timeline.db, data/unzipped, WBSps.env (price lists), the 2026/ tree
- **Writes:** wbs_timeline.db (pages, prices, title_blocks ...); logs/ocr_unzipped.log, prices.log, title_blocks_parse.log, run_all.log (and everything run_all.sh writes)
- **Status:** one-off (done 2026-10-18: the first queue after the GPU OCR; final_queue2.sh and final_queue3.sh followed)
- **Rerun:** safe; every step skips what is already done, run_all.sh rebuilds the tree
- **Needs:** public/extractors/ocr_tool/venv-gpu (EasyOCR on the GPU), pgrep, everything run_all.sh needs
- **Related:** tools/pipeline/final_queue2.sh, tools/pipeline/final_queue3.sh, tools/pipeline/ocr_media.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/final_queue.sh --help
tools/pipeline/final_queue.sh --dry-run    # print the steps, nothing started
nohup tools/pipeline/final_queue.sh &      # run the queue (hours)
```

Tutorial:

1. Start it while the GPU OCR (ocr_media.py) still runs; it waits for it to end.
2. Follow logs/run_all.log; "final_queue done <date>" is its last line.
3. Use final_queue3.sh instead when CPU OCR (ocr_everything*.sh) or a rebuild may also be running.

Source: [pipeline/final_queue.sh](pipeline/final_queue.sh)

</details>

<details id="t-tools-pipeline-final-queue2-sh"><summary><code>pipeline/final_queue2.sh</code> — Second pass, after both the GPU OCR and the first rebuild: the photos inside zips, prices, title blocks, rebuild again.</summary>

Waits two minutes, then until neither the GPU ocr_media.py nor run_all.sh is running, then runs in turn: ocr_media.py on data/unzipped, prices.py, title_blocks.py parse and run_all.sh. A failed step does not stop the next. ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root); ARCHIVE is WBSps.ca/WBSps.env.

- **Reads:** wbs_timeline.db, data/unzipped, WBSps.env (price lists), the 2026/ tree
- **Writes:** wbs_timeline.db (pages, prices, title_blocks ...); logs/ocr_unzipped.log, prices.log, title_blocks_parse.log, run_all.log (and everything run_all.sh writes)
- **Status:** one-off (done 2026-10-18: second pass after final_queue.sh; final_queue3.sh followed)
- **Rerun:** safe; every step skips what is already done, run_all.sh rebuilds the tree
- **Needs:** public/extractors/ocr_tool/venv-gpu (EasyOCR on the GPU), pgrep, everything run_all.sh needs
- **Related:** tools/pipeline/final_queue.sh, tools/pipeline/final_queue3.sh, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/final_queue2.sh --help
tools/pipeline/final_queue2.sh --dry-run    # print the steps, nothing started
nohup tools/pipeline/final_queue2.sh &      # run the queue (hours)
```

Tutorial:

1. Start it while the GPU OCR or a rebuild still runs; it waits for both to end.
2. Follow logs/run_all.log; "final_queue2 done <date>" is its last line.
3. final_queue3.sh does the same and also waits for the CPU OCR: prefer it.

Source: [pipeline/final_queue2.sh](pipeline/final_queue2.sh)

</details>

<details id="t-tools-pipeline-final-queue3-sh"><summary><code>pipeline/final_queue3.sh</code> — Final pass, after every OCR process (GPU forwards, CPU backwards) and any rebuild: title blocks, prices, rebuild.</summary>

Waits five minutes, then until no ocr_media.py, run_all.sh or ocr_everything*.sh is running, then runs in turn: ocr_media.py on data/unzipped (photos inside zips), title_blocks.py ocr (drawings new in the rebuilt tree), prices.py, title_blocks.py parse and run_all.sh. A failed step does not stop the next. ROOT is the pipeline's working tree WBSps.ca/2026 (untracked; not the site root); ARCHIVE is WBSps.ca/WBSps.env.

- **Reads:** wbs_timeline.db, data/unzipped, WBSps.env (price lists), the 2026/ tree
- **Writes:** wbs_timeline.db (pages, title_blocks, prices ...); logs/ocr_unzipped.log, title_blocks_ocr3.log, prices.log, title_blocks_parse.log, run_all.log (and everything run_all.sh writes)
- **Status:** one-off (done 2026-10-18: "final_queue3 done Sun 18 Oct 2026 08:25:23 AM EDT" in logs/run_all.log)
- **Rerun:** safe; every step skips what is already done, run_all.sh rebuilds the tree
- **Needs:** public/extractors/ocr_tool/venv-gpu (EasyOCR on the GPU), pgrep, everything run_all.sh needs
- **Related:** tools/pipeline/final_queue.sh, tools/pipeline/ocr_everything.sh, tools/pipeline/title_blocks.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/final_queue3.sh --help
tools/pipeline/final_queue3.sh --dry-run    # print the steps, nothing started
nohup tools/pipeline/final_queue3.sh &      # run the queue (hours)
```

Tutorial:

1. Start it once the OCR runs (ocr_everything.sh, ocr_everything_cpu.sh) are going; it waits for all of them.
2. Follow logs/title_blocks_ocr3.log, then logs/run_all.log; "final_queue3 done <date>" is the last line.
3. Afterwards check the rebuilt site pages and run the link audit.

Source: [pipeline/final_queue3.sh](pipeline/final_queue3.sh)

</details>

<details id="t-tools-pipeline-find-dates-py"><summary><code>pipeline/find_dates.py</code> — Stage 2: find every date written in the stored page text and score how much it can be trusted.</summary>

Each page's text (whitespace flattened) is searched with six patterns, strongest first; a span taken by a stronger pattern is not counted again: manual_issue 3 MANUAL ISSUE #2 ... MAY 1979 copyright 3 (c) 1978, Copyright 1978, (c)1978 (a copyright of another company scores 1) labelled 3 DATE: 12-4-77, ISSUED 77/04, DRAWN ... 1977 month 2 APRIL 1978, Jan. 78 numeric 2 12/04/77 (slash dates only: NNN-NN-NNN is Ward-Beck's drawing-number format) year 1 a bare 19xx with no label (weak; part numbers can look like years) Only 1967 (Ward-Beck's founding) to 2026 counts; two-digit years mean 19xx. The month is kept only when unambiguous.

- **Reads:** DB table pages (every page of text from the extractors and OCR)
- **Writes:** DB table dates (doc_id, page, kind, score, year, month, raw, context), dropped and rebuilt
- **Status:** active (run_all.sh, after the extractors; scan_one.py imports PATTERNS and parse())
- **Rerun:** yes; the table is rebuilt from scratch each time
- **Needs:** standard library only
- **Related:** tools/pipeline/build.py, tools/pipeline/make_dates_infer.py, tools/pipeline/scan_one.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/find_dates.py --help
python3 tools/pipeline/find_dates.py DB --dry-run   # count the mentions by kind, nothing written
python3 tools/pipeline/find_dates.py tools/pipeline/wbs_timeline.db
```

Tutorial:

1. Run after new text has come in (extract_*.py, ocr_media.py); run_all.sh does it before build.py.
2. Read the counts per kind with their year ranges; a year outside 1967-2026 cannot appear.
3. build.py and make_dates_infer.py use the score >= 2 mentions to date files and models.

Source: [pipeline/find_dates.py](pipeline/find_dates.py)

</details>

<details id="t-tools-pipeline-folder-index-py"><summary><code>pipeline/folder_index.py</code> — Give every archive folder an index.html, so a folder link works on GitHub Pages (Pages does not list folders).</summary>

Walks the archive trees under ROOT (TREES: Consoles, Modules, Products, DOCUMENTS, PHOTOS, ADVERTISEMENTS, YOU_TUBE, PARTS, Engineering, PAGES, WEBSITE HISTORY, _inbox; a tree that is not there is skipped). Each page shows the way down to it (breadcrumbs), its sub-folders with how many files each holds, and its files, each opening in the viewer, with its year (YYYY|n) where the name starts with one. A module folder shows its own front panel (MECHANICAL/<M> - front panel.svg) and its files grouped by kind folder (tools/module_layout.py KINDS); a category shows its modules as panel cards. A converted board's folder (board.json, written by tools/engineering/link_subassemblies.py) gets a line linking its sub-assembly repo. Folders that already have a page of their own (a model's or job's page from make_html.py, the advertisements timeline) are left alone; a page this script wrote before (it carries <meta name="generator" content="folder_index.py">) is written again from scratch. Files on the ban list (data/banned.json), notes (.md), JSON and traced DXF copies are not listed; plugin/, target/ and node_modules/ are not walked. ROOT is the folder the trees sit in, and the folder the pages' links climb back to (index.html, viewer.html, WBS_Logo.svg). run_all.sh passes WBSps.ca/2026, the pipeline's untracked working tree (tools/pipeline/../../2026). The published site is the WBSps.ca repo root, which holds Engineering/, PAGES/ and YOU_TUBE/ too: pass "." from the repo root to refresh those pages (Consoles/, Modules/, Products/ ... are gone there and are skipped).

- **Reads:** the folders under ROOT/<tree>; data/banned.json; tools/module_names.tsv (module functions); board.json
- **Writes:** ROOT/<tree>/**/index.html, only where there is none or where this script wrote the old one
- **Status:** active (run_all.sh, before page_chrome.py; folder_watch.py also runs it)
- **Rerun:** idempotent, but every page it ever wrote is rewritten WITHOUT the skin link and page script that page_chrome.py adds afterwards. On 2026-12-06 a run on the repo root rewrote every folder page there and dropped their skin; page_chrome.py had to put it back. So: scope it with --tree, and always run page_chrome.py on the same folders right after.
- **Needs:** standard library only; tools/module_layout.py
- **Related:** tools/pipeline/page_chrome.py, tools/pipeline/folder_watch.py, tools/pipeline/make_html.py, tools/engineering/link_subassemblies.py, tools/module_layout.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/folder_index.py --help
python3 tools/pipeline/folder_index.py . --tree Engineering --dry-run   # how many pages it would write, nothing written
python3 tools/pipeline/folder_index.py . --tree Engineering             # rewrite the Engineering folder pages
python3 tools/pipeline/folder_index.py 2026                             # every tree under 2026 (what run_all.sh does)
```

Tutorial:

1. Decide which folders changed and limit the run to their trees: --tree NAME (repeatable, top-level folder names
   under ROOT). Without --tree every tree in TREES is walked.
2. Run with --dry-run and read the count. Thousands when you expected tens means the scope is too wide.
3. Run it for real, then at once give the same folders their chrome back:
       python3 tools/pipeline/page_chrome.py . --only Engineering
   (page_chrome.py must use the same ROOT and the same folders.)
4. Open a rewritten page (e.g. a board under Engineering/PCB/): breadcrumbs, files, the sub-assembly line, and the
   front-panel skin from page_chrome.py.
5. git diff --stat: only the folders you meant should have changed. Commit those paths only.

Source: [pipeline/folder_index.py](pipeline/folder_index.py)

</details>

<details id="t-tools-pipeline-folder-watch-py"><summary><code>pipeline/folder_watch.py</code> — Keep the folder pages up to date while the archive is being worked on, without running the whole pipeline.</summary>

A background watcher. Every 30 s (at the lowest priority, nice 19) it takes each archive folder's own modification time and whether it has an index.html, in the trees Consoles, Modules, Products, DOCUMENTS, PHOTOS, ADVERTISEMENTS, YOU_TUBE, PARTS, Engineering and PAGES under ROOT. When a folder appears, changes (a file added, renamed or removed) or loses its index.html, it runs folder_index.py ROOT and then page_chrome.py ROOT, so the pages are rewritten and get their skin and page script back. While run_all.sh is rebuilding (an _old_* folder sits in ROOT) it waits, since run_all.sh writes the pages itself at the end. ROOT is the archive working tree, WBSps.ca/2026 (the same root run_all.sh uses). Do not point it at the WBSps.ca repo root: each round runs folder_index.py and page_chrome.py over the WHOLE root, unscoped (see folder_index.py: on 2026-12-06 a run on the repo root rewrote every folder page there).

- **Reads:** the folder tree under ROOT (modification times only)
- **Writes:** through folder_index.py and page_chrome.py: the folder pages under ROOT; logs/folder_watch.pid and logs/folder_watch.log (one line per round that rewrote pages)
- **Status:** active (started by hand in the background; not part of run_all.sh)
- **Rerun:** runs until killed; starting a second copy overwrites the pid file, so stop the first one before
- **Needs:** standard library only; tools/pipeline/folder_index.py and page_chrome.py
- **Related:** tools/pipeline/folder_index.py, tools/pipeline/page_chrome.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/folder_watch.py --help
nohup python3 -I tools/pipeline/folder_watch.py 2026 &        # watch 2026/ in the background
kill "$(cat tools/pipeline/logs/folder_watch.pid)"             # stop it
```

Tutorial:

1. Start it from the WBSps.ca repo root with nohup (above) when you will be adding or moving files in 2026/ for a
   while and want the folder pages to follow.
2. Watch tools/pipeline/logs/folder_watch.log: a line per round that found changed folders.
3. Stop it with the kill line before a big move or a run_all.sh you do not want it to race with (it already
   pauses while _old_* folders exist, but only from the moment they appear).

Source: [pipeline/folder_watch.py](pipeline/folder_watch.py)

</details>

<details id="t-tools-pipeline-hotspots-py"><summary><code>pipeline/hotspots.py</code> — Hover links in the viewer: where a module number is printed on a drawing, scan or manual page, link it to its wiki page.</summary>

The pages that name a module (the mentions table, from make_mentions.py) are read again with EasyOCR for word boxes; the boxes are cached in the database (table hot_boxes: sha256, page, image width and height, boxes as JSON), so only new pages are read. A PDF page is rendered with pdftoppm at 150 dpi; a picture is shrunk to 2200 px (1400 px on a second try when the GPU runs out of memory). Every box whose text holds a known module number becomes a hotspot, narrowed to the number's share of the phrase. Mentions with no box (PDF pages, which the browser draws itself, and pages not read yet) are listed by page only. DB is the timeline database (tools/pipeline/wbs_timeline.db, a link into 2026/timelines/). ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026): the files table's dest paths are relative to it.

- **Reads:** DB tables modules, files, mentions, hot_boxes; the filed pictures and PDFs under ROOT
- **Writes:** DB table hot_boxes (new pages added); ROOT/_catalog/hotspots.js: window.HOTSPOTS = {dest: [[page, x0, y0, x1, y1, code], ...]} with coordinates as fractions of the page
- **Status:** active (run_all.sh, with the OCR venv's python)
- **Rerun:** incremental: pages already in hot_boxes are not read again; hotspots.js is rewritten every run
- **Needs:** easyocr, Pillow, torch (the OCR venv: public/extractors/ocr_tool/venv-gpu); pdftoppm (poppler-utils); a GPU when OCR_GPU=1. Only the standard library with --no-ocr.
- **Related:** tools/pipeline/make_mentions.py, tools/pipeline/make_contents.py (uses hot_boxes), tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/hotspots.py --help
python3 tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # pages still to read, nothing written
python3 tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db 2026 --no-ocr    # only rewrite hotspots.js
OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/hotspots.py tools/pipeline/wbs_timeline.db 2026
```

Tutorial:

1. Run make_mentions.py first (run_all.sh does): it decides which pages name a module.
2. --dry-run says how many pages still need word positions. Hundreds take a while on the CPU; use OCR_GPU=1.
3. Run it with the OCR venv's python. HOTSPOTS_NO_OCR=1 (or --no-ocr) skips the reading and only writes the file.
4. Open a drawing in viewer.html and hover a module number: it should link to the module's page.

Source: [pipeline/hotspots.py](pipeline/hotspots.py)

</details>

<details id="t-tools-pipeline-import-cam-py"><summary><code>pipeline/import_cam.py</code> — Bring Ward-Beck's board manufacturing files out of the archive so they can be drawn live in the browser.</summary>

Gerber photoplots, NC drill tapes, aperture lists and HPGL pen plots are found by what they hold, not by name: a Gerber layer (%FS..., G54D..., X...Y...D0n*), an Excellon tape (M48, or T1 and X...Y... lines), an aperture list (Tango "Aperture Information", CADSTAR "PHOTOPLOTTER DEFINITION"), in folders and inside ZIP files (1990s DOS "implode" members through unzip). Folders named "wbsPS-NOT UPLOADED" are left out. A set is the files of one board side by side; the same layers seen again (a ZIP of the folder, a second drive copy) are one board, and a part copy adds only the layers it alone kept. Each board gets its layers in drawing order with their role (copper, mask, silk, drill), the photoplotter's aperture table and the coordinate unit. The archive is only copied from, never changed. ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder that archive_store.py view lays out (hard links into 2026/) at the start of run_all.sh and empties at the end: between runs it is empty or missing, so run this inside a run_all.sh run or after `archive_store.py view`. ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026). The drawing code is cam.js, built from extractors/src/camDraw.ts.

- **Reads:** every file under ARCHIVE_DIR (and inside its ZIPs); tools/pipeline/cam_template.html and cam.js
- **Writes:** ROOT/Engineering/CAM/<board>/ (the files and cam.json), ROOT/Engineering/CAM/cam_index.json and index.html, ROOT/Engineering/Plots/<folder>/ (the .PLT files), ROOT/_catalog/cam.js
- **Status:** active (run_all.sh)
- **Rerun:** rebuilds from scratch: every board folder under Engineering/CAM/ and all of Engineering/Plots/ are deleted and written again (anything added there by hand is lost)
- **Needs:** standard library only; unzip (for imploded ZIP members)
- **Related:** tools/pipeline/import_orcad.py, tools/pipeline/cam.js, tools/pipeline/cam_template.html, tools/pipeline/archive_store.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/import_cam.py --help
python3 tools/pipeline/import_cam.py WBSps.env 2026 --dry-run   # the boards and plots it finds, nothing written
python3 tools/pipeline/import_cam.py WBSps.env 2026             # rebuild Engineering/CAM and Engineering/Plots
```

Tutorial:

1. Make sure WBSps.env holds the archive (archive_store.py view, as run_all.sh does).
2. --dry-run lists the boards it would write and counts the pen plots; check a new board is there.
3. Run it, then open 2026/Engineering/CAM/index.html: every board and plot drawn live.

Source: [pipeline/import_cam.py](pipeline/import_cam.py)

</details>

<details id="t-tools-pipeline-import-orcad-py"><summary><code>pipeline/import_orcad.py</code> — Bring Ward-Beck's OrCAD (SDT, DOS) schematics, netlists and bills of materials out of the archive, drawn live.</summary>

Every .SCH, .NET, .BOM and .LIB file is found in the archive folders and inside ZIP files (imploded members through unzip); "wbsPS-NOT UPLOADED" is left out and the same bytes seen twice are kept once. Files are grouped into one project per folder, whichever drive export they came from. What is read: .SCH OrCAD SDT "32bit Schematic" (binary, starts x100): the title block (title, drawing number, date), every part placed on the sheet (record type 3: position, reference, value), net labels (type 7) and ports (type 9) where they sit, and the sheets it calls. The part symbols live in OrCAD's libraries, which the archive does not hold, so the page draws a part as a box; what it connects to comes from the netlist. .NET OrCAD PCB II netlist: parts [reference, footprint, value] and nets (name, part,pin ...) .BOM the bill of materials: item, quantity, references, part A folder with nothing readable is dropped. The archive is only copied from, never changed. ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder that archive_store.py view lays out at the start of run_all.sh and empties at the end (empty or missing between runs). ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026).

- **Reads:** every file under ARCHIVE_DIR (and inside its ZIPs); tools/pipeline/orcad_template.html
- **Writes:** ROOT/Engineering/ORCAD/<project>/ (the files and orcad.json), ROOT/Engineering/ORCAD/orcad_index.json and index.html (the live drawing page)
- **Status:** active (run_all.sh)
- **Rerun:** rebuilds from scratch: ROOT/Engineering/ORCAD/ is deleted and written again
- **Needs:** standard library only; unzip (for imploded ZIP members)
- **Related:** tools/pipeline/import_cam.py, tools/pipeline/orcad_template.html, tools/pipeline/archive_store.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/import_orcad.py --help
python3 tools/pipeline/import_orcad.py WBSps.env 2026 --dry-run   # projects and files found, nothing written
python3 tools/pipeline/import_orcad.py WBSps.env 2026             # rebuild Engineering/ORCAD
```

Tutorial:

1. Make sure WBSps.env holds the archive (archive_store.py view, as run_all.sh does).
2. --dry-run counts the OrCAD files and the project folders they group into.
3. Run it; the last line counts projects, sheets, nets and BOM lines. Open 2026/Engineering/ORCAD/index.html and
   check a schematic draws with its parts and labels.

Source: [pipeline/import_orcad.py](pipeline/import_orcad.py)

</details>

<details id="t-tools-pipeline-ingest-json-py"><summary><code>pipeline/ingest_json.py</code> — Keep every JSON record about an archive file in one place, in the order things happened to that file.</summary>

Each record goes into the database as a blob (JSON as UTF-8), tagged with the file it is about (`target`: its path inside WBSps.env, or its own path for files outside it), a sequence number and a stage: seq 10 archive.catalog the record from dataset_catalog.json (the original archive scan) seq 20 archive.meta <file>.meta.json sidecar seq 30 archive.exif <file>.exif.json sidecar (image size, camera EXIF) seq 40 archive.ocr <file>.ocr.json sidecar (earlier OCR) seq 50 inventory the matching row(s) of manual_inventory.json (by job or module number) seq 60 pipeline.read PDF/image read for the timeline (pages, text layer, PDF creation date) seq 70 pipeline.text one blob per page: the text layer or the EasyOCR result seq 80 pipeline.dates the dates found in the file seq 90 pipeline.sorted where the file was filed in 2026/, its year and how it was decided Paths written when the archive was called WBSps.ca (PROJECT_DIR/WBSps.ca/...) are made archive-relative too. One file's history: SELECT seq, stage, json(data) FROM file_history WHERE target = '...'; DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder archive_store.py view lays out during run_all.sh (empty or missing between runs, so run it inside a run). PROJECT_DIR is the WBSps.ca repo root (run_all.sh passes the parent of 2026/), where the two catalogue files sit.

- **Reads:** DB tables files, documents, pages, dates; ARCHIVE_DIR's *.meta.json, *.exif.json, *.ocr.json sidecars; PROJECT_DIR/dataset_catalog.json and PROJECT_DIR/manual_inventory.json
- **Writes:** DB table blobs and view file_history (dropped and made again)
- **Status:** active (run_all.sh)
- **Rerun:** safe: the blobs table is rebuilt from scratch every run
- **Needs:** standard library only
- **Related:** tools/pipeline/build.py, tools/pipeline/archive_store.py, tools/pipeline/find_dates.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/ingest_json.py --help
python3 tools/pipeline/ingest_json.py tools/pipeline/wbs_timeline.db WBSps.env .   # rebuild blobs / file_history
```

Tutorial:

1. Run it after build.py and archive_store.py settle (run_all.sh does), so the files table is current.
2. Read the counts per stage it prints; a stage at 0 means its source is missing (e.g. WBSps.env empty).
3. Look a file up with the SELECT above in sqlite3.

Source: [pipeline/ingest_json.py](pipeline/ingest_json.py)

</details>

<details id="t-tools-pipeline-make-ad-timeline-py"><summary><code>pipeline/make_ad_timeline.py</code> — Show Ward-Beck's ads, brochures and press as one timeline of pictures, oldest first.</summary>

Walks ROOT/ADVERTISEMENTS for pictures (.jpg .jpeg .png; folders starting with . or _ are skipped). A year comes from the file name ("1974 - ...", written by build.py) or, for the 19xx files, from ad_dates.json, which also gives headlines and the reason for each estimate (addresses, phone numbers, events in the copy). A loose ad is one entry; a brochure, a magazine issue (PRESS) or a folder of photos (NAB photos) is one entry with its pages. Each picture gets a 560 px JPEG preview (4 processes, made again only when older than its picture), its first quoted note line as text, and the page alternates entries left and right by year under decade headings, with kind filters. Clicking a picture opens it at full size with previous / next and a ribbon of every page. Years are shown as YYYY|n. ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026); the page links climb one level (../viewer.html, ../_previews/), so ADVERTISEMENTS/ must sit directly in ROOT. On the published site the ads have moved to the ADVERTISEMENTS repo (Github.WardBeckSystems/ADVERTISEMENTS, 2026-12-06) and the repo root has no ADVERTISEMENTS/ folder, so this page is built from 2026/ only.

- **Reads:** ROOT/ADVERTISEMENTS/** pictures and their .md notes; tools/pipeline/ad_dates.json and ad_timeline_template.html
- **Writes:** ROOT/ADVERTISEMENTS/index.html; ROOT/_previews/ADVERTISEMENTS/**.jpg (previews, only when stale)
- **Status:** active (run_all.sh)
- **Rerun:** safe: the page is rewritten, previews are kept unless their picture is newer
- **Needs:** Pillow (for the previews; a failed preview is reported and skipped)
- **Related:** tools/pipeline/ad_dates.json, tools/pipeline/ad_timeline_template.html, tools/pipeline/build.py, tools/pipeline/folder_index.py (leaves this page alone), tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_ad_timeline.py --help
python3 tools/pipeline/make_ad_timeline.py 2026 --dry-run   # entries and pictures counted, nothing written
python3 tools/pipeline/make_ad_timeline.py 2026             # previews + ADVERTISEMENTS/index.html
```

Tutorial:

1. To date or retitle a 19xx picture, add or change its entry in tools/pipeline/ad_dates.json ("files": the end
   of the file name, lower case; "groups": a folder) with year, est, title and why.
2. --dry-run shows the counts; run it for real and open 2026/ADVERTISEMENTS/index.html.
3. Check the new entry sits in the right year, dashed if estimated, with its reason under it.

Source: [pipeline/make_ad_timeline.py](pipeline/make_ad_timeline.py)

</details>

<details id="t-tools-pipeline-make-binders-py"><summary><code>pipeline/make_binders.py</code> — Put every Ward-Beck job binder photographed on the shelf into the project list, named from its spine.</summary>

The spine photos sit in WBSps.env/Binder Spines, each named from its spine: "860401 - RNZ WELLINGTON - R1400 RADIO CONSOLE (02).jpg". For each job number on a spine (a spine can name two: "890220 & 890221"): jobs the job gets the spine's words as its name (the customer and what was built: what Ward-Beck called it), and its year from the job number (86xxxx -> 1986) when it has none; a job not yet known is added, so it is on the timeline, in the index and has its wiki page. files the photos are copied into the job's folder under Consoles/<decade>/ (an existing folder for that job number is used), named "<year> - <job> - Binder spine - <words> (n).jpg", each with a note, as files of that job. models the console or system the spine names (R1000, MicroCOM II, MiniCOM, Renaissance ...) is linked to the job when the archive has it as a model. Spines that could not be read ("Unreadable spine", the logo close-up) are filed under Consoles/Binder spines. DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder archive_store.py view lays out during run_all.sh (empty or missing between runs). ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026), where Consoles/ is built.

- **Reads:** ARCHIVE_DIR/Binder Spines/*.jpg|png; DB tables jobs, modules, files
- **Writes:** ROOT/Consoles/<decade>/<job folder>/<photo> and <photo>.md (only when missing); DB tables files, jobs, job_modules (rows added or replaced)
- **Status:** active (run_all.sh, right after build.py, which rebuilds the jobs and files tables)
- **Rerun:** once per build.py run. Photos and notes already filed are kept, but each run adds the spine photos to the jobs' file counts again, so running it twice without build.py in between counts them twice
- **Needs:** standard library only
- **Related:** tools/pipeline/build.py, tools/pipeline/make_wiki.py, tools/pipeline/make_timeline.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_binders.py --help
python3 tools/pipeline/make_binders.py WBSps.env 2026 tools/pipeline/wbs_timeline.db --dry-run   # counts only
python3 tools/pipeline/make_binders.py WBSps.env 2026 tools/pipeline/wbs_timeline.db             # file + record
```

Tutorial:

1. Name a new spine photo after its spine (job number(s) - words (n)) and drop it in WBSps.env/Binder Spines.
2. Run it after build.py (run_all.sh does). --dry-run counts what it would file and add; nothing is written and
   the database changes are rolled back.
3. Check the job's wiki page (PAGES/Job-<job>.md, after make_wiki.py) shows the spine's name and the photo.

Source: [pipeline/make_binders.py](pipeline/make_binders.py)

</details>

<details id="t-tools-pipeline-make-bom-py"><summary><code>pipeline/make_bom.py</code> — Turn the parts lists (bills of materials) found in the archive's documents into one table of components.</summary>

A parts list is any page whose text has a "Parts List" / "PARTS LIST" / "Reference Designator" header followed by at least three rows like C7 Capacitor 22/25 Phillips 03016229 (designator, part, value, maker, maker's number). Each list is tied to its board number (SA14-325 -> 14-325) and, through the filed files carrying that board number (e.g. Modules/UNSORTED/M921/... 14-325.pcb), to the device it belongs to; failing that, to a model number in the document's path. Copies of the same list keep each component once per board. The scanned lists read again with word positions (table bom_ocr, from bom_ocr.py) are merged in after, the text lists winning where both have a designator. DB is the timeline database (tools/pipeline/wbs_timeline.db). OUT_DIR is the folder whose data/ gets bom.csv: run_all.sh passes tools/pipeline itself (data/ there is a link into 2026/timelines/data). The device match reads the files table's 2026 paths (Modules/, Products/, Consoles/).

- **Reads:** DB tables pages, documents, files, bom_ocr
- **Writes:** DB table bom (dropped and made again); OUT_DIR/data/bom.csv
- **Status:** active (run_all.sh, after bom_ocr.py)
- **Rerun:** safe: the table and the CSV are rebuilt from scratch
- **Needs:** standard library only
- **Related:** tools/pipeline/bom_ocr.py, tools/pipeline/make_wiki.py, tools/pipeline/make_contents.py, tools/pipeline/make_registers.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_bom.py --help
python3 tools/pipeline/make_bom.py tools/pipeline/wbs_timeline.db tools/pipeline   # bom table + data/bom.csv
```

Tutorial:

1. Run after OCR and bom_ocr.py (run_all.sh does).
2. Read the last line: lists, component rows, boards, devices. A sharp drop means the OCR text changed.
3. Open tools/pipeline/data/bom.csv, or a device's wiki page (make_wiki.py lists its parts).

Source: [pipeline/make_bom.py](pipeline/make_bom.py)

</details>

<details id="t-tools-pipeline-make-consoles-py"><summary><code>pipeline/make_consoles.py</code> — Console lives: carry a console's story on after it is re-homed, into the hands of the users who keep it running.</summary>

Two sources. console_lives.json holds what the archivist knows (WILMA ...): each console's model, owner, note, modules, archive folders, name matches and its life as dated events; its files are the Members folders it names plus every archive file whose path matches. Then every archive folder PUBLIC/Members/<owner>/ not already claimed is a user console: one owner per folder, the models from the file names, a "re-homed" event dated by the earliest photo's EXIF year (from the .exif.json sidecars), and an event for each sub-folder with a year in its name ("Take down - May 9 - 2003", "The move ..."). Each file is paired with its filed copy in 2026 where there is one. DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder archive_store.py view lays out during run_all.sh (empty or missing between runs: then only console_lives.json counts).

- **Reads:** tools/pipeline/console_lives.json; ARCHIVE_DIR/PUBLIC/Members/** (names and .exif.json sidecars); DB table files
- **Writes:** DB tables consoles(name, model, owner, kind, note, modules, folders, files) and console_life(name, seq, year, what, place, source) (both dropped and made again)
- **Status:** active (run_all.sh); make_wiki.py and make_timeline.py read the tables
- **Rerun:** safe: both tables are rebuilt from scratch
- **Needs:** standard library only
- **Related:** tools/pipeline/console_lives.json, tools/pipeline/make_wiki.py, tools/pipeline/make_timeline.py, tools/pipeline/make_dates_infer.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_consoles.py --help
python3 tools/pipeline/make_consoles.py tools/pipeline/wbs_timeline.db WBSps.env   # rebuild consoles, console_life
```

Tutorial:

1. To tell a console's story, add or edit its entry in tools/pipeline/console_lives.json (name, model, owner,
   folders, match, life: [{year, what, where, source}]).
2. Run it inside a run_all.sh run (WBSps.env laid out); read the count of console lives and events.
3. After make_wiki.py and make_timeline.py, check the console's page and its lifeline on the timeline.

Source: [pipeline/make_consoles.py](pipeline/make_consoles.py)

</details>

<details id="t-tools-pipeline-make-contents-py"><summary><code>pipeline/make_contents.py</code> — Say what each archive file holds, in the order it holds it: a "Contents (JSON)" block at the end of every note.</summary>

For every filed file with a note (<file>.md beside it, or <M>/OCR/<file>.md in a module folder: tools/module_layout.py note_for; written by build.py), the block lists, page by page in the order of the document (on a sheet, top to bottom and left to right, the way it reads): title_block the drawing's title block (number, title, date, drawn / checked ...) sections the manual's headings on that page (make_sections.py) modules the model numbers named there (make_mentions.py), with their boxes on a sheet (hot_boxes, hotspots.py) parts the parts-list lines read there (bom_ocr.py) dates the dates found there (up to 8 per page) connections inputs / outputs / power / control named there (make_io.py) text on a sheet, its words in reading order (the training set's word boxes) and, for a traced drawing, "drawing": the vector line drawing itself (trace_drawings.py): its sheet (viewBox in pixels of the upright sheet, turn, size letter), the traced ink outlines as SVG path data per layer (line, text, tb), the centre lines (cl-line, cl-text, cl-tb), the blocks of a functional diagram and the words typed in. The overlay _traces/<sha16>.svg is the same drawing, ready to show. The device pages (PAGES/<code>.md) get one too: the device's connections (its RTO-144 sheet or Engineering/IO), what it is made of (reg_used), what it is part of (job_modules) and its documents in the archive's order, each in brief. An existing block is replaced; the rest of the note is left alone. DB is the timeline database (tools/pipeline/wbs_timeline.db). ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026): the files table's dest paths are relative to it.

- **Reads:** DB tables title_blocks, sections, mentions, dates, documents, bom_ocr, io_ports, hot_boxes, files, reg_used, job_modules, modules; ROOT/_traces/*.svg; ROOT/extractors/training/drawings.json; ROOT/Engineering/RTO-144/<code>/<code>.rto144.json and ROOT/Engineering/IO/*.io.json
- **Writes:** the notes (.md) of every filed file and ROOT/PAGES/<code>.md, in place (their Contents block only)
- **Status:** active (run_all.sh, after build.py, trace_drawings.py and make_wiki.py, before make_html.py)
- **Rerun:** safe and idempotent: the block is replaced each run
- **Needs:** standard library only; tools/module_layout.py
- **Related:** tools/pipeline/make_html.py, tools/pipeline/trace_drawings.py, tools/pipeline/make_mentions.py, tools/pipeline/make_io.py, tools/module_layout.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_contents.py --help
python3 tools/pipeline/make_contents.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # notes it would update
python3 tools/pipeline/make_contents.py tools/pipeline/wbs_timeline.db 2026             # write the blocks
```

Tutorial:

1. Run it after the tables it reads are filled (run_all.sh order) and before make_html.py, which folds the block
   away on the page.
2. --dry-run counts the file notes and device pages it would update (it still reads every trace).
3. Open a drawing's note: the "## Contents (JSON)" block at its end should list its title block and modules.

Source: [pipeline/make_contents.py](pipeline/make_contents.py)

</details>

<details id="t-tools-pipeline-make-curve-notes-py"><summary><code>pipeline/make_curve_notes.py</code> — Explain each traced drawing's vectors in a machine-readable sidecar beside the drawing, and in brief in its note.</summary>

For every trace listed in _catalog/traces/xx.json (the SVG _traces/<sha16>.svg, from trace_drawings.py), beside each filed copy of the drawing it writes "<name> (traced).json" (a PDF page: "<name> p3 (traced).json"): sheet number, title, type, size letter A-D (B when unknown, as the CAD files), mm per pixel, sheet in mm bbox the ink's extent outlines the traced ink outlines per layer (line, text, tb): rings, straight vs curved (Q) segments, lengths centre_lines the centre-line paths per layer, straight vs curved segments, horizontal / vertical / diagonal runs circles fitted circles and arcs (symbols, holes, pins): centre, radius, span; from centre lines and outlines boxes closed boxes (a functional diagram's blocks, rectangles ringed by ink) with the words inside dots filled dots (an electrical drawing's junctions) and the wires that meet there text OCR word lines (<text class="ocr">) with their boxes; title_block its region and words; scale nets electrical drawings (01 functional, 02 schematic, 09 wiring): a first pass at connectivity: the straight horizontal / vertical wire runs joined where they meet (crossings without a dot are kept apart), each group's length, ends and the words its ends touch and the section "## Vectors (traced)" of the drawing's note (<file>.md; in a module folder <M>/OCR/<file>.md), put before "## Full text" (refresh_notes.py rewrites from there) or "## Contents (JSON)"; the rest of the note is left alone. Positions are millimetres in the CAD files' frame (x right, y up from the sheet's lower-left corner), to 0.1 mm. Drawings and PDF pages in the training set (extractors/training/drawings.json, pages.json) with no trace are traced first by running trace_drawings.py (--only per file when ten or fewer, else one run over everything); drawings in the tree that are not in the training set are only counted (make_training.py takes them in). Sidecars are written in parallel (TRACE_JOBS processes, default 6). DB is the timeline database (tools/pipeline/wbs_timeline.db). ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026): the trace keys and dest paths are relative to it.

- **Reads:** ROOT/_catalog/traces/*.json, ROOT/_traces/*.svg, ROOT/extractors/training/drawings.json and pages.json; DB tables traces, trace_pages, files
- **Writes:** "<name> (traced).json" beside each traced drawing under ROOT; the drawings' notes (their Vectors section); through trace_drawings.py: new traces
- **Status:** active (run_all.sh, with the OCR venv's python)
- **Rerun:** incremental: a sidecar newer than its trace and of this VERSION is kept (--force writes all again); notes are rewritten only when their section changes
- **Needs:** numpy; trace_drawings.py's own needs when something is left to trace (use the OCR venv: 2026/extractors/ocr_tool/venv-gpu/bin/python, as run_all.sh does)
- **Related:** tools/pipeline/trace_drawings.py, tools/pipeline/make_training.py, tools/pipeline/refresh_notes.py, tools/pipeline/make_contents.py, tools/module_layout.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_curve_notes.py --help
2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/make_curve_notes.py tools/pipeline/wbs_timeline.db 2026
... make_curve_notes.py DB 2026 --only "M751"     # only drawings whose path holds M751
... make_curve_notes.py DB 2026 --no-trace        # do not start trace_drawings.py, only count what is untraced
... make_curve_notes.py DB 2026 --force           # write every sidecar again
```

Tutorial:

1. Run trace_drawings.py first (run_all.sh does); this then traces only what is still missing.
2. Try one drawing with --only <part of its path> and look at its "(traced).json" and its note's Vectors section.
3. After changing what a sidecar holds, bump VERSION in this file so every sidecar is written again.
4. Read the last line: traces explained, failures, sidecars, notes updated, seconds.

Source: [pipeline/make_curve_notes.py](pipeline/make_curve_notes.py)

</details>

<details id="t-tools-pipeline-make-dates-infer-py"><summary><code>pipeline/make_dates_infer.py</code> — Give a year to the models, projects and console folders the build left undated, traced through everything linked.</summary>

Models with no year, or a year only borrowed from a sibling ("family"), are dated from evidence; the strongest kind that applies wins, and every trace is kept in modules.all_years and year_detail: archivist console_lives.json "models": overrides everything (certain) title block date a drawing filed with the model has a dated title block (high) price list the model is on a dated price list: on sale by then (medium) used in job a dated console / job lists it or names it in its drawings: in use by (low (in use by)) named in document a dated document (its own year, not borrowed) names it (low (named by)) file dates a dated folder, an Office file's creation date, a photo's EXIF year (low (existed by)) similar models the boards / sub-assemblies it shares with dated models, its dated neighbours in the numbering (M750 ... M752), the series its manual names, the working years of who drew it (estimate) Dated evidence all says "it existed by then", so the earliest of it is taken; an estimate is never later than a known "existed by" year. Projects without a job number get a year from their name, a job number in it, their models or their own files. Console folders with no job number (Consoles/_undated/) get a year written to data/inferred_years.json, which build.py reads on the next run to file them by decade. Years are kept to 1966 ... 2026: Ward-Beck opened in 1967, and R. Beck's first transformer drawings are dated December 1966. DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is optional and defaults to WBSps.ca/WBSps.env (three folders up from this file, then WBSps.env), the drop folder archive_store.py view lays out during run_all.sh; when it is empty the Office and EXIF dates simply are not found.

- **Reads:** DB tables modules, files, title_blocks, prices, jobs, job_modules, mentions, documents, pages, projects, people; tools/pipeline/console_lives.json; ARCHIVE_DIR's Office files and .exif.json sidecars
- **Writes:** DB tables modules (year, year_source, year_detail, confidence, all_years) and projects (year_from, year_to, years_from); tools/pipeline/data/inferred_years.json (console_folders, merged with earlier runs)
- **Status:** active (run_all.sh, after make_registers.py)
- **Rerun:** safe: it only fills years that are missing or borrowed; inferred_years.json keeps what earlier runs found
- **Needs:** standard library only
- **Related:** tools/pipeline/build.py (reads inferred_years.json), tools/pipeline/console_lives.json, tools/pipeline/make_consoles.py, tools/pipeline/make_timeline.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_dates_infer.py --help
python3 tools/pipeline/make_dates_infer.py tools/pipeline/wbs_timeline.db             # ARCHIVE_DIR: WBSps.env
python3 tools/pipeline/make_dates_infer.py tools/pipeline/wbs_timeline.db WBSps.env
```

Tutorial:

1. Run it after the tables it reads are filled (run_all.sh order: after make_bom.py and make_registers.py).
2. Read its lines: models dated by each kind of evidence and how many are still undated, projects dated, console
   folders dated.
3. A wrong year: give the archivist's answer in console_lives.json "models" ({code: {year, note}}) and run again.

Source: [pipeline/make_dates_infer.py](pipeline/make_dates_infer.py)

</details>

<details id="t-tools-pipeline-make-drive-links-py"><summary><code>pipeline/make_drive_links.py</code> — Find the Google Drive copy of every archive file, so the site can show a file from Drive when it is not on the site.</summary>

The Drive listing (data/drive_listing.csv, the "files" tab of the sheet drive/drive_listing.gs writes in Google Apps Script: path, name, id, resource_key, size, md5, mime, modified) is matched to every file in the archive, strongest first: the MD5 of the archive file (byte for byte; computed once and cached in table file_md5 by size and mtime), then the same folder path and name (the Drive folder may sit at the archive root or a level inside it), then the same name and size when only one Drive file has them. The Drive's PUBLIC/ folder is shared with anyone who has the link, so those copies show for every visitor; a file with a public and a private copy uses the public one. The map is keyed by the filed 2026 path and by "../WBSps.env/<archive path>", and also split into 256 small slices (FNV-1a of the key, low byte, as drive_lookup.js computes it) so a page fetches only the slice it needs, when an image needs it. DB is the timeline database (tools/pipeline/wbs_timeline.db). ARCHIVE_DIR is WBSps.ca/WBSps.env, the drop folder archive_store.py view lays out during run_all.sh (empty or missing between runs). ROOT is the archive working tree that gets _catalog/: by default WBSps.ca/2026 (tools/pipeline/../../2026, the same root run_all.sh uses). Until 2026-12-06 it was the folder above this script's own (2026/timelines/..); after the move to tools/pipeline that would have been tools/, so --root now names it.

- **Reads:** tools/pipeline/data/drive_listing.csv; every file under ARCHIVE_DIR (hashed); DB tables files, file_md5
- **Writes:** DB tables file_md5 (cache, added to) and drive_links (dropped and made again); ROOT/_catalog/drive.js (window.DRIVE = {...}), ROOT/_catalog/drive/xx.json (the 256 slices, the folder emptied first) and ROOT/_catalog/drive_lookup.js (a copy of tools/pipeline/drive_lookup.js)
- **Status:** active (run_all.sh, when data/drive_listing.csv exists)
- **Rerun:** safe: the table and the files are rebuilt; only new or changed archive files are hashed again
- **Needs:** standard library only; a fresh drive_listing.csv downloaded by hand from the Apps Script sheet
- **Related:** tools/pipeline/drive_lookup.js, tools/pipeline/drive/drive_listing.gs, tools/make_module_readmes.py, tools/pipeline/trace_drawings.py (same 256-slice hash), tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_drive_links.py --help
python3 tools/pipeline/make_drive_links.py tools/pipeline/wbs_timeline.db WBSps.env             # ROOT: 2026
python3 tools/pipeline/make_drive_links.py tools/pipeline/wbs_timeline.db WBSps.env --root 2026
```

Tutorial:

1. In Google Apps Script run drive/drive_listing.gs over the archive's Drive folder; download its "files" tab
   as CSV to tools/pipeline/data/drive_listing.csv.
2. Run it inside a run_all.sh run (WBSps.env laid out). The first run hashes every file (it prints every 500).
3. Read the last line: how many matched, by MD5 / path / name and size, how many public.
4. Open a picture that is not on the website in viewer.html: it should load from Drive.

Source: [pipeline/make_drive_links.py](pipeline/make_drive_links.py)

</details>

<details id="t-tools-pipeline-make-everything-py"><summary><code>pipeline/make_everything.py</code> — An archive-wide finder: one page listing every distinct file in the archive, whether or not it was filed in 2026/.</summary>

Walks the archive (sidecars and Thumbs.db left out), hashes each file (SHA-256; files over 400 MB are keyed by path) and keeps each distinct file once. Each row: name, folder, type, size, the original save date (file_mtimes), a snippet of its recovered text (text layer, OCR, title-block OCR, or the text of its converted PNG), the model codes and years found in its name and text, the manual sections it holds (make_sections.py), and links to its 2026 copy (via viewer.html; or its home from archive_store.py) and to the original. The page itself is a fixed template that loads the data file. DB is the timeline database (tools/pipeline/wbs_timeline.db). ROOT is the archive working tree, WBSps.ca/2026 (run_all.sh: tools/pipeline/../../2026). The archive read is the folder WBSps.env beside ROOT (WBSps.ca/WBSps.env), the drop folder archive_store.py view lays out during run_all.sh: run between runs, it finds nothing.

- **Reads:** every file under ARCHIVE (hashed); DB tables documents, pages, tb_ocr, converted, sections, files, originals, file_mtimes (opened read-only); tools/pipeline/everything_template.html
- **Writes:** ROOT/_catalog/everything.js (window.EVERYTHING = [...]) and ROOT/everything.html
- **Status:** active (run_all.sh)
- **Rerun:** safe: both files are rewritten every run; the database is not changed
- **Needs:** standard library only
- **Related:** tools/pipeline/everything_template.html, tools/pipeline/archive_store.py, tools/pipeline/make_sections.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_everything.py --help
python3 tools/pipeline/make_everything.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # count, nothing written
python3 tools/pipeline/make_everything.py tools/pipeline/wbs_timeline.db 2026             # write the finder
```

Tutorial:

1. Run it inside a run_all.sh run, after the OCR and archive_store.py (WBSps.env laid out).
2. Read the counts: distinct files, how many with text, how many filed in 2026. 0 files means WBSps.env is empty.
3. Open 2026/everything.html and search for a model number.

Source: [pipeline/make_everything.py](pipeline/make_everything.py)

</details>

<details id="t-tools-pipeline-make-html-py"><summary><code>pipeline/make_html.py</code> — Render the Markdown wiki to HTML pages styled as typed binder sheets, so the archive reads in any browser.</summary>

Every PAGES/*.md (and Home.md, PARTS.md, STATUS.md, FILE-TYPES.md) becomes an .html beside it: typed paper with a letter 3-hole punch, never a dark skin. Links to other wiki pages go to their .html, links to files open in viewer.html, links to folders go to the matching model / job / project page. A module / product / model / job / project page gets a grid of thumbnails of the pictures it lists (each picture once, by SHA-256; non-web formats from _previews/), its module's own front panel SVG, pictures turned upright (make_rotation.py), and is also written as index.html into its own folder (only its own: M466's folder keeps M466's page) with the folder's kind folders listed. The page scripts (wbs_reels.js, wbs_scan.js, wbs_live_panel.js, wbs_drawings.js, wbs_panel.js with the simulator's panel layouts) are copied into _catalog/ first.

- **Reads:** ROOT_2026 (WBSps.ca/2026, the archive working tree: Home.md, PAGES/*.md, the folders they link; Modules/<CAT>/<M> are links to the module clones), ROOT_2026/_previews/manifest.json, ROOT_2026/_catalog/rotation.js, tools/pipeline/wbs_timeline.db (files: SHA-256), data/banned.json, simulator_template.html and the page scripts here
- **Writes:** <page>.html beside every wiki .md; index.html in each device / job folder; ROOT_2026/_catalog/wbs_reels.js, wbs_scan.js, wbs_live_panel.js, wbs_drawings.js, wbs_panel.js (all overwritten)
- **Status:** active (run_all.sh, after make_contents.py); library (tools/internal_parts.py imports render())
- **Rerun:** safe; every page is written again from its Markdown
- **Needs:** python markdown package (the user's install: run with python3, not python3 -I)
- **Related:** tools/pipeline/make_wiki.py, tools/pipeline/make_contents.py, tools/pipeline/make_rotation.py, tools/pipeline/folder_index.py, tools/internal_parts.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_html.py --help
python3 tools/pipeline/make_html.py --dry-run        # count the pages it would write, nothing written
python3 tools/pipeline/make_html.py [ROOT_2026]      # render every page (default ROOT_2026: WBSps.ca/2026)
from make_html import configure, render; configure(root); render(md_path, out_path)   # as a library
```

Tutorial:

1. Run after make_wiki.py and make_contents.py have written the Markdown (run_all.sh does).
2. Read the line printed: pages written and folder index.html pages.
3. Open ROOT_2026/Home.html and a device page: typed paper, thumbnails, the front panel, links into viewer.html.
4. Change the look in CSS below (keep the paper sheet and the 1.25 / 5.5 / 9.75 in punch holes); never edit the
   .html pages by hand, run this again.
5. Importers: call configure(root) before render(). Setting sys.argv[1] to the root before the import (what
   tools/internal_parts.py does) still works: that path is remembered at import.

Source: [pipeline/make_html.py](pipeline/make_html.py)

</details>

<details id="t-tools-pipeline-make-io-py"><summary><code>pipeline/make_io.py</code> — Read every device's inputs, outputs, power and control from its own documents, for devices without an RTO-144 sheet.</summary>

Ward-Beck's manuals and connector-layout sheets name every pin's signal ("600 OHM INPUT", "AUX 'A' DIRECT OUT +", "+24V", "SOLO TALLY OUTPUT", "AUDIO COMMON"). Ports: on the pages about connections (connector, pin, terminal, edge, wiring, layout …) every short label-like line is sorted by its words into power, ground, input, output or control; a balanced pair ("… OUTPUT +" and "… OUTPUT -") is one port; supply rails are also read from prose ("±24 Volts DC"). Pins: every contact a page gives a number and a signal, with how sure the reading is: high (the RTO-144 sheet, or a connector-layout page listing "pin signal"), medium (the rows of a rear-view drawing fitted by word positions, or a sentence of the manual), low (a P2-7 / J1-3 call-out on a schematic), variant (none of its own: a variant's pins, drawn faded). A pin no page names is not listed.

- **Reads:** DB tables modules, files, documents, pages, pages_spell (ocr_spell.py), training_boxes (make_training.py); ROOT_2026/Engineering/RTO-144/<code>/<code>.rto144.json (ROOT_2026 = WBSps.ca/2026, the archive working tree)
- **Writes:** DB tables io_ports and io_pins (dropped and rebuilt); ROOT_2026/Engineering/IO/<CODE>.io.json (RTO-144 sheet shape, derived: true) and <CODE>.pins.json; the old *.io.json / *.pins.json there are removed first
- **Status:** active (run_all.sh, after import_cam.py; make_wiki.py draws the results with wbs_spice.js and wbs_pinout.py)
- **Rerun:** safe; tables and files are rebuilt from the documents each time
- **Needs:** standard library only
- **Related:** tools/pipeline/wbs_pinout.py, tools/pipeline/make_wiki.py, tools/pipeline/make_contents.py, tools/pipeline/ocr_spell.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_io.py --help
python3 -I tools/pipeline/make_io.py [DB_PATH] [ROOT_2026]    # rebuild Engineering/IO and the two tables
(no --dry-run: reading and writing are interleaved; run it on a copy of the database to try a change)
```

Tutorial:

1. Run after OCR, ocr_spell.py and make_training.py --detect (the rear-view word boxes), as run_all.sh does.
2. Read the two lines: devices that name connections (ports), and devices with pins of their own / from a variant.
3. Check one device: Engineering/IO/<CODE>.pins.json lists each pin with the file, page and quote it came from.
4. A wrong pin is a wrong reading; fix the OCR or the vocabulary here (VOCAB, OCR_FIX), never the JSON by hand.
5. Then make_wiki.py and make_html.py draw the connections on the device pages.

Source: [pipeline/make_io.py](pipeline/make_io.py)

</details>

<details id="t-tools-pipeline-make-mentions-py"><summary><code>pipeline/make_mentions.py</code> — Find modules named inside other files, so device pages can say "shown in other drawings" and consoles know their modules.</summary>

Reads the text of every page (OCR, text layers, Word text) and looks for module numbers (M460A, RM 520, M4O6 read as M406). A number that is a known module and is not the folder the file is filed in becomes a mention. When the file belongs to a job or a console, the job is taken to use that module: a `connected` row, also added to job_modules. hotspots.py imports CODE and canon() from here, so they stay at the top level.

- **Reads:** DB tables modules, files, pages, documents, job_modules
- **Writes:** DB tables mentions(sha256, page, code, owner) and connected(job, code, dest, page), both dropped and rebuilt; new rows in job_modules (INSERT OR IGNORE, never removed)
- **Status:** active (run_all.sh, after make_sections.py); library (hotspots.py imports CODE, canon)
- **Rerun:** safe; mentions and connected are rebuilt from scratch, job_modules only grows
- **Needs:** standard library only
- **Related:** tools/pipeline/hotspots.py, tools/pipeline/make_wiki.py, tools/engineering/make_index.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_mentions.py --help
python3 tools/pipeline/make_mentions.py --dry-run     # count what would be written, nothing changed
python3 tools/pipeline/make_mentions.py [DB_PATH]     # rebuild the tables (DB default: tools/pipeline/wbs_timeline.db)
```

Tutorial:

1. Run it after OCR and after build.py has filed the files (run_all.sh does this for you).
2. Read the two printed lines: how many jobs/modules got linked, and how many mentions were found.
3. A wrong link (a console said to use a module it never had) comes from OCR text; fix the reading, not the table.
4. Then run make_wiki.py and make_html.py so the device pages show "shown in other drawings".

Source: [pipeline/make_mentions.py](pipeline/make_mentions.py)

</details>

<details id="t-tools-pipeline-make-packages-py"><summary><code>pipeline/make_packages.py</code> — Build one downloadable zip per model, so a visitor can take a device's documents and drawings home in one file.</summary>

For every model filed under Modules/, Products/ or Consoles/Models/ in the archive working tree, picks its manuals and documents, title-block drawings, PCB / CAD files, the RTO-144 connection sheet, the KiCad board (Engineering/PCB) when one exists, one front photo, every picked file's .md note (module files: <M>/OCR/<name>.md, tools/module_layout.py), the model's Engineering/<code>/ design folder, and a generated README.md (name, dates, prices, drawings, file index). Photo sets are left out. JPEG / PDF / zip members are stored, text is deflated. The list of what goes in (names and SHA-256) is kept in the zip comment; a zip whose list is unchanged is not rebuilt.

- **Reads:** DB tables files, modules, prices, title_blocks; ROOT_2026 (WBSps.ca/2026: Modules/<CAT>/<M> are links to the module clones in WBSps.ca/Github.WardBeckSystems), ROOT_2026/Engineering/PCB/boards.json
- **Writes:** ROOT_2026/_packages/<code>.zip (written as .zip.part, then moved into place)
- **Status:** active (run_all.sh, after make_wiki.py; make_wiki.py runs again after it to link the packages)
- **Rerun:** safe; only zips whose contents changed are rebuilt
- **Needs:** standard library only
- **Related:** tools/pipeline/make_wiki.py, tools/pipeline/make_site.py, tools/module_layout.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_packages.py --help
python3 tools/pipeline/make_packages.py --dry-run               # how many zips would be built or kept, nothing written
python3 tools/pipeline/make_packages.py [DB_PATH] [ROOT_2026]    # build the zips
```

Tutorial:

1. Run after build.py / module_extras.py have filed the files and make_wiki.py has stored modules.name.
2. Check the line "N packages built, K up to date". A model with no documents or drawings gets no zip.
3. Open one zip and read its README.md; then run make_wiki.py again so the device page links its package.
4. The zips are not published on GitHub Pages (make_site.py skips _packages/); they stay in the working tree.

Source: [pipeline/make_packages.py](pipeline/make_packages.py)

</details>

<details id="t-tools-pipeline-make-parts-py"><summary><code>pipeline/make_parts.py</code> — Turn the WBS-INVENTORY spreadsheets into one parts page, PARTS.md, and keep the source files beside it in PARTS/.</summary>

Reads the inventory download's workbooks (xlsx_read.py): the MiSys part naming convention, the shelf naming (unit + shelf + bin), the August 2015 ERP parts clean-up (V3: every part, its category, old and new description; the EuroBlock cross-reference on its second sheet) and the July 2015 inventory count form. Parts whose number names a product (M460, POD7, AMS8 …) are also grouped under that device. The whole folder is copied to OUT_ROOT/PARTS/ and its Footprints/ sub-folders are listed.

- **Reads:** INVENTORY_DIR (the WBS-INVENTORY folder of the archive, e.g. WBSps.env/Company sort 2026/WBS-INVENTORY-…): #Inventory #Part #NamingConventions.xlsx, WBS Shelf Naming.xlsx, Fixing ERP Parts - V3 - 20150828.xlsx, Inventory (Responses).xlsx, Footprints/
- **Writes:** OUT_ROOT/PARTS.md (overwritten) and OUT_ROOT/PARTS/ (the folder copied in, existing files overwritten)
- **Status:** one-off (done 2026-10-17: wrote 2026/PARTS.md and 2026/PARTS/; the site's PARTS.md has since been split and extended by tools/split_parts.py and tools/internal_parts.py)
- **Rerun:** only into the archive working tree (OUT_ROOT = WBSps.ca/2026). Never with OUT_ROOT = the WBSps.ca root: it would overwrite the site's PARTS.md and lose what split_parts.py and internal_parts.py added
- **Needs:** standard library only (xlsx_read.py here)
- **Related:** tools/pipeline/xlsx_read.py, tools/split_parts.py, tools/internal_parts.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_parts.py --help
python3 tools/pipeline/make_parts.py INVENTORY_DIR OUT_ROOT --dry-run    # parse and count, nothing written
python3 tools/pipeline/make_parts.py INVENTORY_DIR WBSps.ca/2026         # write 2026/PARTS.md and 2026/PARTS/
```

Tutorial:

1. Only when a newer WBS-INVENTORY download arrives. Lay it out (archive_store.py view) and find its folder.
2. --dry-run: it prints how many parts and devices it read; nothing changes.
3. Run it into 2026, compare 2026/PARTS.md with the site's PARTS.md, and carry new parts over by hand or through
   split_parts.py; then make_html.py renders it.

Source: [pipeline/make_parts.py](pipeline/make_parts.py)

</details>

<details id="t-tools-pipeline-make-previews-py"><summary><code>pipeline/make_previews.py</code> — Make a browser-viewable preview of every archive file a browser can't show by itself.</summary>

For each filed copy in the database: Word / WordPerfect / Excel / CorelDRAW / RTF -> PDF (LibreOffice headless, 40 files per run); PSD / TIFF / EPS / BMP -> PNG (ImageMagick, at most 2400 px); DXF -> SVG (ezdxf); Tango-PCB .pcb and Eagle .brd -> SVG plus an interactive HTML board viewer (pcb_render.py); OrCAD .dsn -> TXT (the text strings recovered from the binary). A preview newer than its source is kept, so a re-run converts only what changed. One bad file is reported and skipped.

- **Reads:** DB table files (dest); the files under ROOT_2026 (WBSps.ca/2026, the archive working tree; Modules/<CAT>/<M> are links to the module clones in WBSps.ca/Github.WardBeckSystems)
- **Writes:** ROOT_2026/_previews/<2026 path>.<pdf|png|svg|html|txt>; ROOT_2026/_previews/manifest.js (window.PREVIEWS = {"<path>": "<preview path>"}, works over file://) and manifest.json (both replaced)
- **Status:** active (run_all.sh, after refresh_notes.py)
- **Rerun:** safe; only previews older than their source are made again; the manifests are rewritten
- **Needs:** libreoffice, ImageMagick (convert), python ezdxf; pcb_render.py (here)
- **Related:** tools/pipeline/pcb_render.py, tools/pipeline/make_html.py, tools/pipeline/make_viewer.py, tools/pipeline/make_site.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_previews.py --help
python3 tools/pipeline/make_previews.py --dry-run               # count what would be converted, nothing written
python3 tools/pipeline/make_previews.py [DB_PATH] [ROOT_2026]    # convert what is new or changed
```

Tutorial:

1. Run after build.py has filed new files (run_all.sh does). A first run over the whole archive takes hours
   (LibreOffice); later runs only convert what changed.
2. Read the per-extension lines: "N previews, M failed". A failed file prints "skip <path>: <reason>" above.
3. make_html.py uses manifest.json for thumbnails; make_site.py publishes the PCB viewers, SVG and text previews
   (not the converted scans).

Source: [pipeline/make_previews.py](pipeline/make_previews.py)

</details>

<details id="t-tools-pipeline-make-registers-py"><summary><code>pipeline/make_registers.py</code> — Build Ward-Beck's part-number registers and where each item is used, so the wiki can list a module's sub-items.</summary>

Finds part numbers of six families in file names and drawing title blocks: 60-n input, 70-n output and 80-n power transformers, A 9xxx mechanical parts, SA14-nnn / 14-nnn circuit boards and n-nnn sub-assemblies (4-126, 8-109 …). Each item gets a title (the most common clean title-block or file-name title), its earliest year, who drew it and its files. Where it is used (module <- item), strongest first: board (the item is a board in the module's parts list, bom table, weight 3), folder (its drawing is filed in the module's folder, 2), manual (the module's own documents name it; transformers only next to TRANS / XFMR / T<n> / TYPE, 1).

- **Reads:** DB tables files, title_blocks, bom, pages, documents
- **Writes:** DB tables reg_items(item, family, title, year, drawn, files) and reg_used(item, code, evidence, weight), both dropped and rebuilt
- **Status:** active (run_all.sh, after make_bom.py)
- **Rerun:** safe; both tables are rebuilt from scratch
- **Needs:** standard library only
- **Related:** tools/pipeline/make_bom.py, tools/pipeline/title_blocks.py, tools/pipeline/make_wiki.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_registers.py --help
python3 tools/pipeline/make_registers.py --dry-run     # count items per family, nothing written
python3 tools/pipeline/make_registers.py [DB_PATH]     # rebuild the registers
```

Tutorial:

1. Run after make_bom.py (the board evidence comes from the bom table) and title_blocks.py parse.
2. Read the per-family lines: items found, and how many have a known parent module.
3. Then make_wiki.py writes the Register-* pages and each module's sub-items.

Source: [pipeline/make_registers.py](pipeline/make_registers.py)

</details>

<details id="t-tools-pipeline-make-rotation-py"><summary><code>pipeline/make_rotation.py</code> — Decide which drawings are shown turned, and by how much, so scans filed on their side are seen upright.</summary>

Takes the rotation audit's clear verdicts (audit_rotation.py: "rotate 90 / 180 / 270", never "unsure") for every filed copy of a file, then lays your corrections from data/rotation_overrides.json over them ({"<2026 path>": 0 | 90 | 180 | 270}; your word wins, 0 = leave it as it is). Nothing is turned in the files themselves: the pages, the viewer and the thumbnails turn the picture when they show it.

- **Reads:** DB tables rotation_audit (if present) and files; tools/pipeline/data/rotation_overrides.json (2026/timelines/data)
- **Writes:** DB table rotation(dest, rotate, how), dropped and rebuilt; ROOT_2026/_catalog/rotation.js (window.ROTATE = {"<2026 path>": degrees counter-clockwise}); ROOT_2026 is WBSps.ca/2026 by default
- **Status:** active (run_all.sh, after audit_rotation.py)
- **Rerun:** safe; the table and rotation.js are written fresh each time
- **Needs:** standard library only
- **Related:** tools/pipeline/audit_rotation.py, tools/pipeline/make_html.py, tools/pipeline/make_training.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_rotation.py --help
python3 tools/pipeline/make_rotation.py --dry-run          # how many copies would be shown turned, nothing written
python3 tools/pipeline/make_rotation.py [DB_PATH] [--root ROOT_2026]
```

Tutorial:

1. A drawing shows sideways on the site? Add its 2026 path to data/rotation_overrides.json with the degrees
   counter-clockwise that make it upright (or 0 to stop the audit turning it).
2. Run this; the line printed says how many copies are shown turned and how many by your corrections.
3. Then run make_html.py (thumbnails) and make_site.py so the pages pick up the new rotation.js.

Source: [pipeline/make_rotation.py](pipeline/make_rotation.py)

</details>

<details id="t-tools-pipeline-make-sections-py"><summary><code>pipeline/make_sections.py</code> — Split every device manual into sections and store the boilerplate repeated across manuals once.</summary>

Sections are found by their headings in capitals (CIRCUIT DESCRIPTION, SPECIFICATIONS, INSTALLATION, OPERATION, MAINTENANCE / ALIGNMENT, PARTS LIST, WARRANTY, GENERAL DESCRIPTION …) in the text layer, OCR or Word text of each device's documents; a heading in a table of contents, a parts-table column or OCR debris is not taken. Each section's paragraphs are fingerprinted (the first 40 normalised words); a paragraph found in the manuals of SHARED_MIN (5) or more devices is boilerplate: it is stored once in shared_text, and the section keeps only what is its own.

- **Reads:** DB tables files (which device folder a file is filed in), pages, documents
- **Writes:** DB tables sections(sha256, device, kind, heading, page, text, own_text, shared_ids) and shared_text(id, kind, text, devices, docs), both dropped and rebuilt
- **Status:** active (run_all.sh, after make_viewer.py and bom_ocr.py)
- **Rerun:** safe; both tables are rebuilt from scratch
- **Needs:** standard library only
- **Related:** tools/pipeline/make_wiki.py, tools/module_specs.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_sections.py --help
python3 tools/pipeline/make_sections.py --dry-run     # count sections and boilerplate, nothing written
python3 tools/pipeline/make_sections.py [DB_PATH]     # rebuild the tables
```

Tutorial:

1. Run after OCR and filing (run_all.sh does). It reads every page of every filed document: a few minutes.
2. Read the summary: sections per kind, devices, and the share of device-specific text.
3. make_wiki.py shows the sections on each device page with the boilerplate folded away.

Source: [pipeline/make_sections.py](pipeline/make_sections.py)

</details>

<details id="t-tools-pipeline-make-sim-py"><summary><code>pipeline/make_sim.py</code> — Keep old simulator.html links working: write the retired generic simulator as a page that forwards to the device simulations.</summary>

The old page drew one generic front panel and audio model for every model in the database. It was retired on 2026-11-13 in favour of siumulation.html, whose plugins are each built from the device's own artwork, firmware and documents. The page written here sends old links on: ?m=<code> with a simulation -> siumulation.html?plugin=<id> (data/sim_links.json, made by sim_links.py); ?m=<code> without one -> PAGES/<code>.html, the device's wiki page; no ?m -> siumulation-index.html. The old generator is simulator_template.html plus this script's history.

- **Reads:** tools/pipeline/data/sim_links.json (2026/timelines/data; missing = every code goes to its wiki page)
- **Writes:** ROOT_2026/simulator.html (one file, overwritten); ROOT_2026 is the archive working tree, WBSps.ca/2026
- **Status:** active (run_all.sh, after make_packages.py)
- **Rerun:** safe; writes the same small page each time
- **Needs:** standard library only
- **Related:** tools/pipeline/sim_links.py, tools/pipeline/sim_pages.py, tools/sim_home.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_sim.py --help
python3 tools/pipeline/make_sim.py --dry-run                 # say how many devices it forwards, nothing written
python3 tools/pipeline/make_sim.py [DB_PATH] [ROOT_2026]     # write ROOT_2026/simulator.html
```

Tutorial:

1. Run sim_links.py first when simulations were added, so data/sim_links.json is current.
2. Run this; it prints how many device pages have a simulation to forward to.
3. Open ROOT_2026/simulator.html?m=POD33 in a browser: it should land on the POD33 simulation.

Source: [pipeline/make_sim.py](pipeline/make_sim.py)

</details>

<details id="t-tools-pipeline-make-site-py"><summary><code>pipeline/make_site.py</code> — Build site/, the local public copy of the archive's pages: the pages and their meta links, no scans, nothing private.</summary>

Walks the archive working tree and copies what a website may show: the index binder, wiki (HTML + Markdown), timeline, search, Everything finder, viewer, simulator, folder index pages, every file's .md note (its meta links), hover links, the PCB viewers, the device simulations, and the drawings this pipeline makes itself (Engineering/ KiCad projects, symbols, SVG/PNG renders, the RTO-144 pinout PDFs; Gerbers, drill tapes and pen plots, drawn live by cam.js). Left out: archive scans, photos and PDFs, thumbnails, packages, the database, scripts, Engineering/Scans, _private/, _inbox/, _sidecars/, e-mails (.eml/.msg), the upload notes, files over 90 MB, and every file on the ban list (data/banned.json, by SHA-256: every filed copy) or filed from a private original. Every text file is scrubbed: no logins / passwords, no e-mail addresses at all (2026-10-22). Notes keep a pointer instead of their traced line drawing; traced drawings go once each to _traces/<tag>.svg.gz. YOU_TUBE pages are copied with their pictures shown from the Drive. A wiki page that is a redirect at the site root (PAGES/<module>) stays a redirect. site/ is a git checkout of the same GitHub remote as WBSps.ca with ANOTHER history: a local build mirror only. NEVER push site/. The published site is WBSps.ca main (GitHub Pages serves the repo root).

- **Reads:** ROOT_2026 (WBSps.ca/2026, the archive working tree); tools/pipeline/wbs_timeline.db (files, originals); data/banned.json; ROOT_2026/_catalog/drive/*.json; the YOU_TUBE repo (wbs_home.repo_dir) and the root PAGES/ (redirect stubs)
- **Writes:** SITE_DIR (default WBSps.ca/site): everything in it except .git, CNAME and README.md is deleted first, then written again; README.md (pointing to the hosted site) and .nojekyll are rewritten
- **Status:** active (run_all.sh, after page_chrome.py and relink_media.py); library (tools/scrub_tracked.py and tools/make_advertisements_repo.py import is_banned, PRIVATE_SRC, TEXT, scrub)
- **Rerun:** safe; site/ is rebuilt from scratch each time (its .git is kept). Takes minutes
- **Needs:** standard library only
- **Related:** tools/scrub_tracked.py, tools/make_advertisements_repo.py, tools/pages_build.py, tools/pipeline/page_chrome.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_site.py --help
python3 tools/pipeline/make_site.py --dry-run                 # count what would be copied, site/ untouched
python3 tools/pipeline/make_site.py [ROOT_2026] [SITE_DIR]    # rebuild site/ (defaults: WBSps.ca/2026, WBSps.ca/site)
```

Tutorial:

1. Ban a file from the website: add it to data/banned.json (path and sha256), then run this.
2. --dry-run first: it computes the ban list and counts the files and MB it would copy.
3. Run it; read the last line: files, MB, and how many files had private details removed.
4. Look through site/ locally. Do NOT push site/ (same remote, other history). To publish, commit the pages at the
   WBSps.ca root and push WBSps.ca main.
5. Importers: call configure(root, site) first, or let is_banned() set itself up from the command line given
   before the import (sys.argv[1:3]) or the defaults.

Source: [pipeline/make_site.py](pipeline/make_site.py)

</details>

<details id="t-tools-pipeline-make-timeline-py"><summary><code>pipeline/make_timeline.py</code> — Export the timeline database as data files and build the self-contained timeline page.</summary>

Dumps modules, jobs, job_modules, files and the dates found in documents as CSV. Then gathers every dated thing into one list: modules and console models, jobs, projects (table projects and projects.json), company events (projects.json), console lives (make_consoles.py), firmware releases (data/software.json, software_listings.py) and the device simulations (siumulation-plugins/plugins.js: a mark on the devices that have one, a chip of their own for the rest). Each item gets the page it opens (its folder's index.html, else its wiki page). The list is written as timeline.json and baked into timeline_template.html.

- **Reads:** DB tables modules, jobs, job_modules, files, dates, documents, projects, consoles, console_life; tools/pipeline/projects.json, timeline_template.html; OUT_DIR/data/software.json; ROOT_2026/siumulation-plugins/plugins.js and the pages under ROOT_2026 (ROOT_2026 = WBSps.ca/2026)
- **Writes:** OUT_DIR/data/modules.csv, jobs.csv, job_modules.csv, files.csv, dates.csv, timeline.json and OUT_DIR/timeline.html (all replaced). OUT_DIR is 2026/timelines: given tools/pipeline (as run_all.sh does), it follows the data/ link there, so the page lands in 2026/timelines/timeline.html where make_site.py looks
- **Status:** active (run_all.sh, after make_html.py)
- **Rerun:** safe; everything is rewritten from the database
- **Needs:** standard library only
- **Related:** tools/pipeline/timeline_template.html, tools/pipeline/make_consoles.py, tools/pipeline/software_listings.py, tools/pipeline/make_site.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_timeline.py --help
python3 tools/pipeline/make_timeline.py --dry-run                 # count the items, nothing written
python3 tools/pipeline/make_timeline.py [DB_PATH] [OUT_DIR]        # default OUT_DIR: tools/pipeline (-> 2026/timelines)
```

Tutorial:

1. Add a company event or a project without a job number to projects.json if needed.
2. Run this; it prints items (dated), firmware releases and simulations.
3. Open 2026/timelines/timeline.html in a browser; make_site.py publishes it as timelines/timeline.html.

Source: [pipeline/make_timeline.py](pipeline/make_timeline.py)

</details>

<details id="t-tools-pipeline-make-training-py"><summary><code>pipeline/make_training.py</code> — Build the training set for the extractor suite's SVG tracer: every Ward-Beck drawing, labelled, so schematics trace clean.</summary>

One record per drawing image: a drawing number in its name, or filed in a module's drawing folders (Modules/<CAT>/<Mxxx>/SCHEMATICS, MECHANICAL, PINOUTS: tools/module_layout.py) without one, its type then read from the folder and its name (kind_dtype()); a photograph misfiled there (dark, or named promo/photo) is left out: path, drive where it is (2026 path) and its Google Drive copy [id, resource key, public] number, dtype the drawing number and its type: 01 functional · 02 schematic · 03 mechanical · 04 layout · 06 component layout · 09 wiring (the tracer picks its settings by type) model, title, drawn rotate degrees counter-clockwise that make it upright (make_rotation.py): trace it turned text word boxes [x0, y0, x1, y1, text] as fractions of the upright sheet: masked out before tracing, so lettering does not become line work title_block the box around the title block (the words WARD-BECK, DRN, SCALE, ISSUE …) [x0, y0, x1, y1] target for board drawings: the KiCad board converted from Ward-Beck's own PCB files, with its SVG renders — the clean drawing the tracer should come close to PDFs (manuals, schematics), one record per page, the same fields and also: page, pages which page of how many (number and dtype from that page's title block, else from the one drawing number read on it); text from the PDF's own text layer, the hover-link pass or EasyOCR (--detect), as fractions of the page as pdftoppm draws it

- **Reads:** DB tables files, documents, pages, title_blocks, rotation, drive_links, hot_boxes, training_boxes, training_pages; ROOT_2026 (WBSps.ca/2026; Modules/<CAT>/<M> are links to the module clones) and ROOT_2026/Engineering/PCB/boards.json
- **Writes:** ROOT_2026/extractors/training/drawings.json, pages.json, annotations.json, summary.json (replaced); with --detect also DB tables training_boxes and training_pages (word boxes added, kept between runs)
- **Status:** active (run_all.sh, --detect with the GPU OCR venv, after reread_turned.py and title_blocks.py parse)
- **Rerun:** safe; the JSON files are rewritten; --detect only reads drawings and pages that have no word boxes yet
- **Needs:** Pillow + numpy (photo check); with --detect easyocr (public/extractors/ocr_tool/venv-gpu, OCR_GPU=1) and poppler-utils (pdfinfo, pdftotext, pdftoppm)
- **Related:** tools/pipeline/trace_drawings.py, tools/pipeline/make_curve_notes.py, tools/pipeline/make_rotation.py, tools/module_layout.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_training.py --help
python3 tools/pipeline/make_training.py --dry-run          # count drawings and PDFs, nothing written
python3 -I tools/pipeline/make_training.py [DB_PATH]       # write the set from what the extractors found
OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/make_training.py DB_PATH --detect [--only PATH-SUBSTRING]
                                                           # first read word boxes for drawings / PDF pages with none
```

Tutorial:

1. Run after the rotation audit and title-block parse (run_all.sh does both first).
2. New drawings: run with --detect on the GPU venv (--only limits the PDF pass to paths containing a substring).
3. Read the summary JSON it prints: drawings, by type, with text boxes / title block / KiCad target, PDF pages.
4. trace_drawings.py and make_curve_notes.py read the set next.

Source: [pipeline/make_training.py](pipeline/make_training.py)

</details>

<details id="t-tools-pipeline-make-viewer-py"><summary><code>pipeline/make_viewer.py</code> — Write the universal file viewer and its folder lists, so every archive file opens in the browser with its neighbours.</summary>

viewer.html is viewer_template.html with the table of file types filled in (what each extension is and which desktop application opens it). FILE-TYPES.md counts the files of each type in Modules, Products, Consoles, ADVERTISEMENTS, PARTS and Engineering (following the Modules/<CAT>/<M> links into the clones; .git and build output left out). For every folder of those sections (and DOCUMENTS, PHOTOS) a small script lists its files, so the viewer can step first / previous / next / last and show a ribbon of thumbnails (make_catalog.py's _catalog/thumbs/<sha1 of path>.jpg, used when present). Old folder lists are removed first.

- **Reads:** tools/pipeline/viewer_template.html; ROOT_2026 (WBSps.ca/2026, the archive working tree; Modules/<CAT>/<M> are links to the module clones in WBSps.ca/Github.WardBeckSystems); ROOT_2026/_catalog/thumbs
- **Writes:** ROOT_2026/viewer.html, ROOT_2026/FILE-TYPES.md, ROOT_2026/_catalog/folders/<fnv1a of folder>.js (all replaced)
- **Status:** active (run_all.sh, after make_previews.py)
- **Rerun:** safe; everything it writes is rebuilt from the tree each time
- **Needs:** standard library only
- **Related:** tools/pipeline/viewer_template.html, tools/pipeline/make_previews.py, tools/pipeline/make_html.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_viewer.py --help
python3 tools/pipeline/make_viewer.py --dry-run       # count file types and folders, nothing written
python3 tools/pipeline/make_viewer.py [ROOT_2026]     # write the viewer, FILE-TYPES.md and the folder lists
```

Tutorial:

1. Change the viewer itself in viewer_template.html (the FNV-1a hash there must match fnv() here), or add a file
   type to APPS below.
2. Run this; it prints the number of file types and folder lists.
3. Open ROOT_2026/viewer.html?f=<a 2026 path> and step through a folder; make_html.py renders FILE-TYPES.md.

Source: [pipeline/make_viewer.py](pipeline/make_viewer.py)

</details>

<details id="t-tools-pipeline-make-wiki-py"><summary><code>pipeline/make_wiki.py</code> — Turn the timeline database and the archive tree into a Markdown wiki: one page per device, job, year, person and register.</summary>

Writes, in the archive working tree: Home.md (start page); PAGES/Timeline.md (every dated item, decade by decade); PAGES/Year-YYYY.md; PAGES/<code>.md for every module, product and console model (dates and their evidence, prices, documents, drawings with their traces, connections and pinout, manual sections, parts lists, sub-items, simulations, footnotes, package link); PAGES/Job-<number>.md; Category-, Series-, Person-, Project-, Register-, Console- pages; the Modules / Products / Consoles / Advertisements / About-the-data indexes. Pages carry YAML front matter (type, year, category, tags) for Obsidian / Dataview; links are plain relative Markdown links. It also stores modules.name (the cleaned device names), parses the software listings into data/software.json, and saves the pinout drawings (wbs_pinout.py) into Engineering/IO. make_html.py turns the pages into the typed-paper HTML sheets.

- **Reads:** DB (modules, jobs, job_modules, files, prices, title_blocks, dates, bom, sections, registers, mentions, io …); ROOT_2026 (WBSps.ca/2026, the archive working tree: Engineering/RTO-144, Engineering/IO, Engineering/PCB/boards.json, _packages, siumulation-plugins/_manifest.json and plugins.js, _catalog/models/index.json); tools/pipeline/data (sim_links.json, device_links.json, names.json, inferred_years.json, software.json), projects.json; PROJECT_DIR/manual_inventory.json (PROJECT_DIR = the WBSps.ca repo)
- **Writes:** ROOT_2026/Home.md, ROOT_2026/PAGES/*.md and PAGES/wbs_spice.js (overwritten); Engineering/IO pinout SVGs; DB column modules.name; tools/pipeline/data/software.json
- **Status:** active (run_all.sh runs it twice: before and after make_packages.py)
- **Rerun:** safe; every page is written again from the data. Never edit the .md pages by hand: fix the data, run it again
- **Needs:** standard library; openpyxl / xlrd for the software listings (without them, as under python3 -I, the last data/software.json is used)
- **Related:** tools/pipeline/make_html.py, tools/pipeline/make_contents.py, tools/pipeline/wbs_pinout.py, tools/pipeline/software_listings.py, tools/pipeline/sim_links.py, tools/pipeline/make_packages.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/make_wiki.py --help
python3 tools/pipeline/make_wiki.py [DB_PATH] [ROOT_2026] [PROJECT_DIR]   # defaults: wbs_timeline.db, WBSps.ca/2026, WBSps.ca
(no --dry-run: the pages are written as the data is gathered)
```

Tutorial:

1. Run after every data step of run_all.sh (dates, sections, mentions, registers, IO, simulations).
2. Read the last line: how many pages are in PAGES/. A device with no page has no row in modules.
3. Run make_packages.py and this again (so the package links appear), then make_contents.py and make_html.py.
4. Open a device page in 2026/PAGES/ as HTML (after make_html.py): typed paper, never a dark panel skin.

Source: [pipeline/make_wiki.py](pipeline/make_wiki.py)

</details>

<details id="t-tools-pipeline-ocr-everything-sh"><summary><code>pipeline/ocr_everything.sh</code> — Read the text of every picture and PDF in the archive drop folder on the GPU, so dates and drawing numbers can be found.</summary>

Runs ocr_media.py once over WBSps.env plus the converted images (data/converted) and the zip contents (data/unzipped), with one worker (the 6 GB card holds one EasyOCR model). Identical files are read once, thumbnails are skipped, and pages already in the database are skipped, so it can be stopped and started again. Start ocr_everything_cpu.sh beside it to work the same list from the other end.

- **Reads:** WBSps.ca/WBSps.env (the drop folder, laid out by archive_store.py view), tools/pipeline/data/converted, tools/pipeline/data/unzipped
- **Writes:** wbs_timeline.db tables documents and pages (OCR text added, nothing removed); logs/ocr_everything.log; logs/ocr_everything.progress ("<done> <total>", shown on 2026/status.html)
- **Status:** one-off (done 2026-10-18: the archive-wide OCR pass, 16,006 images and pages with ocr_everything_cpu.sh)
- **Rerun:** safe; resumable, only pages not yet in the database are read. Hours on a full archive.
- **Needs:** public/extractors/ocr_tool/venv-gpu (EasyOCR + CUDA torch), poppler-utils (pdfinfo, pdftotext, pdftoppm)
- **Related:** tools/pipeline/ocr_media.py, tools/pipeline/ocr_everything_cpu.sh, tools/pipeline/final_queue3.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/ocr_everything.sh --help
tools/pipeline/ocr_everything.sh --dry-run    # print the command it would run, nothing started
tools/pipeline/ocr_everything.sh              # OCR everything new (runs for hours; log in logs/)
```

Tutorial:

1. Lay the archive out first (archive_store.py view) so WBSps.env holds the files; check nvidia-smi is free.
2. Start this (in the background, or under nohup); start ocr_everything_cpu.sh as well to finish sooner.
3. Watch logs/ocr_everything.progress or 2026/status.html; the log ends "ocr_everything finished <date>".
4. Then run ocr_spell.py and run_all.sh so the new text reaches the pages.

Source: [pipeline/ocr_everything.sh](pipeline/ocr_everything.sh)

</details>

<details id="t-tools-pipeline-ocr-everything-cpu-sh"><summary><code>pipeline/ocr_everything_cpu.sh</code> — Help the GPU OCR pass finish sooner: read the same pictures and PDFs on the CPU, starting from the other end of the list.</summary>

Runs ocr_media.py with OCR_REVERSE=1 and three workers at low priority (nice 10) over the same folders as ocr_everything.sh. Before each page it checks the database, so a page the GPU job already read is skipped; the two meet in the middle.

- **Reads:** WBSps.ca/WBSps.env, tools/pipeline/data/converted, tools/pipeline/data/unzipped
- **Writes:** wbs_timeline.db tables documents and pages (OCR text added); logs/ocr_everything_cpu.log; logs/ocr_everything_cpu.progress ("<done> <total>")
- **Status:** one-off (done 2026-10-18: worked the archive-wide OCR list from the end, with ocr_everything.sh)
- **Rerun:** safe; resumable, only pages not yet in the database are read
- **Needs:** public/extractors/ocr_tool/venv (EasyOCR, CPU torch), poppler-utils
- **Related:** tools/pipeline/ocr_everything.sh, tools/pipeline/ocr_media.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/ocr_everything_cpu.sh --help
tools/pipeline/ocr_everything_cpu.sh --dry-run    # print the command it would run, nothing started
tools/pipeline/ocr_everything_cpu.sh              # OCR from the end of the list (runs for hours)
```

Tutorial:

1. Start ocr_everything.sh first (same drop folder laid out), then this one beside it.
2. Watch logs/ocr_everything_cpu.progress; the log ends "ocr_everything_cpu finished <date>".
3. Both may finish at once: each stops when the other has read the rest.

Source: [pipeline/ocr_everything_cpu.sh](pipeline/ocr_everything_cpu.sh)

</details>

<details id="t-tools-pipeline-ocr-media-py"><summary><code>pipeline/ocr_media.py</code> — Read the text of every picture and every PDF page under the given folders into the timeline database.</summary>

Walks each folder (skipping thumbnail, compiled and Trash folders). Each distinct file (by SHA-256) is registered once in `documents`. A PDF with a text layer is read page by page with pdftotext; a scanned PDF is drawn at 150 dpi (pdftoppm) and every image is scaled to at most 2200 px, then read with EasyOCR. Images under 300 px are taken for thumbnails and skipped. Pages already in `pages` are skipped, and each page is checked again just before it is read, so a GPU run (forwards) and a CPU run (OCR_REVERSE=1, backwards) can share one list. A GPU out-of-memory page is retried smaller; an unreadable file is stored as "[OCR failed: …]" so the run goes on.

- **Reads:** DIR [DIR ...] (images .jpg .jpeg .png .tif .tiff .bmp .gif and .pdf); DB tables documents, pages
- **Writes:** DB tables documents and pages (rows added or replaced, never removed); OCR_PROGRESS file if set
- **Status:** active (by hand and from ocr_everything*.sh, ocr_queue.sh, final_queue*.sh, before run_all.sh)
- **Rerun:** safe; resumable, only pages not yet read are OCR'd
- **Needs:** easyocr + torch + Pillow (public/extractors/ocr_tool/venv or venv-gpu), poppler-utils (pdfinfo, pdftotext, pdftoppm). Environment: OCR_GPU=1 (use the GPU), OCR_REVERSE=1 (work from the end), OCR_PROGRESS=<file> ("<done> <total>")
- **Related:** tools/pipeline/ocr_everything.sh, tools/pipeline/extract_text.py, tools/pipeline/ocr_spell.py, tools/forum_quotes.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/ocr_media.py --help
<ocr venv python> tools/pipeline/ocr_media.py DB_PATH WORKERS DIR [DIR ...] --dry-run   # count the queue, no OCR
OCR_GPU=1 public/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/ocr_media.py tools/pipeline/wbs_timeline.db 1 DIR
```

Tutorial:

1. Use the OCR venv's python (public/extractors/ocr_tool/venv-gpu with OCR_GPU=1 and 1 worker on the 6 GB card,
   or venv with 3 workers on the CPU). Point it at the folders with new pictures or PDFs.
2. --dry-run first: it registers nothing and prints how many pages a real run would OCR (the walk still hashes
   every file, so it takes a while on a big folder).
3. Run it; it prints "OCR n/total" every 25 pages. Stop it any time, start it again to resume.
4. Then ocr_spell.py (corrected copies) and run_all.sh (dates, filing, pages).

Source: [pipeline/ocr_media.py](pipeline/ocr_media.py)

</details>

<details id="t-tools-pipeline-ocr-queue-sh"><summary><code>pipeline/ocr_queue.sh</code> — Second OCR round, queued behind extract_text.py --all: drawing title blocks, the unsorted scans, then prices and parsing.</summary>

Waits until no extract_text.py is running, then in turn: title_blocks.py ocr (title blocks of the drawings in 2026), ocr_media.py over four folders of unsorted scans in WBSps.env (RECENT SCANS, the 2013 product documents export, the binder spine pictures, Members/APK/wbs 001), prices.py (price lists), and title_blocks.py parse. wbsPS-NOT UPLOADED is OCR'd by the Engineering/Scans tools into Engineering/Scans/scans.db instead. Each step is resumable.

- **Reads:** WBSps.ca/2026 (drawings), WBSps.ca/WBSps.env (scans, price lists), wbs_timeline.db
- **Writes:** wbs_timeline.db (title_blocks, documents, pages, prices); logs/title_blocks_ocr.log, scans_ocr.log, prices.log, title_blocks_parse.log
- **Status:** one-off (done 2026-10-18: second OCR round; ocr_queue2.sh and final_queue*.sh followed it)
- **Rerun:** safe; every step skips what is already in the database
- **Needs:** public/extractors/ocr_tool/venv (EasyOCR), poppler-utils; WBSps.env laid out (archive_store.py view)
- **Related:** tools/pipeline/ocr_queue2.sh, tools/pipeline/title_blocks.py, tools/pipeline/prices.py, tools/pipeline/ocr_media.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/ocr_queue.sh --help
tools/pipeline/ocr_queue.sh --dry-run    # print the steps, nothing started
tools/pipeline/ocr_queue.sh              # run the queue (hours)
```

Tutorial:

1. Only needed when a large set of new drawings or scans arrives; otherwise final_queue3.sh covers it.
2. Lay WBSps.env out, start it in the background, follow logs/scans_ocr.log.
3. When "ocr_queue done" is in logs/title_blocks_parse.log, run run_all.sh to file the newly recognised documents.

Source: [pipeline/ocr_queue.sh](pipeline/ocr_queue.sh)

</details>

<details id="t-tools-pipeline-ocr-queue2-sh"><summary><code>pipeline/ocr_queue2.sh</code> — Third OCR round, queued behind ocr_queue.sh: every page of the module and product PDFs, a second title-block pass, prices.</summary>

Waits until ocr_queue.sh has finished, then runs extract_text.py --all over 2026/Modules and 2026/Products (every page, not only the first two and last four), title_blocks.py ocr again, prices.py and title_blocks.py parse. Each step is resumable.

- **Reads:** WBSps.ca/2026/Modules (links to the module clones in WBSps.ca/Github.WardBeckSystems), WBSps.ca/2026/Products, WBSps.ca/WBSps.env (price lists), wbs_timeline.db
- **Writes:** wbs_timeline.db (documents, pages, title_blocks, prices); logs/extract_all2.log, title_blocks_ocr2.log, prices.log, title_blocks_parse.log
- **Status:** one-off (done 2026-10-18: finished the module PDF pages; final_queue*.sh followed it)
- **Rerun:** safe; every step skips what is already in the database
- **Needs:** public/extractors/ocr_tool/venv (EasyOCR), poppler-utils
- **Related:** tools/pipeline/ocr_queue.sh, tools/pipeline/extract_text.py, tools/pipeline/title_blocks.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/ocr_queue2.sh --help
tools/pipeline/ocr_queue2.sh --dry-run    # print the steps, nothing started
tools/pipeline/ocr_queue2.sh              # run the queue (hours)
```

Tutorial:

1. Start it after (or while) ocr_queue.sh runs; it waits for that one to end.
2. Follow logs/extract_all2.log; "ocr_queue2 done" lands in logs/title_blocks_parse.log at the end.
3. Then run run_all.sh.

Source: [pipeline/ocr_queue2.sh](pipeline/ocr_queue2.sh)

</details>

<details id="t-tools-pipeline-ocr-spell-py"><summary><code>pipeline/ocr_spell.py</code> — Spell-check every OCR page: a corrected copy beside the text as read, never in place of it.</summary>

The dictionary is the archive's own clean text (PDF text layers, Word and Office documents: words seen at least 3 times), the system word lists, and the archive's codes (modules, jobs). A word is changed, in this order, only when the result is a known word: joins (a word the scanner split: "s igna ]" -> "signal", "0 f" -> "of"), look-alikes (1/l/I, 0/o, ]/[/|/!/l, $/s, rn/m, vv/w), and one slip (one letter wrong, missing or extra, in words of 5 letters or more, the most common candidate). Numbers, codes (M460A, 460-04-023, +8dBm), short capitals and anything not confidently fixed are left as read.

- **Reads:** DB tables pages (method 'ocr' to fix; 'text', 'docx', 'office' for the vocabulary), modules, jobs; /usr/share/dict/american-english and british-english when installed
- **Writes:** DB table pages_spell(doc_id, page, text, fixes) (created if missing; rows replaced); nothing with --sample
- **Status:** active (by hand after an OCR pass; refresh_notes.py and make_io.py read pages_spell)
- **Rerun:** safe; every OCR page's corrected copy is written again, the OCR text itself is never changed
- **Needs:** standard library only (the wamerican / wbritish word lists help)
- **Related:** tools/pipeline/ocr_media.py, tools/pipeline/refresh_notes.py, tools/pipeline/make_io.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/ocr_spell.py --help
python3 tools/pipeline/ocr_spell.py --sample 40    # print 40 corrected lines to check, nothing written
python3 tools/pipeline/ocr_spell.py [DB_PATH]      # write pages_spell for every OCR page
```

Tutorial:

1. After an OCR pass (ocr_media.py), run it with --sample 40 and read the "before -> after" lines.
2. If the fixes look right, run it without --sample; it reports progress every 2,000 pages.
3. Then run refresh_notes.py (or run_all.sh) so the corrected text shows beside the OCR in each file's note.

Source: [pipeline/ocr_spell.py](pipeline/ocr_spell.py)

</details>

<details id="t-tools-pipeline-page-chrome-py"><summary><code>pipeline/page_chrome.py</code> — Give every archive page the shared page script and the shared look, so the whole site behaves as one.</summary>

Walks a folder for .html pages. Each page gets <script src="…/_catalog/wbs_scan.js?v=…"> before </body> (the scanner bar as you scroll, the LIKE.AUDIO link bottom right, the coffee cup top right); a page that already has it only gets its version stamp brought up to date, so a changed script loads fresh. Each page also gets the skin <link … _catalog/wbs_skin.css data-wbs-skin> before </head>, and its family on <html data-skin="...">, read from the page's own stylesheet: drawing (B-size sheets), wiki (--desk), binder (--vinyl: the index, status sheet, search), sim (the simulator), viewer (the file viewer). Pages of no known family are left unskinned. The skin leaves the wiki and binder families on their own typed paper (wbs_skin.css excludes them by data-skin), so they must keep being tagged as such. Templates (*_template.html), pages without </body> and pages with data-no-chrome near the top are skipped.

- **Reads:** every .html under ROOT (or under the --only folders); tools/pipeline/wbs_scan.js and wbs_skin.css
- **Writes:** the pages it changes, in place; copies wbs_scan.js and wbs_skin.css into ROOT/_catalog/
- **Status:** active (run_all.sh, after folder_index.py)
- **Rerun:** safe and idempotent: a second run changes nothing unless the script or skin changed. DANGER: it rewrites every page it finds. On 2026-12-06 `page_chrome.py .` on the repo root re-stamped ~28,700 pages, HTML inside 374 submodule clones under Github.WardBeckSystems/ among them, and wrote _catalog/ at the root. Always --dry-run first, and limit it with --only or --skip. The walk never follows folder links, so 2026/Github.WardBeckSystems (a link to the clones) is not entered when ROOT is 2026; at the repo root the clones are real folders and are entered unless skipped.
- **Needs:** standard library only
- **Related:** tools/pipeline/wbs_scan.js, tools/pipeline/wbs_skin.css, tools/pipeline/folder_index.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/page_chrome.py --help
python3 tools/pipeline/page_chrome.py 2026 --dry-run          # how many pages it would change, nothing written
python3 tools/pipeline/page_chrome.py 2026                    # stamp every page under 2026/ (what run_all.sh does)
python3 tools/pipeline/page_chrome.py . --only PAGES Engineering --dry-run   # only these folders of the root
python3 tools/pipeline/page_chrome.py site --skin-only        # relink only the skin, no page script
```

Tutorial:

1. Run it last, after every page is written (run_all.sh does: folder_index.py, then this).
2. Pick ROOT with care. ROOT is where _catalog/ goes and what the relative hrefs climb back to, so it must be the
   site root the pages are served from. Never point it at the WBSps.ca repo root without --only or
   --skip Github.WardBeckSystems: the repo clones are other repositories and their pages are not ours to stamp.
3. Run with --dry-run and read the count (and the first pages listed). If it is thousands when you expected tens,
   stop and narrow it with --only DIR ... (folders under ROOT) or --skip NAME (folder names left out anywhere).
4. Run without --dry-run. Check a wiki and an index page still look like typed paper, and a simulator page looks
   like a front panel.
5. git diff --stat shows what changed; commit only your paths (other sessions share the index).

Source: [pipeline/page_chrome.py](pipeline/page_chrome.py)

</details>

<details id="t-tools-pipeline-pcb-render-py"><summary><code>pipeline/pcb_render.py</code> — Render old PCB layout files to layered SVG, so a board can be looked at in the browser without its CAD program.</summary>

Reads Tango-PCB PLUS ASCII (.pcb, 1980s, units = mils) and Eagle 6+ XML (.brd, units = mm), told apart by the file's first bytes. Each layer becomes <g class="layer" id="L-<id>" data-name=".." data-color=".."> so the viewer can toggle it; pads carry <title>REF pin</title> for hover. Y is flipped so the board reads as it does in the CAD tool. render(path) returns the SVG text; make_previews.py calls it for every board in the archive.

- **Reads:** one .pcb (Tango) or .brd (Eagle) file
- **Writes:** OUT_SVG (overwritten) when run on its own; nothing when imported
- **Status:** library (imported by make_previews.py: render()); also a command-line tool
- **Rerun:** safe: the same board gives the same SVG.
- **Needs:** standard library only
- **Related:** tools/pipeline/make_previews.py, tools/pipeline/import_cam.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/pcb_render.py --help
python3 tools/pipeline/pcb_render.py BOARD.pcb --dry-run       # parse it and count the layers, nothing written
python3 tools/pipeline/pcb_render.py BOARD.pcb BOARD.svg       # write the layered SVG
```

Tutorial:

1. To check one board, run it with --dry-run: it prints how many layers it found, or why it is not a board.
2. Write the SVG and open it in a browser; layers are <g> groups you can hide in the inspector.
3. A layer with the wrong colour or name: the tables TANGO_LAYERS / EAGLE_LAYERS at the top map them.
4. The site's viewer gets these SVGs through make_previews.py on the next run_all.sh.

Source: [pipeline/pcb_render.py](pipeline/pcb_render.py)

</details>

<details id="t-tools-pipeline-prices-py"><summary><code>pipeline/prices.py</code> — Collect prices per model and year into the `prices` table, so each device page can show what it cost.</summary>

Two kinds. List price: original Ward-Beck price schedules found in the OCR'd pages ("PRICE SCHEDULE", "UNIT PRICE" and at least five money amounts) are re-read with EasyOCR word positions (cached in table ocr_boxes) so table rows stay intact; rows are split at the model-number columns (two pages scanned side by side work), OCR'd model numbers are corrected against the known models, and the year comes from "EFFECTIVE <month> <year>". Price lists already OCR'd by the Engineering/Scans tools (scans.db, kind 'price list') are parsed from their saved boxes. Used market value: the WBSps.ca website price guide (priceguide.htm), one row per website snapshot and its year.

- **Reads:** wbs_timeline.db (pages, documents, files, modules, ocr_boxes); the price-list scans in ARCHIVE_DIR; 2026/Engineering/Scans/*/scans.db and their box files; ARCHIVE_DIR/wbsps - website ARCHIVE/**/priceguide.htm
- **Writes:** wbs_timeline.db table prices (dropped and rebuilt) and ocr_boxes (word boxes added for pages not cached)
- **Status:** active (ocr_queue*.sh / final_queue*.sh ran it after the OCR passes; not in run_all.sh)
- **Rerun:** safe: prices is rebuilt each run; cached ocr_boxes make a second run fast. No --dry-run: it rebuilds a table.
- **Needs:** the OCR venv (easyocr) for pages not yet cached; pdftoppm (poppler)
- **Related:** tools/pipeline/ocr_queue.sh, tools/pipeline/make_wiki.py, tools/pipeline/make_dates_infer.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/prices.py --help
2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/prices.py tools/pipeline/wbs_timeline.db WBSps.env
```

Tutorial:

1. Run after the OCR passes have filled pages (extract_text.py, ocr_media.py), with WBSps.env laid out
   (archive_store.py view) so the scans can be re-read.
2. It prints, per kind, how many prices, models and the year range: check the range looks like 1967|0 onward.
3. A wrong model number in a price row: look at the raw column of prices; fix_code() does the correcting.
4. make_wiki.py and the timeline read the prices table on the next build.

Source: [pipeline/prices.py](pipeline/prices.py)

</details>

<details id="t-tools-pipeline-refresh-notes-py"><summary><code>pipeline/refresh_notes.py</code> — Put the full recovered text of each archive file into its .md note, so the note can be read and searched.</summary>

For every file in the database that has recovered pages and a note, the note's "## Full text" section is replaced: its pages in order, each marked with how the text was obtained (PDF text layer, Word document, OCR). OCR pages that ocr_spell.py corrected show the spell-checked text, with the text as read folded beneath it. A note whose pages are not all read yet says so. Module files keep their note in <M>/OCR/ (tools/module_layout.py note_for); others sit beside the file. Uses only the database and the archive tree, not WBSps.env.

- **Reads:** wbs_timeline.db (files, documents, pages, pages_spell); the .md notes under ROOT
- **Writes:** the "## Full text" section of each note (everything before it is kept)
- **Status:** active (run_all.sh, after ingest_json.py)
- **Rerun:** safe and idempotent: the section is replaced, never duplicated.
- **Needs:** standard library only (tools/module_layout.py)
- **Related:** tools/pipeline/ocr_spell.py, tools/module_layout.py, tools/pipeline/make_curve_notes.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/refresh_notes.py --help
python3 tools/pipeline/refresh_notes.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # count, nothing written
python3 tools/pipeline/refresh_notes.py tools/pipeline/wbs_timeline.db 2026             # rewrite the sections
```

Tutorial:

1. Run after OCR (extract_text.py, ocr_media.py, ocr_spell.py) has added pages to the database.
2. --dry-run prints how many notes would get their full text; nothing is written.
3. Run it; it prints how many notes carry their full text and how many are still partial.
4. Open a note and check the "## Full text" section is at the end and the part above it is untouched.

Source: [pipeline/refresh_notes.py](pipeline/refresh_notes.py)

</details>

<details id="t-tools-pipeline-reread-turned-py"><summary><code>pipeline/reread_turned.py</code> — Read the title blocks of turned drawings again, the right way up, so they are named from what they really say.</summary>

The first title-block pass read every scan as it lay, so a drawing on its side or upside down gave nonsense ("OOSL OOVL OOSL", "SUAAVJ LNDNI GNNDOW"). For every drawing the rotation audit (table rotation_audit, verdict "rotate N") says to turn, this turns the sheet upright, reads its title-block corner with EasyOCR as title_blocks.py does, and replaces its tb_ocr text. Table tb_reread remembers which were read at which angle, so each is read once.

- **Reads:** wbs_timeline.db (files, rotation_audit, tb_reread, tb_ocr); the drawing images under ROOT
- **Writes:** wbs_timeline.db tables tb_ocr (rows replaced) and tb_reread
- **Status:** active (run_all.sh, after make_rotation.py; run with the OCR venv)
- **Rerun:** safe: drawings already re-read at the same angle are skipped; a changed angle is read again.
- **Needs:** the OCR venv (easyocr, torch, Pillow); OCR_GPU=1 to use the GPU
- **Related:** tools/pipeline/title_blocks.py, tools/pipeline/audit_rotation.py, tools/pipeline/make_rotation.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/reread_turned.py --help
python3 tools/pipeline/reread_turned.py tools/pipeline/wbs_timeline.db 2026 --dry-run   # how many, nothing written
OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/reread_turned.py         tools/pipeline/wbs_timeline.db 2026                                                   # read them upright
```

Tutorial:

1. Run after audit_rotation.py and make_rotation.py have filled rotation_audit (run_all.sh does it in order).
2. --dry-run prints how many turned drawings are waiting (no OCR loaded, nothing written).
3. Run it with the OCR venv; it prints "read upright i/n" every 25 drawings and commits as it goes.
4. Then `title_blocks.py parse` and the next build.py name the files from the new readings.

Source: [pipeline/reread_turned.py](pipeline/reread_turned.py)

</details>

<details id="t-tools-pipeline-run-all-sh"><summary><code>pipeline/run_all.sh</code> — Rebuild the whole archive from its files: the sorted 2026 tree, the timeline database, the data exports, the wiki and every page, end to end, in the one order that works.</summary>

Run after OCR (extract_text.py / ocr_media.py) has filled wbs_timeline.db. 2026/ is the master copy. WBSps.env is a drop folder, empty between runs: archive_store.py lays the archive out in it (hard links to the files' homes in 2026/) for the stages below, sorts in whatever new material was dropped there, and empties it again at the end. Nothing is removed from it unless its bytes are safe in 2026/. The previous Products / Consoles / ADVERTISEMENTS / DOCUMENTS / PHOTOS trees are kept aside as _old_<name>_<stamp> and removed only after archive_store.py check passes. Then: extract (docs, zips, office, CAD), dates, build.py sorts the tree, notes, previews, OCR re-reads (GPU venv), parts lists, registers, rotation, title blocks, the tracer, module extras, wiki, packages, HTML, timeline, folder indexes, page chrome, relinking, and make_site.py's public copy in site/.

- **Reads:** WBSps.env (the drop folder) and 2026/ (the archive tree); tools/pipeline/wbs_timeline.db and data/ (links into 2026/timelines); the OCR venv 2026/extractors/ocr_tool/venv-gpu; 2026/extractors (npm build:cad)
- **Writes:** 2026/ (re-sorted tree, notes, wiki PAGES/, HTML, _catalog/, _traces/, Engineering/IO, CAM, ORCAD ...), wbs_timeline.db, 2026/timelines/data/*.csv|json and timeline.html, site/ (make_site.py), tools/pipeline/trace_cad.js|cjs and cam.js (copied from the build:cad output in 2026/timelines/)
- **Status:** active, but built for the 2026/ tree: the published site is now the WBSps.ca repo root, which this does not write (except tools/relink_media.py). Run it only to rebuild 2026/ and site/.
- **Rerun:** yes, it is the rebuild; it moves the old sorted trees aside, rebuilds them and deletes the old ones at the end. Hours. make_index.py rewrites 2026/index.html, so hand edits made there since are lost.
- **Needs:** python3 (with the user's markdown package for make_html.py), the OCR venv (easyocr, torch, numpy, Pillow, scikit-image, scipy), node + npm (2026/extractors), poppler (pdftoppm, pdftotext), unzip
- **Related:** tools/pipeline/archive_store.py, tools/pipeline/build.py, tools/pipeline/make_wiki.py, tools/pipeline/page_chrome.py, tools/pipeline/make_site.py, tools/pipeline/stats_loop.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/run_all.sh --help
tools/pipeline/run_all.sh --dry-run     # check every script and folder it calls exists; run nothing
tools/pipeline/run_all.sh               # the full rebuild (hours)
```

Tutorial:

1. Make sure no OCR pass is still running (stats.py / 2026/status.html shows "running") and that 2026/ is backed up.
2. Run with --dry-run: every MISSING line is a step that would fail or be skipped; fix those first.
3. Start it in the background with a log: nohup tools/pipeline/run_all.sh > tools/pipeline/logs/run_all.log 2>&1 &
   and follow the log; stats_loop.sh keeps 2026/status.html fresh meanwhile.
4. It stops at the first failing step (set -e); the OCR steps are allowed to fail (|| true). If it stops before
   the end, the _old_* trees are still in 2026/ and WBSps.env is still full: fix, then run it again.
5. At the end it prints "done". Check 2026/index.html, a wiki page and the timeline; then commit only your paths.

Source: [pipeline/run_all.sh](pipeline/run_all.sh)

</details>

<details id="t-tools-pipeline-scan-one-py"><summary><code>pipeline/scan_one.py</code> — Run the archive's extractors on new scans, so a fresh upload is identified and filed like the rest of the archive.</summary>

The scanner page of the WBSps extractor suite (2026/extractors) calls this for each upload. For each file it prints, as one JSON list: identity (size, SHA-256: is it already in the archive and where; MD5: its copy on Google Drive with the Drive metadata and view / preview / thumbnail links); text (the PDF text layer, else EasyOCR with word boxes, on the CPU if the GPU is busy); rotation (0 / 90 / 180 / 270, the audit_rotation.py test); title block (title_blocks.parse); models and dates it names (build.py's and find_dates.py's rules); filing (the name and folder it would get in 2026: YEAR - CODE - title).

- **Reads:** the FILEs; wbs_timeline.db (read-only); data/drive_listing.csv; the pipeline modules title_blocks, find_dates, build, audit_rotation (imported)
- **Writes:** nothing (JSON to stdout)
- **Status:** active (called by the extractor suite's scanner page)
- **Rerun:** safe: read-only.
- **Needs:** the OCR venv (easyocr, torch, numpy, Pillow); pdftotext and pdftoppm (poppler); OCR_GPU=1 to use the GPU
- **Related:** tools/pipeline/title_blocks.py, tools/pipeline/build.py, tools/pipeline/find_dates.py, tools/pipeline/audit_rotation.py, tools/pipeline/extractors.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/scan_one.py --help
OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/scan_one.py SCAN.jpg [SCAN2.pdf ...]
```

Tutorial:

1. Normally the scanner page runs it; to test by hand, run it with the OCR venv on one scan.
2. Read the JSON: in_archive (already filed?), drive (a Drive copy?), title_block, models and filing.
3. A wrong filing usually means a wrong title-block reading: compare "text" with the sheet; the rules are in
   title_blocks.py and build.py.
4. It writes nothing: filing the scan for real is build.py's job on the next run_all.sh.

Source: [pipeline/scan_one.py](pipeline/scan_one.py)

</details>

<details id="t-tools-pipeline-sim-links-py"><summary><code>pipeline/sim_links.py</code> — Connect the device simulations with the wiki's device pages, both ways, so each can link to the other.</summary>

A simulation plugin (siumulation-plugins/_manifest.json) matches a device page (PAGES/<code>.md) by its product name, its id, or any model code in either (AMS82 also tries AMS8-2, DEMUX1 also tries DEMUX-1); ALIASES adds the ones the names do not give. Variants with no simulation of their own open their base product's (AMS8-1AAEM -> ams81, by base_codes()), and whole families (FAMILIES: R2xx consoles, the serial box line) open their line's.

- **Reads:** ROOT/siumulation-plugins/_manifest.json; the names of ROOT/PAGES/*.md
- **Writes:** tools/pipeline/data/sim_links.json ({"plugins": {id: [page]}, "pages": {page: [id]}}; data/ is 2026/timelines/data), read by make_wiki.py, make_sim.py and sim_pages.py; ROOT/siumulation-plugins/wiki_links.js (window.SIM_WIKI = {id: [page]}), read by the simulator and its index
- **Status:** active (run_all.sh, after sim_pages.py)
- **Rerun:** safe and idempotent: both files are rewritten whole from the manifest and the pages.
- **Needs:** standard library only
- **Related:** tools/pipeline/sim_pages.py, tools/pipeline/make_wiki.py, tools/pipeline/make_sim.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/sim_links.py --help
python3 tools/pipeline/sim_links.py 2026 --dry-run    # what it would link, nothing written
python3 tools/pipeline/sim_links.py 2026              # write data/sim_links.json and 2026/siumulation-plugins/wiki_links.js
```

Tutorial:

1. Run after simulations were added or renamed, and after sim_pages.py (run_all.sh keeps that order).
2. Pick ROOT: run_all.sh passes 2026/. The published simulator and pages now live at the WBSps.ca root
   (siumulation-plugins/, PAGES/), and those copies are newer than 2026/'s: to link the live site, pass the
   repo root (`.`), and check git diff on siumulation-plugins/wiki_links.js afterwards.
3. Read the "not matched" list it prints: a plugin there has no device page; add an ALIASES entry if it should.
4. make_wiki.py and make_sim.py read data/sim_links.json on their next run.

Source: [pipeline/sim_links.py](pipeline/sim_links.py)

</details>

<details id="t-tools-pipeline-sim-pages-py"><summary><code>pipeline/sim_pages.py</code> — Give every device simulation a wiki device page when the archive has none, so no simulated product is orphaned.</summary>

For each ready plugin in the simulator catalogue (window.SIM_CATALOG in siumulation-plugins/plugins.js) that has no device page (data/sim_links.json, made by sim_links.py), writes PAGES/<product>.md: front matter marked `made_by: "sim_pages"`, a link to open the simulation, family, year (YYYY|n), depth, its tabs, archive folder, summary, highlights and footnotes. Only pages carrying that marker are ever rewritten or removed, so a page make_wiki.py writes for the same code always wins; a marked page whose plugin now has a real page is removed.

- **Reads:** ROOT/siumulation-plugins/plugins.js and _manifest.json; tools/pipeline/data/sim_links.json; ROOT/PAGES/*.md
- **Writes:** ROOT/PAGES/<product>.md (only its own marked pages; removes its own stale ones and their .html)
- **Status:** active (run_all.sh, before sim_links.py)
- **Rerun:** safe and idempotent: a page is rewritten only when its text changed; other pages are never touched.
- **Needs:** standard library only
- **Related:** tools/pipeline/sim_links.py, tools/pipeline/make_wiki.py, tools/pipeline/make_html.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/sim_pages.py --help
python3 tools/pipeline/sim_pages.py 2026 --dry-run    # count pages it would write / remove, nothing written
python3 tools/pipeline/sim_pages.py 2026              # write 2026/PAGES/<product>.md for unmatched simulations
```

Tutorial:

1. Run before sim_links.py (run_all.sh does), so the next sim_links pass links these pages both ways.
2. ROOT: run_all.sh passes 2026/; the live site's PAGES/ and siumulation-plugins/ are at the WBSps.ca root and
   newer, so pass `.` to work on the site itself. --dry-run first.
3. Read the counts it prints (written, removed); open one written page to check it reads well.
4. make_html.py turns the .md pages into HTML on its next run.

Source: [pipeline/sim_pages.py](pipeline/sim_pages.py)

</details>

<details id="t-tools-pipeline-software-listings-py"><summary><code>pipeline/software_listings.py</code> — Turn Ward-Beck's engineering software listings into firmware, versions and change notes, device by device.</summary>

Sources (WBS - DATA SHUFFLER/): "WBS - #SOFTWARE LISTINGS OFFICIAL - FULL HISTORY - #Engineering_.xlsx", the master kept up to 2018, and "SOFTWARE LISTINGS - #Engineering.xls", the 2016-06-01 copy (Excel 97), compared row by row. The workbook has flat lists (Standard Products: the PIC / Atmel microcontroller per product; Altera, Lattice, Sharc: FPGA / CPLD / DSP boot EEPROM; OpenGear: card release dates), one row per device part with its released version, date and note; and revision sheets (AMS8-1, AMS8-1B, AMS8-2, AMS16, DEMUX-3, DEMUX-4, RLM SERIES, MLCs, AIP8-2A, RLM216), one row per product revision ("PFV" = product firmware version) with the version of every chip on every board. parse() returns {'devices': {code: {parts, tables, related}}, 'sheets', 'compare', 'programming', 'sources'}; sections(), family_pointer(), index_page() and only_page() write the Markdown make_wiki.py puts on the device pages.

- **Reads:** the two workbooks in WBS - DATA SHUFFLER/ beside the WBSps.ca repo root (or --xlsx / --xls)
- **Writes:** OUT.json (default tools/pipeline/data/software.json, overwritten); nothing when imported
- **Status:** library (imported by make_wiki.py, which also writes data/software.json and falls back to it when the workbooks or openpyxl / xlrd are missing); also a command-line tool. make_timeline.py reads the JSON.
- **Rerun:** safe: the JSON is rewritten whole from the workbooks.
- **Needs:** openpyxl (the .xlsx); xlrd (the .xls copy, optional). Not in `python3 -I`: run with the user's python3.
- **Related:** tools/pipeline/make_wiki.py, tools/pipeline/make_timeline.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/software_listings.py --help
python3 tools/pipeline/software_listings.py --dry-run          # parse and print the counts, nothing written
python3 tools/pipeline/software_listings.py                    # write tools/pipeline/data/software.json
python3 tools/pipeline/software_listings.py OUT.json --xlsx PATH.xlsx --xls PATH.xls
```

Tutorial:

1. On 2026-12-06 the "WBS - DATA SHUFFLER" folder was not beside the repo root; until it is back (or you pass
   --xlsx), make_wiki.py uses the last data/software.json. Find the workbooks before rerunning.
2. Run with --dry-run: it prints devices, version rows and the differences between the .xlsx and the .xls.
3. A product missing its firmware: its name in the workbook did not map to a code; see NAMES and TABLE_DEVICE.
4. Run without --dry-run, then make_wiki.py (device pages) and make_timeline.py (firmware on the timeline).

Source: [pipeline/software_listings.py](pipeline/software_listings.py)

</details>

<details id="t-tools-pipeline-stats-py"><summary><code>pipeline/stats.py</code> — Show how far the archive work has got: a live status sheet, refreshed every minute while long jobs run.</summary>

Measures progress in the timeline database itself (logs are buffered until a step ends): PDF pages OCR'd, drawing title blocks read, unsorted scans read, hover-link word positions, the OCR passes' progress files, and the Engineering/Scans databases of other sessions; whether each job is running is read from `ps`. Then the archive's counts (files, modules, jobs, people, prices, pages ...). Writes them as Markdown and as a typed binder sheet that reloads itself every 30 s.

- **Reads:** wbs_timeline.db (read-only); logs/*.progress; ROOT/Engineering/Scans/*/scans.db; WBSps.env (file counts); ROOT/PAGES/*.md, ROOT/_previews/manifest.json; `ps -eo args`
- **Writes:** ROOT/STATUS.md and ROOT/status.html (overwritten each run)
- **Status:** active (stats_loop.sh runs it every minute during long OCR / rebuild passes)
- **Rerun:** safe: read-only except the two status files, which it overwrites.
- **Needs:** standard library only; `ps`
- **Related:** tools/pipeline/stats_loop.sh, tools/pipeline/run_all.sh, tools/pipeline/title_blocks.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/stats.py --help
python3 tools/pipeline/stats.py 2026 --dry-run     # print STATUS.md to the screen, nothing written
python3 tools/pipeline/stats.py 2026               # write 2026/STATUS.md and 2026/status.html
```

Tutorial:

1. While a long OCR or run_all.sh pass runs, start tools/pipeline/stats_loop.sh in the background.
2. Open 2026/status.html in a browser; it reloads every 30 s. "running" jobs are found by their process names.
3. For a one-off look, run stats.py ROOT --dry-run and read the table on the screen.
4. Stop the loop when the work is done (see stats_loop.sh).

Source: [pipeline/stats.py](pipeline/stats.py)

</details>

<details id="t-tools-pipeline-stats-loop-sh"><summary><code>pipeline/stats_loop.sh</code> — Keep the archive status sheet fresh while long jobs run.</summary>

Runs stats.py on the archive tree every 60 seconds at the lowest priority (nice 19), forever, appending its errors to logs/stats.log. The archive tree is ARCHIVE_ROOT if given, else 2026/ beside tools/.

- **Reads:** whatever stats.py reads (wbs_timeline.db, logs, the archive tree)
- **Writes:** 2026/STATUS.md and 2026/status.html (through stats.py); logs/stats.log (errors)
- **Status:** active (a helper beside long OCR / run_all.sh passes)
- **Rerun:** safe; each pass overwrites the two status files. Runs until stopped.
- **Needs:** bash, python3, nice
- **Related:** tools/pipeline/stats.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
tools/pipeline/stats_loop.sh --help
nohup tools/pipeline/stats_loop.sh >/dev/null 2>&1 &          # refresh 2026/status.html every minute
tools/pipeline/stats_loop.sh /path/to/archive-tree              # another tree
```

Tutorial:

1. Start it in the background when a long OCR pass or run_all.sh starts.
2. Open 2026/status.html; it reloads itself every 30 s.
3. If the page stops changing, read logs/stats.log.
4. Stop it with: pkill -f 'pipeline/stats_loop[.]sh'   (the [.] keeps pkill from matching its own command line)

Source: [pipeline/stats_loop.sh](pipeline/stats_loop.sh)

</details>

<details id="t-tools-pipeline-title-blocks-py"><summary><code>pipeline/title_blocks.py</code> — Read Ward-Beck drawing title blocks, so each drawing can be named and dated from what it says.</summary>

Drawing numbers are [size] <job or model>-<type>-<sheet>, e.g. B 72032-02-001 (job 72032, schematic, sheet 1) or B463-04-024 (M463, layout). Types: 01 functional/block, 02 schematic, 04 layout/outline, 06 component layout. Two modes. `ocr` reads the bottom-right corner (where the title block is) of every drawing image in the archive tree with EasyOCR, in a pool of workers, into table tb_ocr (keyed by SHA-256; images already read are skipped). `parse` reads tb_ocr and every OCR/PDF page that carries DRN/CKD labels, finds number, title, date, drawn / checked / approved / engineer initials and issue, and rebuilds tables title_blocks and people (people.json names the initials; data/wbs_photos_1_001_titleblocks.json readings by eye replace OCR rows). scan_one.py imports parse().

- **Reads:** wbs_timeline.db (files, tb_ocr, pages, documents); the drawing images under ROOT (ocr); people.json; data/wbs_photos_1_001_titleblocks.json
- **Writes:** wbs_timeline.db tables tb_ocr (ocr; adds rows), title_blocks and people (parse; dropped and rebuilt); logs/title_blocks_progress.log (ocr)
- **Status:** active (run_all.sh runs parse; ocr_queue*.sh / final_queue*.sh ran ocr); library (scan_one.py imports parse)
- **Rerun:** safe. ocr only reads images not yet in tb_ocr; parse rebuilds its two tables from scratch each time.
- **Needs:** parse: standard library only. ocr: the OCR venv (easyocr, torch, Pillow); OCR_GPU=1 to use the GPU
- **Related:** tools/pipeline/reread_turned.py, tools/pipeline/build.py, tools/pipeline/scan_one.py, tools/pipeline/people.json

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/title_blocks.py --help
python3 tools/pipeline/title_blocks.py parse tools/pipeline/wbs_timeline.db 2026      # rebuild title_blocks, people
OCR_GPU=1 2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/title_blocks.py ocr         tools/pipeline/wbs_timeline.db 2026 3                                              # OCR new drawings, 3 workers
```

Tutorial:

1. After new drawings are filed in 2026/ (build.py), run `ocr` with the OCR venv; it is long (hours for the
   whole archive) and prints "title blocks i/n"; follow logs/title_blocks_progress.log.
2. Run `parse` (seconds). It prints how many title blocks it parsed and the 15 most frequent initials: check
   the names look like people, not OCR noise; add real people to people.json.
3. Drawings on their side read as nonsense: reread_turned.py reads them again upright, then run `parse` again.
4. The next build.py names files from title_blocks.

Source: [pipeline/title_blocks.py](pipeline/title_blocks.py)

</details>

<details id="t-tools-pipeline-trace-cad-cjs"><summary><code>pipeline/trace_cad.cjs</code> — trace_cad.cjs: turns the tracer's SVGs into CAD files on the command line (DXF, KiCad schematic, DWG).</summary>

GENERATED: an esbuild bundle of 2026/extractors/scripts/traceCadCli.ts + src/traceCad.ts (`npm run build:cad` in 2026/extractors). Edit the TypeScript, not this file; a rebuild replaces this header. Note: build:cad writes to 2026/timelines/, not here; run_all.sh copies the result into tools/pipeline/. For one traced .svg or a folder of them it writes, beside them or in --out DIR, a DXF (--dxf, R12, millimetres by the sheet size letter), a KiCad schematic (--kicad), or by default whichever suits the drawing type (mechanical -> DXF, electrical -> KiCad); with ODAFileConverter on the PATH each DXF also becomes a DWG. --pairs FILE.json takes [[svg, out], ...] and writes each out file (DXF or .kicad_sch by its extension) when the SVG is newer.

- **Reads:** traced SVGs (2026/_traces/*.svg); --pairs JSON
- **Writes:** .dxf / .kicad_sch / .dwg files (beside the SVGs, in --out DIR, or at each pair's path)
- **Status:** library (run by trace_drawings.py with --pairs --dxf; used by tools/module_extras.py)
- **Rerun:** safe: --pairs skips outputs newer than their SVG; otherwise files are overwritten.
- **Needs:** node; ODAFileConverter (optional, for DWG)
- **Related:** tools/pipeline/trace_drawings.py, tools/pipeline/trace_cad.js, tools/pipeline/trace_svg.cjs, tools/module_extras.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
node tools/pipeline/trace_cad.cjs 2026/_traces/abcd1234abcd1234.svg --out /tmp/cad --dxf --kicad
node tools/pipeline/trace_cad.cjs --pairs pairs.json --dxf
```

Tutorial:

1. To change the CAD output, edit 2026/extractors/src/traceCad.ts and run `npm run build:cad` there.
2. Copy 2026/timelines/trace_cad.cjs (and trace_cad.js) into tools/pipeline/ (run_all.sh does this).
3. Try one SVG with --out into a scratch folder and open the DXF / .kicad_sch.

Source: [pipeline/trace_cad.cjs](pipeline/trace_cad.cjs)

</details>

<details id="t-tools-pipeline-trace-cad-js"><summary><code>pipeline/trace_cad.js</code> — trace_cad.js: the tracer's CAD converter for the browser (window.TraceCad), so the viewer can save a traced drawing as DXF / KiCad.</summary>

GENERATED: an esbuild bundle (IIFE, global TraceCad) of 2026/extractors/src/traceCad.ts (`npm run build:cad` in 2026/extractors). Edit the TypeScript, not this file; a rebuild replaces this header. Note: build:cad writes to 2026/timelines/, not here; run_all.sh copies the result into tools/pipeline/. The same code as trace_cad.cjs: parses a traced SVG (outlines, centre lines, blocks, OCR words) and writes DXF R12, a KiCad schematic, and the viewer's other saves: TraceCad.parseTrace, convert, toDxf, toKicadSch, toPdf (vector PDF), toPptx (PowerPoint, through the bundled pptxgenjs and JSZip).

- **Reads:** a traced SVG's text, handed in by trace_overlay.js
- **Writes:** nothing on the server; downloads in the visitor's browser
- **Status:** runtime (served on the site as _catalog/trace_cad.js; copied there by trace_drawings.py and make_site.py)
- **Rerun:** n/a (generated; rebuild with npm run build:cad)
- **Needs:** a browser
- **Related:** tools/pipeline/trace_cad.cjs, tools/pipeline/trace_overlay.js, tools/pipeline/trace_drawings.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
loaded on demand by trace_overlay.js from _catalog/trace_cad.js; then TraceCad.toDxf(TraceCad.parseTrace(svgText))
```

Tutorial:

1. Edit 2026/extractors/src/traceCad.ts; run `npm run build:cad` in 2026/extractors.
2. Copy 2026/timelines/trace_cad.js here (run_all.sh does), node --check it, and run trace_drawings.py to publish.
3. In the viewer, open a traced drawing and save a DXF and a KiCad schematic.

Source: [pipeline/trace_cad.js](pipeline/trace_cad.js)

</details>

<details id="t-tools-pipeline-trace-drawings-py"><summary><code>pipeline/trace_drawings.py</code> — Trace every Ward-Beck drawing into vectors, upright, so the scans can be laid over, searched and turned into CAD.</summary>

For each drawing in extractors/training/drawings.json (make_training.py), one file, _traces/<sha16>.svg, holds its vectors: the ink traced as filled outlines (trace_svg.cjs, the suite's line-art preset), sorted into class "line" (line work), "text" (lettering, inside the OCR word boxes) and "tb" (title block); for mechanical (-03-) and electrical (-01- functional, -02- schematic, -09- wiring) drawings also <g class="cl">, the ink's centre lines (one-pixel skeleton, walked and simplified); data-* on <svg>: number, title, dtype, size letter (A-D) and turn. Functional diagrams (-01-) are block diagrams: their closed boxes are found and kept whole ("block" rects). Where the sheet was read upright, the OCR words go in as <text class="ocr">. PDFs (extractors/training/pages.json) are drawn page by page with pdftoppm and traced the same way, never turned: _traces/<sha16>-p<N>.svg. Beside each drawing goes "<name> (traced).dxf" (a PDF's pages: "<name> p<N> (traced).dxf"), made from the SVG by trace_cad.cjs (DXF R12, mm, LINEs and polylines to 0.01 mm), hard-linked into the folders of its other copies. Only drawings whose picture or turn changed (or VERSION was bumped), and PDFs that changed, are traced again.

- **Reads:** wbs_timeline.db (files, traces, trace_pages); 2026/extractors/training/drawings.json and pages.json; the drawings under 2026/; trace_svg.cjs, trace_cad.cjs, trace_overlay.js, trace_cad.js (this folder); 2026/extractors/node_modules/pdfjs-dist
- **Writes:** 2026/_traces/<sha16>[-p<N>].svg; "<name> (traced).dxf" beside each drawing in 2026/; wbs_timeline.db tables traces and trace_pages; 2026/_catalog/traces/xx.json (256 slices, rewritten whole) read by trace_overlay.js; copies of trace_overlay.js, trace_cad.js and pdf.js into 2026/_catalog/
- **Status:** active (run_all.sh, with the OCR venv python)
- **Rerun:** safe: incremental (traced drawings are skipped); the _catalog/traces slices and the DXFs are rewritten.
- **Needs:** the OCR venv (numpy, Pillow, scikit-image, scipy); node; pdftoppm (poppler); TRACE_JOBS (default 6) worker processes
- **Related:** tools/pipeline/make_training.py, tools/pipeline/trace_svg.cjs, tools/pipeline/trace_cad.cjs, tools/pipeline/trace_overlay.js, tools/pipeline/make_curve_notes.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/trace_drawings.py --help
python3 tools/pipeline/trace_drawings.py tools/pipeline/wbs_timeline.db --dry-run     # how many to trace, nothing written
2026/extractors/ocr_tool/venv-gpu/bin/python tools/pipeline/trace_drawings.py tools/pipeline/wbs_timeline.db
... --limit 20 --only "M463"      # a few drawings whose path contains M463, to try a change
... --no-pdf                      # pictures only
```

Tutorial:

1. make_training.py --detect first (run_all.sh does), so drawings.json / pages.json list the new drawings.
2. --dry-run prints how many drawings and PDF pages are waiting (it only reads the database and the lists).
3. To try a change to the tracer, bump nothing: run with --only <path part> --limit 5 and look at the SVGs in
   2026/_traces/ in the viewer. Bump VERSION only to trace everything again (hours).
4. A full run prints "traced i/n" every 50, then how many filed copies and PDF pages have traces.
5. make_curve_notes.py reads the traces next (run_all.sh does).

Source: [pipeline/trace_drawings.py](pipeline/trace_drawings.py)

</details>

<details id="t-tools-pipeline-trace-overlay-js"><summary><code>pipeline/trace_overlay.js</code> — trace_overlay.js: the drawing tracer's vectors laid over the drawing in the browser, so a scan can be read as a drawing.</summary>

traceLookup(path) finds a file's trace in _catalog/traces/xx.json (1-in-256 slices, FNV-1a of the path, as make_drive_links.py): [sha16, "svg dxf kicad_sch ..."] or null. traceOverlay(pg, path, bar) puts the traced SVG over the picture inside `pg` (position:relative, the picture upright) and its controls in `bar`: show / hide, how strongly, which layers, the CAD downloads; called again (the next page) it replaces the last one, keeping the fader and layers. A PDF is traced page by page: "<file>.pdf#p3" is its page 3, drawn into a canvas with pdf.js; tracePages(path) gives [pages, [traced page numbers]], tracePdfJs() loads pdf.js from _catalog/pdfjs/. The fader runs from the scan as it is to the vector drawing: the traced ink comes in, then the old lettering is covered and the words read on it are typed in its place. The website keeps the traces gzipped (name.gz); they are unpacked here. The CAD files are made here too, from the SVG, by trace_cad.js, loaded the first time one is asked for.

- **Reads:** _catalog/traces/xx.json, _traces/<sha16>.svg(.gz), _catalog/pdfjs/, _catalog/trace_cad.js (by URL, beside it)
- **Writes:** nothing on the server; the page's DOM, and CAD downloads the visitor asks for
- **Status:** runtime (served on the site as _catalog/trace_overlay.js; copied there by trace_drawings.py and make_site.py)
- **Rerun:** n/a (a browser script); edit here, then trace_drawings.py copies it into _catalog/
- **Needs:** a browser with fetch, DecompressionStream and ES modules (pdf.js)
- **Related:** tools/pipeline/trace_drawings.py, tools/pipeline/trace_cad.js, tools/pipeline/wbs_drawings.js, tools/pipeline/make_viewer.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<script src="../_catalog/trace_overlay.js"></script>
traceOverlay(document.querySelector('.pg'), 'Modules/AUDIO/M463/M463 schematic.jpg', bar)
```

Tutorial:

1. Edit this file (tools/pipeline/trace_overlay.js), never the copy in _catalog/.
2. node --check tools/pipeline/trace_overlay.js, then run trace_drawings.py (or copy it by hand) to publish it.
3. Check in the viewer: open a traced drawing, move the fader, toggle layers, save a DXF.

Source: [pipeline/trace_overlay.js](pipeline/trace_overlay.js)

</details>

<details id="t-tools-pipeline-trace-svg-cjs"><summary><code>pipeline/trace_svg.cjs</code> — trace_svg.cjs: the drawing tracer's batch worker, so trace_drawings.py can turn ink-on-paper sheets into layered SVG.</summary>

trace_drawings.py starts it once and feeds it jobs on stdin, one JSON per line: {raw, w, h, out, dtype, text: [[x0,y0,x1,y1], ...], title_block: [x0,y0,x1,y1] | null}, where raw is 1 byte per pixel (0 = ink, 255 = paper, already upright with the scanner's edges cleared). The sheet is traced with the extractor suite's line-art preset (imagetracerjs; finer for -06- / -07- layouts) and every ink path is sorted by where it lies: inside a lettering box -> class "text", inside the title block -> class "tb", the rest -> class "line"; one <path> per class. stdout: one line per job, {out, paths, line, text, tb, bytes} or {out, error}. The raw file is deleted after each job.

- **Reads:** jobs on stdin; each job's raw file; imagetracerjs from 2026/extractors/node_modules
- **Writes:** each job's out SVG (2026/_traces/<sha16>.svg); deletes the raw temp file
- **Status:** library (a worker process started by trace_drawings.py)
- **Rerun:** safe: each job overwrites its own SVG.
- **Needs:** node; npm install in 2026/extractors (imagetracerjs)
- **Related:** tools/pipeline/trace_drawings.py, tools/pipeline/trace_cad.cjs

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
node tools/pipeline/trace_svg.cjs < jobs.jsonl          (trace_drawings.py does this; one JSON job per line)
```

Tutorial:

1. You do not run it by hand: trace_drawings.py starts it. To test a change, run trace_drawings.py with
   --only <path part> --limit 3.
2. If it fails with "Cannot find module", run npm install in 2026/extractors.
3. Look at the SVGs in 2026/_traces/ in the viewer: line work, lettering and title block in their own colours.

Source: [pipeline/trace_svg.cjs](pipeline/trace_svg.cjs)

</details>

<details id="t-tools-pipeline-unzip-all-py"><summary><code>pipeline/unzip_all.py</code> — Unpack every .zip in the archive (once per distinct zip) so its contents can be read and OCR'd.</summary>

Walks ARCHIVE_DIR for .zip files (forum attachments, galleries and compiled output are skipped), hashes each, and unpacks a zip not seen before into OUT_DIR/<first 12 hex of its SHA-256>/; members that would land outside that folder are refused. Old DOS PKZIP methods (shrink / implode) fall back to Info-ZIP's unzip. Every member is listed in table zip_members with its own SHA-256. The archive itself is only read.

- **Reads:** every .zip under ARCHIVE_DIR (WBSps.env); wbs_timeline.db (zip_members)
- **Writes:** OUT_DIR/<sha12>/<members> (data/unzipped in run_all.sh); wbs_timeline.db table zip_members (rows added)
- **Status:** active (run_all.sh, after extract_docs.py; extract_office.py and extract_cad.py then read OUT_DIR)
- **Rerun:** safe: zips already in zip_members are skipped; nothing is deleted.
- **Needs:** standard library only; `unzip` (Info-ZIP) for old PKZIP methods
- **Related:** tools/pipeline/extract_office.py, tools/pipeline/extract_cad.py, tools/pipeline/run_all.sh

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/unzip_all.py --help
python3 tools/pipeline/unzip_all.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline/data/unzipped --dry-run
python3 tools/pipeline/unzip_all.py WBSps.env tools/pipeline/wbs_timeline.db tools/pipeline/data/unzipped
```

Tutorial:

1. run_all.sh runs it once archive_store.py has laid the archive out in WBSps.env.
2. --dry-run lists the zips not yet unpacked (it still hashes each zip, so it reads them all); nothing written.
3. Run it; it prints how many zips and files it unpacked. Re-running unpacks only new zips.
4. Then extract_office.py and extract_cad.py read the unpacked folder (run_all.sh does both).

Source: [pipeline/unzip_all.py](pipeline/unzip_all.py)

</details>

<details id="t-tools-pipeline-wbs-drawings-js"><summary><code>pipeline/wbs_drawings.js</code> — wbs_drawings.js: a wiki page's Drawings gallery, each scan with its traced SVG laid over it, so the drawings read as one set.</summary>

A card is <figure class="dw" data-f="<2026 path>" data-t="<sha16>" data-made="svg dxf kicad_sch" data-rot data-cl data-dxf> inside .wbs-dw (make_wiki.py). The trace is trace_overlay.js's (traceOverlay): each card keeps its control bar hidden and the gallery's own bar drives them all: overlay on / off, the fader from the scan to the vector drawing, the centre lines. A scan that is not on the website is fetched from the archive's Google Drive (wbsOff, drive_lookup.js), or its repo copy in Github.WardBeckSystems; when it can't be, the trace stands alone. Clicking a card opens it large with the full trace controls and the CAD saves; the arrow keys go through them. DXF: the "(traced).dxf" beside the drawing when it is there (the archive), else made here from the SVG (trace_cad.js).

- **Reads:** the page's .wbs-dw figures; the scans, traces and DXFs by URL; window.traceOverlay, window.wbsOff
- **Writes:** nothing on the server; the page's DOM
- **Status:** runtime (served on the site as _catalog/wbs_drawings.js; copied there by make_html.py)
- **Rerun:** n/a (a browser script); edit here, then make_html.py copies it into _catalog/
- **Needs:** a browser; trace_overlay.js and drive_lookup.js loaded before it
- **Related:** tools/pipeline/trace_overlay.js, tools/pipeline/make_wiki.py, tools/pipeline/make_html.py, tools/pipeline/drive_lookup.js

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<script src="../_catalog/drive_lookup.js"></script><script src="../_catalog/trace_overlay.js"></script>
<script src="../_catalog/wbs_drawings.js"></script>      (make_html.py writes these on wiki pages with drawings)
```

Tutorial:

1. Edit this file, never the copy in _catalog/; node --check it.
2. Run make_html.py (or copy it by hand into _catalog/) and open a device page with drawings.
3. Check the gallery bar (overlay, fader, centre lines), a card opened large, and the arrow keys.

Source: [pipeline/wbs_drawings.js](pipeline/wbs_drawings.js)

</details>

<details id="t-tools-pipeline-wbs-live-panel-js"><summary><code>pipeline/wbs_live_panel.js</code> — wbs_live_panel.js: a Ward-Beck module's front panel, live, so a visitor can turn its knobs on the device page.</summary>

Built from OPEN-AIR's controls (libControl: WBS-ELMA knobs, LTP fader, wink and trapezoid buttons, needle VU meter) and laid out by the simulator's panel templates (window.WBS_TPL / wbsTplFor, the same ones wbs_panel.js draws as a CAD line drawing). The intercom / microCOM family gets trapezoid buttons, everything else wink buttons. Each control takes a preset from _catalog/libcontrol/wbs_presets.json (from the OPEN-AIR samples) with its own legend.

- **Reads:** _catalog/libcontrol/wbs_presets.json (by URL, beside it); the div's data-m / data-n / data-cat
- **Writes:** nothing on the server; draws into the div
- **Status:** runtime (served on the site as _catalog/wbs_live_panel.js; copied there by make_html.py)
- **Rerun:** n/a (a browser script); edit here, then make_html.py copies it into _catalog/
- **Needs:** a browser; loaded before it: _catalog/libcontrol/react.js, react-dom.js, libcontrol.js (+ libcontrol.css) and _catalog/wbs_panel.js (for the layouts)
- **Related:** tools/pipeline/wbs_panel.js, tools/pipeline/make_html.py, tools/pipeline/simulator_template.html

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<div class="wbs-live" data-m="M450B" data-n="Program Summing Amplifier" data-cat="SUMMING"></div>
wbsLivePanel(div, {m, n, cat})        draws into the div; every control turns, slides and lights
```

Tutorial:

1. Edit this file, never the copy in _catalog/; node --check it.
2. Run make_html.py and open a module page; flip to the live panel and try a knob, the fader and a key.
3. A wrong layout is the simulator's template (simulator_template.html TPL), not this file.

Source: [pipeline/wbs_live_panel.js](pipeline/wbs_live_panel.js)

</details>

<details id="t-tools-pipeline-wbs-panel-js"><summary><code>pipeline/wbs_panel.js</code> — wbs_panel.js: a Ward-Beck module's front panel drawn as a CAD line drawing, live in the page, from the simulator's layouts.</summary>

The layouts are the simulator's own (TPL and tplFor): make_html.py fills them in at the TPL marker comment below, from simulator_template.html when it copies this file into _catalog/, so the panel here, on the index and in the simulator always agree: faceplate, screws, badge, then each control in order down the strip (knobs, switches, buttons, fader, meter). It also exposes the layouts as window.WBS_TPL / window.wbsTplFor for wbs_live_panel.js. This source file is not loadable as it is: TPL is only defined once the marker is filled in.

- **Reads:** the svg's data-m / data-n / data-cat
- **Writes:** nothing on the server; draws into the <svg>
- **Status:** runtime (served on the site as _catalog/wbs_panel.js, written by make_html.py with TPL filled in)
- **Rerun:** n/a (a browser script); edit here, then make_html.py writes the _catalog/ copy
- **Needs:** a browser
- **Related:** tools/pipeline/wbs_live_panel.js, tools/pipeline/make_html.py, tools/pipeline/simulator_template.html, tools/engineering/make_index.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<svg class="wbs-panel" data-m="M450B" data-n="Program Summing Amplifier" data-cat="SUMMING"></svg>   drawn on load
wbsPanel(svg, {m: code, n: name, cat: category})                                                     draws into an <svg>
```

Tutorial:

1. Edit this file, never _catalog/wbs_panel.js (make_html.py rewrites it). Keep the TPL marker comment.
2. node --check tools/pipeline/wbs_panel.js, then run make_html.py.
3. Check a module page and the index margin panels (tools/engineering/make_index.py loads it too).

Source: [pipeline/wbs_panel.js](pipeline/wbs_panel.js)

</details>

<details id="t-tools-pipeline-wbs-pinout-py"><summary><code>pipeline/wbs_pinout.py</code> — Draw a device's pinout and connections as plain SVG (no script), so every device page can show how to wire it.</summary>

pinout: the connector as Ward-Beck drew it in its rear views, a column of contacts per side, lettered A-Z (no G I O Q) on the left, numbered 1-22 on the right, each with the signal its documents give it, coloured by kind; a contact no page names is an empty dotted slot, drawn but never labelled. connections: the module as a block, inputs on the left, outputs and buses on the right, power above, ground and control below; then the jobs / consoles, sub-assemblies and modules it is drawn with, linked. Confidence is drawn on every contact: high (RTO-144 sheet, a connector-layout page) solid; medium (rear-view drawing rows, a sentence of the manual) half-filled; low (a schematic call-out) dashed; variant (a sibling model's pins) faded and dashed. make_wiki.py calls pinout_parts(), compose(), connections_svg(), evidence_rows() and wy(), and writes the drawings to Engineering/IO/<CODE>.pinout.svg and <CODE>.connections.svg.

- **Reads:** Engineering/IO/<CODE>.pins.json (made by make_io.py), passed in by the caller
- **Writes:** nothing when imported (returns SVG text); run on its own, the pinout SVG of one pins.json
- **Status:** library (imported by make_wiki.py); also a command-line preview
- **Rerun:** safe: pure functions.
- **Needs:** standard library only
- **Related:** tools/pipeline/make_wiki.py, tools/pipeline/make_io.py, tools/pipeline/wbs_spice.js

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/wbs_pinout.py --help
python3 tools/pipeline/wbs_pinout.py 2026/Engineering/IO/M463.pins.json --dry-run   # count the contacts, no SVG
python3 tools/pipeline/wbs_pinout.py 2026/Engineering/IO/M463.pins.json OUT.svg     # draw the pinout
```

Tutorial:

1. To check how one device's pinout will look, run it on its pins.json and open the SVG in a browser.
2. Wrong signals are a data problem: fix the readings (make_io.py, the RTO-144 sheets), not the drawing.
3. Colours follow KIND (the wbs_spice.js palette); keep them in step with the site's other drawings.
4. make_wiki.py draws every device's pinout and connections on its next run.

Source: [pipeline/wbs_pinout.py](pipeline/wbs_pinout.py)

</details>

<details id="t-tools-pipeline-wbs-reels-js"><summary><code>pipeline/wbs_reels.js</code> — wbs_reels.js: a wiki page's pictures as two slide shows in the margins, so a page's photos play beside its text.</summary>

The pictures are the page's Pictures grid (.thumbs, make_html.py): alternately into the left and the right reel (wide screens only). Each reel plays by itself; back to the first, back one, stop / play, on one; the strip of small pictures under it picks any one. Clicking the picture opens it in the viewer. A picture that is not on the website is fetched from the archive's Google Drive (drive_lookup.js), and one the rotation audit turns is shown upright. In the grid itself: resting the pointer on a picture fetches its neighbours ahead of time, and after a long rest (2.5 s) opens it full screen; the arrow keys go through them; moving off, Esc or a click beside it closes it.

- **Reads:** the page's .thumbs grid; each picture's note (.md) by URL; drive_lookup.js
- **Writes:** nothing on the server; the page's DOM
- **Status:** runtime (served on the site as _catalog/wbs_reels.js; copied there by make_html.py)
- **Rerun:** n/a (a browser script); edit here, then make_html.py copies it into _catalog/
- **Needs:** a browser; drive_lookup.js loaded before it
- **Related:** tools/pipeline/make_html.py, tools/pipeline/drive_lookup.js, tools/pipeline/wbs_drawings.js

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<script src="../_catalog/drive_lookup.js"></script><script src="../_catalog/wbs_reels.js"></script>
```

Tutorial:

1. Edit this file, never the copy in _catalog/; node --check it.
2. Run make_html.py and open a wiki page with pictures on a wide screen.
3. Check both reels play, the strip picks, and the 2.5 s rest opens full screen.

Source: [pipeline/wbs_reels.js](pipeline/wbs_reels.js)

</details>

<details id="t-tools-pipeline-wbs-scan-js"><summary><code>pipeline/wbs_scan.js</code> — wbs_scan.js — the photocopier's scanner bar, passing down the paper as the reader scrolls down to it.</summary>

Binder pages (.page, the index): each sheet is scanned once, when it first comes into view. One long sheet (.sheet, the wiki and status pages): each time the reader has scrolled down most of a screen, the bar sweeps the part of the sheet that has just come into view. Off when the reader asks for reduced motion. Also on every page: the LIKE.AUDIO link, always in the bottom right corner, and in the top right a coffee cup (paypal.me/APKaudio) that gives a little shake when the reader stops moving the pointer. And the letterhead (the index's): the Ward-Beck mark, "WBSps.ca Archive", where the records come from, at the top of every sheet of paper that does not already carry it.


- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tables: a short code in the first column stays whole (10-001, AMS4-BOTTOM no longer break at their hyphens) — shared page script, every page

Source: [pipeline/wbs_scan.js](pipeline/wbs_scan.js)

</details>

<details id="t-tools-pipeline-wbs-spice-js"><summary><code>pipeline/wbs_spice.js</code> — wbs_spice.js: each wiki device page draws its module live as a SPICE subcircuit on the typed sheet, so its signal path can be tried.</summary>

In the spirit of the Balanced Audio engine (spice-view.js, floating-meters.js): the netlist is generated from the drawing's current values, every probe maps to a SPICE node, and the meters read those probes. With RTO-144 data (Engineering/RTO-144/<code>/<code>.rto144.json): the module is a subcircuit symbol with its balanced audio pairs on the edge connector (pin numbers), power rails above and logic below; inside, an ideal model: generator -> R_IN (the RTO line-in impedance) -> [60-x input transformer] -> ideal E gain stage -> [70-x output transformer] -> R_OUT per leg -> the rated load, with a VU meter (0 VU = +4 dBu) and a dBu / V readout on each output. Without RTO data: the connection graph (boards, transformers and sub-assemblies it is made of; modules, consoles and jobs it is in).

- **Reads:** <script type="application/json" class="wbs-spice-data"> next to <div class="wbs-spice"> on the page
- **Writes:** nothing on the server; draws into the div
- **Status:** runtime (served on the site as PAGES/wbs_spice.js; make_wiki.py writes it there from this file)
- **Rerun:** n/a (a browser script); edit here, then make_wiki.py writes PAGES/wbs_spice.js
- **Needs:** a browser
- **Related:** tools/pipeline/make_wiki.py, tools/pipeline/make_html.py, tools/pipeline/make_io.py, tools/pipeline/wbs_pinout.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
<div class="wbs-spice"></div><script type="application/json" class="wbs-spice-data">{...}</script>
<script src="wbs_spice.js"></script>          (make_wiki.py / make_html.py write these on device pages)
```

Tutorial:

1. Edit this file, never PAGES/wbs_spice.js; node --check it.
2. Run make_wiki.py and make_html.py, then open a device page with RTO-144 data (and one without).
3. Change the generator level and check the VU meters and dBu readouts follow.

Source: [pipeline/wbs_spice.js](pipeline/wbs_spice.js)

</details>

<details id="t-tools-pipeline-xlsx-read-py"><summary><code>pipeline/xlsx_read.py</code> — Read .xlsx workbooks without openpyxl, so the pipeline can read spreadsheets with the standard library alone.</summary>

read(path) opens the workbook as the zip it is, takes the shared strings, follows workbook.xml.rels to each sheet, and yields (sheet_name, rows) with each row a list of cell strings (blank cells as ''; empty rows left out). Formulas give their cached values. Run on its own it prints a workbook's sheets as pipe-separated rows.

- **Reads:** one .xlsx file
- **Writes:** nothing (prints to the screen when run on its own)
- **Status:** library (imported by extract_office.py and make_parts.py)
- **Rerun:** safe: read-only.
- **Needs:** standard library only
- **Related:** tools/pipeline/extract_office.py, tools/pipeline/make_parts.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/pipeline/xlsx_read.py --help
python3 tools/pipeline/xlsx_read.py BOOK.xlsx              # every sheet, its rows separated by " | "
python3 tools/pipeline/xlsx_read.py BOOK.xlsx --rows 10    # the first 10 rows of each sheet

from xlsx_read import read
for name, rows in read('BOOK.xlsx'): ...
```

Tutorial:

1. To see what the pipeline will read from a workbook, run it on the file and look at the rows.
2. A sheet that comes out empty or shifted usually has merged cells or inline rich text: check it in a
   spreadsheet program before blaming the parser.
3. Keep read(path) as it is: extract_office.py and make_parts.py depend on its (name, rows) shape.

Source: [pipeline/xlsx_read.py](pipeline/xlsx_read.py)

</details>

### tools/engineering/

<details id="t-tools-engineering-build-kicad-libraries-py"><summary><code>engineering/build_kicad_libraries.py</code> — KiCad symbol libraries for every Ward-Beck module, laid out to the KiCad Library Convention, for the site.</summary>

Reads each module from the pipeline database (code, category, year, name, documentation sections), adds its pins from the site's RTO-144 sheets (Engineering/RTO-144/*/*.rto144.json) and I/O files (Engineering/IO/*.pins.json, *.io.json), and lays out one symbol per module by KLC rules: 2.54 mm grid, inputs left, outputs right, power on top, grounds at the bottom, functional groups apart, standard properties (Reference, Value, Footprint, Datasheet, Manufacturer, Category, Year, Power, Impedance). It writes one library per module, one per category, an RTO-144 library, a master library of all modules, the symbol catalogue the site's generator (kicad.html) reads, and the KICAD folder's index page.

- **Reads:** tools/pipeline/wbs_timeline.db (modules, sections); Engineering/RTO-144/*/*.rto144.json; Engineering/IO/*.pins.json and *.io.json (all at the site root)
- **Writes:** Engineering/KICAD/<CODE>.kicad_sym, WBS_<CATEGORY>.kicad_sym, WBS_RTO144_Modules.kicad_sym, WBS_All_Modules.kicad_sym, index.html; Engineering/WBS_All_Modules.kicad_sym; Engineering/RTO-144/WBS_Modules.kicad_sym and <CODE>/<CODE>.kicad_sym (where that folder exists); _catalog/wbs_symbols.js
- **Status:** active (the site's KiCad library pages; each module repo's own symbol family comes from tools/symbol_synth.py)
- **Rerun:** safe, regenerates every file listed above. Overwrites Engineering/KICAD/index.html, which later commits edited by hand (link fixes 2026-11-27 to 2026-12-06): compare with `git log -- Engineering/KICAD/index.html`.
- **Needs:** standard library only (sqlite3)
- **Related:** tools/symbol_synth.py, tools/kicad_checks.py, tools/engineering/make_rto144.py, kicad.html

- **Did:** 7 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/build_kicad_libraries.py --help
python3 tools/engineering/build_kicad_libraries.py --dry-run     # count modules and symbols, list the files, write nothing
python3 tools/engineering/build_kicad_libraries.py               # write every library, the catalogue and the index
```

Tutorial:

1. Run it after the pipeline database or the RTO-144 / IO files change (tools/engineering/make_rto144.py first).
2. Start with --dry-run: check the module count and the category count look right.
3. Run it, then `git diff --stat Engineering/KICAD _catalog/wbs_symbols.js` and put back any hand edits to
   Engineering/KICAD/index.html that the rerun lost.
4. Open kicad.html?m=<CODE> and Engineering/KICAD/index.html in a browser to check a symbol or two.

Source: [engineering/build_kicad_libraries.py](engineering/build_kicad_libraries.py)

</details>

<details id="t-tools-engineering-convert-boards-py"><summary><code>engineering/convert_boards.py</code> — Every PCB in an archive folder converted to KiCad, with top and bottom renders and a summary per board.</summary>

It walks a source folder (read-only) for .PCB and .BRD files and groups identical files by SHA-256, so each board is converted once and every copy's path is recorded. Tango-PCB Plus ASCII boards go through tango2kicad.py, with the best-matching Tango .NET netlist from the same project folder (its parts must agree with the board's on reference and footprint); Eagle XML boards go through KiCad's own Eagle importer; P-CAD 2002 binary and unknown files are listed as skipped. Each board is named from its own documents (titles.py: the scan databases' title blocks first, then the netlist header). kicad-cli draws the renders. At the end it runs link_subassemblies.py to link each board to its SUBASSEMBLY.SA14-nnn repo.

- **Reads:** <source folder> (*.PCB, *.BRD, *.NET, read-only; default: the ENGINEERING.RD-H-Drive clone, the H-drive engineering files, found with tools/wbs_home.py); the Engineering repo's Scans/*/scans.db (title blocks, from scan_ingest.py), via tools/wbs_home.py
- **Writes:** <output>/<board>/ (<stem>.kicad_pcb, <stem>-top.svg, <stem>-bottom.svg, README.md, board.json, <stem>.convert.json), <output>/boards.json, <output>/index.html; then link_subassemblies.py's edits. Default output: Engineering/PCB at the site root.
- **Status:** active (last full run made Engineering/PCB: 66 boards, from WBSps.env/WBSps Engineering from H drive, now gone; the H-drive files are in the private ENGINEERING.RD-H-Drive repo, the default source. Its board masters (Wbsps - MASTERS, SA14-XXX) were since moved beside their conversions in the SUBASSEMBLY.SA14-nnn repos, so the repo now holds 3 boards: a full rerun needs those repos as the source too, see Tutorial 1)
- **Rerun:** rewrites every board folder it converts, boards.json and index.html. Engineering/PCB/index.html has later hand edits (wbs_scan.js version stamp, 2026-12-06): check `git diff Engineering/PCB` after a run.
- **Needs:** KiCad 9 (kicad-cli, and its pcbnew Python module for Eagle boards); tools/engineering/tango2kicad.py, titles.py
- **Related:** tools/engineering/tango2kicad.py, tools/engineering/titles.py, tools/engineering/link_subassemblies.py, tools/engineering/scan_ingest.py, tools/make_subassemblies.py

- **Did:** 7 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/convert_boards.py --help
python3 tools/engineering/convert_boards.py --dry-run                 # ENGINEERING.RD-H-Drive: each board, format, netlist, name
python3 tools/engineering/convert_boards.py [SOURCE [OUTPUT]]         # convert, render, index, link sub-assemblies
```

Tutorial:

1. The source defaults to the ENGINEERING.RD-H-Drive clone (python3 -c "import sys; sys.path.insert(0, 'tools');
   import wbs_home; print(wbs_home.repo_dir('ENGINEERING.RD-H-Drive'))"). To rebuild all 66 boards, pass a folder
   that also holds copies of the SUBASSEMBLY.SA14-nnn repos' boards (os.walk does not follow links). It is only read.
2. Run with --dry-run: check the board count (66 last time) and that the names look like drawing titles.
3. Run it (several minutes: one KiCad process per board). Each line shows format, board name and a tick or why not.
4. Check `git diff --stat Engineering/PCB`, open Engineering/PCB/index.html, and put back any hand edits lost.

Source: [engineering/convert_boards.py](engineering/convert_boards.py)

</details>

<details id="t-tools-engineering-link-subassemblies-py"><summary><code>engineering/link_subassemblies.py</code> — Each converted board linked to its sub-assembly's repo, and each sub-assembly's repo to its boards.</summary>

It reads which boards belong to which SUBASSEMBLY.SA14-nnn repo (tools/subassemblies.json, from make_subassemblies.py) and writes the link both ways: into each board's board.json and README.md and under its card on the boards' index, and into each sub-assembly repo's README "## Boards" list, as links to the boards' pages on the site. It only rewrites a file whose text changes, and prints each file it changes.

- **Reads:** tools/subassemblies.json; Engineering/PCB/<board>/board.json, README.md; Engineering/PCB/index.html; each SUBASSEMBLY.SA14-nnn repo's README.md (found with tools/wbs_home.py)
- **Writes:** Engineering/PCB/<board>/board.json ("subassembly": {sa, title, repo, url}); Engineering/PCB/<board>/README.md (a "Sub-assembly:" line under the title, to the repo on GitHub); Engineering/PCB/index.html (the SA14-nnn under each board's card); <SA repo>/README.md (its boards linked)
- **Status:** active (written 2026-12-06; convert_boards.py runs it after it rewrites the boards)
- **Rerun:** safe and idempotent: the old links are taken out and written again; unchanged files are not touched
- **Needs:** standard library only
- **Related:** tools/make_subassemblies.py, tools/engineering/convert_boards.py, tools/pipeline/folder_index.py, tools/wbs_home.py

- **Did:** 2 commits, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills; 2026-12-06: PCB boards ↔ sub-assembly repos: each board's page, README and card link its SUBASSEMBLY.SA14-nnn repo; each repo's boards link their pages

Usage:

```sh
python3 tools/engineering/link_subassemblies.py --help
python3 tools/engineering/link_subassemblies.py --dry-run     # name each file it would change
python3 tools/engineering/link_subassemblies.py               # write the links both ways
```

Tutorial:

1. Run it after tools/make_subassemblies.py changes tools/subassemblies.json, or after convert_boards.py (which
   already calls it).
2. Run --dry-run first; "missing board folder" lines name boards in the JSON with no folder in Engineering/PCB.
3. Run it, then commit the site files and, in each sub-assembly repo that changed, its README.md.
4. tools/pipeline/folder_index.py shows the board.json link on each board's page.

Source: [engineering/link_subassemblies.py](engineering/link_subassemblies.py)

</details>

<details id="t-tools-engineering-make-catalog-py"><summary><code>engineering/make_catalog.py</code> — The site's search: a catalogue of every archive file, and search.html that searches it in the browser.</summary>

It walks the site folder and writes one record per file: path, name, kind, size, section, category, model, year, thumbnail, original path and search text. The text comes from the file's .md note (beside it, or in a module's OCR/ folder, as tools/module_layout.py says), or from the file itself for .md / .yaml / .json / .txt / .cir / .csv. Notes and other sidecars are not catalogued themselves. Thumbnails (320 px JPEG) are made for images and PDF first pages, in a pool of worker processes, and only rebuilt when the source is newer. Model names come from the pipeline database.

- **Reads:** every file under the site folder (default: the WBSps.ca root; skips _catalog, _previews, timelines, node_modules, …, and at the top site/, 2026/ and tools/); _previews/manifest.json; tools/pipeline/wbs_timeline.db (modules.name, read-only)
- **Writes:** _catalog/catalog.json (every record with its text); _catalog/catalog.js (the records without text, as window.WBS_CATALOG); _catalog/text/NN.js (the text in 32 slices, loaded once someone types); _catalog/thumbs/*.jpg; search.html
- **Status:** active (the root catalogue was last built 2026-10-23, from 2026/ as the site)
- **Rerun:** safe. catalog.js and text/NN.js are only rewritten when they change; thumbnails only when stale. search.html is rewritten: tools/pipeline/page_chrome.py adds its skin and page script, so run that after this.
- **Needs:** pdftoppm (poppler-utils) and Pillow for thumbnails (not needed with --no-thumbs)
- **Related:** tools/module_layout.py, tools/pipeline/page_chrome.py, tools/pipeline/make_viewer.py (uses the thumbnails)

- **Did:** 7 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/make_catalog.py --help
python3 tools/engineering/make_catalog.py --dry-run                  # walk and count the files, write nothing
python3 tools/engineering/make_catalog.py [SITE] [--no-thumbs] [--jobs N]   # write the catalogue and search.html
```

Tutorial:

1. Run it after files are added to or moved in the site. It walks every clone under WBSps.ca/Github.WardBeckSystems
   that sits inside the site folder, so a full run is long: try --dry-run first to see the count.
2. Use --no-thumbs for a quick text-only refresh; --jobs N sets the thumbnail workers (default 2).
3. Then run `python3 tools/pipeline/page_chrome.py . --only search.html --dry-run` (and without --dry-run) to give
   search.html its skin and page script back.
4. Open search.html, type a model number (M124) and check the cards and thumbnails.

Source: [engineering/make_catalog.py](engineering/make_catalog.py)

</details>

<details id="t-tools-engineering-make-index-py"><summary><code>engineering/make_index.py</code> — The archive's front page, index.html: a typed index of every model, styled as a 1970s Ward-Beck manual.</summary>

A black vinyl binder with a typed spine card; inside, typewritten letter pages on paper (the "binder" family that tools/pipeline/page_chrome.py tags and wbs_skin.css leaves on its own typed paper). Page 1 is the contents and the category index with page numbers, page 2 the about sheet, then one sheet per category (28 typed lines a sheet, long categories run on to "continued" sheets): the console models first, then the modules by category, the transformers and the products by series. Each row: the model number (a link to its home, or <span class="mn"> when it has none), its name (or its family's) and its PDF, the sub-assemblies, boards and transformers it uses, the consoles and jobs it was built into, and its year as YYYY|n (n = YYYY - 1967). A find box searches the rows. Every fact comes from data: modules one row per module repo (MODULES.<CAT>.<M>-<Function>, found by tools/wbs_home.py), in its repo's category; linked to the repo's page; its PDF the best one in the clone (manual, then data sheet) products the database's models of the product series (8200 SERIES, METERING, PODS …), linked to a page of their own under Engineering/ if the site has one, else to their folder <code>/ in a PRODUCTS.* repo consoles the database's CONSOLE models, linked to their CONSOLE.MODEL.<code> repo on GitHub, plus the hand-listed consoles of index_extra.json (R2K) transformers the registers' 60-n / 70-n / 80-n items and the modules each was built into every row name and year (modules), parts used (reg_used), consoles / jobs and documents naming it (job_modules, mentions) from the pipeline database; checked traced front panels from _catalog/panels/ about sheet the counts of models and categories; Files: the database's files catalogued under the listed models

- **Reads:** tools/pipeline/wbs_timeline.db (read-only: modules, reg_items, reg_used, job_modules, mentions, files); the clones in WBSps.ca/Github.WardBeckSystems (tools/wbs_home.py: MODULES.* repos, the top folders of the PRODUCTS.* repos at HEAD, every PDF in them); git ls-files Engineering/; PAGES/ (which pages exist); _catalog/panels/<code>.svg; tools/engineering/index_extra.json (the contents list, the about text, the R2K consoles and the few facts no other data holds); WBS_Logo.svg; THANKS.md; tools/pipeline/wbs_scan.js and wbs_skin.css (their version stamps, as tools/pipeline/page_chrome.py writes them)
- **Writes:** index.html at the site root (or --out); only when it changed. Nothing with --dry-run or --check
- **Status:** active; reproduces the root index.html (2026-12-06) from data. Not run by tools/pipeline/run_all.sh
- **Rerun:** safe: the page is written fresh from the data each time, and left alone when nothing but the date would change. "Issued" is the day the page last changed, so --check stays quiet from one day to the next
- **Needs:** standard library only; git (the PRODUCTS.* folders, the Engineering pages)
- **Related:** tools/wbs_home.py, tools/pipeline/page_chrome.py, tools/pipeline/make_registers.py (reg_items, reg_used), tools/pipeline/make_mentions.py, tools/engineering/make_catalog.py (search.html), tools/qc_links.py

- **Did:** 12 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/make_index.py --help
python3 tools/engineering/make_index.py --dry-run           # build the page, report its counts, write nothing
python3 tools/engineering/make_index.py --check             # exit 1 when index.html differs from what it would write
python3 tools/engineering/make_index.py                     # write index.html
python3 tools/engineering/make_index.py --out /tmp/i.html   # write it somewhere else
```

Tutorial:

1. Change the data, not the page: a module's name or year in the pipeline database, a module's category by moving
   its repo (tools/recategorize_modules.py), a product's home by giving it a <code>/ folder in its PRODUCTS.* repo,
   a contents line or a console without a repo in tools/engineering/index_extra.json.
2. Run --dry-run: it prints the counts of models, categories and sheets, and whether index.html would change.
3. Run it, then `git diff --stat index.html`, look at the page (node tools/screenshot.mjs --serve . --out
   /tmp/index.png /index.html) and check its links (python3 tools/qc_links.py index.html).
4. Commit index.html with explicit paths. Before a push, --check tells whether someone edited the page by hand
   (exit 1): carry such an edit into the data or into this script, never into the page.

Source: [engineering/make_index.py](engineering/make_index.py)

</details>

<details id="t-tools-engineering-make-rto144-py"><summary><code>engineering/make_rto144.py</code> — RTO-144 connection sheets for every module in the RTO-144 jumper calculator workbook.</summary>

It reads each module row of the workbook's Database tab (rear connector pins, audio ports with polarity and pads, bus sends and returns, power rails, jumpers, logic), drops exact duplicates, and replaces the rows that are known wrong with the pinouts read from the original drawings (rto144_verified.yaml). Rows holding only the calculator's 44-contact P2 template are marked as placeholders. Each module gets a drawing sheet (rear connector, I/O diagram, pin tables), its data as JSON / YAML / Markdown and a KiCad symbol; an index lists them all.

- **Reads:** the jumper calculator workbook (Database tab; default: the Engineering repo's RTO-144/"19xx - RTO-144 - Module RTO-144 Jumper calculator.xlsx", found with tools/wbs_home.py); tools/engineering/rto144_verified.yaml
- **Writes:** <output>/<CODE>/: "<CODE> - RTO-144 Connections.html" (and .pdf with --pdf), connector.svg, io.svg, <CODE>.rto144.json / .yaml / .md, <CODE>.kicad_sym; <output>/WBS_Modules.kicad_sym; <output>/index.html. Default output: Engineering/RTO-144 at the site root.
- **Status:** active (Engineering/RTO-144 was last generated 2026-10-22; the workbook got its home in the Engineering repo, RTO-144/, on 2026-12-06, from the untracked 2026/Products/RTO/RTO-144/)
- **Rerun:** safe, rewrites every file above. index.html gets its skin and page script from tools/pipeline/page_chrome.py afterwards (the 2026-12-06 version stamp is that tool's).
- **Needs:** openpyxl, PyYAML; google-chrome for --pdf
- **Related:** tools/wbs_home.py, tools/engineering/rto144_verified.yaml, tools/engineering/build_kicad_libraries.py, tools/pipeline/page_chrome.py

- **Did:** 7 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/make_rto144.py --help
python3 tools/engineering/make_rto144.py --dry-run                    # read the workbook, count modules, write nothing
python3 tools/engineering/make_rto144.py [WORKBOOK.xlsx [OUTPUT]] [--pdf]   # write the sheets (PDFs with --pdf)
```

Tutorial:

1. When a pinout is checked against a drawing, add it to tools/engineering/rto144_verified.yaml (its source too).
2. Run with --dry-run: check the module count and the placeholder count.
3. Run it (add --pdf for printable sheets; one headless Chrome per module, slow).
4. Run tools/engineering/build_kicad_libraries.py (it reads these .rto144.json files), then page_chrome.py on
   Engineering/RTO-144, and open Engineering/RTO-144/index.html.

Source: [engineering/make_rto144.py](engineering/make_rto144.py)

</details>

<details id="t-tools-engineering-panel-tpl-js"><summary><code>engineering/panel_tpl.js</code> — Module panel layouts for the index's margin simulator: the controls each kind of Ward-Beck module shows.</summary>

TPL maps a module kind (input, eq, comp, sum, select, monitor, meter, da, amp, osc, psu, logic, intercom) to a one-line description and its controls (switches, knobs with range and unit, buttons, a fader); tplFor(m) picks the layout for a model from its name and category. The helpers below it (dbToLin, toDbu, the audio-graph state) are the start of the simulator's own code. It is a fragment, not a page script: make_index.py reads it as text into PANEL_TPL (or takes the same block from timelines/simulator_template.html when that file exists, to stay in step with the simulator).

- **Reads:** nothing (data and small helpers)
- **Writes:** nothing
- **Status:** library (read by tools/engineering/make_index.py; the index page no longer includes PANEL_TPL, so it is currently unused: neither index.html nor 2026/index.html contains tplFor)
- **Rerun:** n/a
- **Needs:** a browser (inlined into a page script); node --check to test the syntax
- **Related:** tools/engineering/make_index.py

- **Did:** 6 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
node --check tools/engineering/panel_tpl.js
```

Tutorial:

1. To change a module kind's controls, edit its TPL entry: [type, id, LABEL, default, min, max, unit].
2. Keep it in step with the simulator (timelines/simulator_template.html), which make_index.py prefers.
3. Run node --check, then make_index.py --dry-run.

Source: [engineering/panel_tpl.js](engineering/panel_tpl.js)

</details>

<details id="t-tools-engineering-scan-ingest-py"><summary><code>engineering/scan_ingest.py</code> — OCR, tag, plot and propose a home for every file in an unsorted folder, with a contact sheet to review it.</summary>

It reads every file of a source folder (read-only) and gets its text by type: images by EasyOCR (grey, at most 2200 px, plus the bottom-right title-block crop on drawings); PDFs from their text layer or OCR at 150 dpi; .docx from its XML; WordPerfect through LibreOffice; EPS/PS through Ghostscript then OCR; WPG/CDR through LibreOffice PDF then OCR; HPGL .plt through its own renderer then OCR; DXF from its TEXT/MTEXT entities; listings and sources as text; DWG, OrCAD and other binaries as printable strings. It reads each title block (titles.py) and tags the file with device codes, drawing numbers, jobs, years and a kind, then proposes a home: a module code from the pipeline database's `modules` table or a job number from `jobs`, helped by a drawing-number register learned from the files already filed in the archive tree. Confidence: manual > high > medium > low > none. OCR runs in a pool of worker processes at nice 19.

- **Reads:** <source folder> (read-only); the archive tree given by --archive (default 2026/): its timelines/wbs_timeline.db (modules, jobs), timelines/projects.json, and Modules/, Products/, Consoles/ for the drawing-number register; <out>/assignments.json (homes set by hand on the contact sheet)
- **Writes:** <out>/scans.db (table scans: text, tags, kind, proposed home, confidence, reasons; table meta); <out>/ocr/<rel>.ocr.json (OCR with boxes); <out>/render/<rel>.svg (HPGL plots); <out>/thumbs/ (320 px); <out>/index.html (contact sheet grouped by proposed home; assign homes by hand there and export assignments.json). The one run kept is the Engineering repo's Scans/wbsPS-NOT-UPLOADED (1,047 files, source "wbsPS-NOT UPLOADED", now the RECOVERY.WBSPS-Not-Uploaded repo).
- **Status:** active (convert_boards.py reads its scans.db title blocks)
- **Rerun:** safe and resumable: files whose SHA-256 is unchanged are skipped (unless assigned by hand); --retag rebuilds tags, titles and index.html from the stored text without OCR.
- **Needs:** the EasyOCR venv (public/extractors/ocr_tool/venv/bin/python), Pillow, PyMuPDF; LibreOffice (soffice), Ghostscript (gs) for those types
- **Related:** tools/engineering/titles.py, tools/engineering/convert_boards.py, tools/engineering/make_catalog.py

- **Did:** 6 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/scan_ingest.py --help
public/extractors/ocr_tool/venv/bin/python -I tools/engineering/scan_ingest.py SRC OUT --dry-run   # count, write nothing
public/extractors/ocr_tool/venv/bin/python -I tools/engineering/scan_ingest.py SRC OUT [--archive 2026] [--workers 2] [--limit N]
python3 tools/engineering/scan_ingest.py SRC OUT --retag                                            # no OCR: tags and index
```

Tutorial:

1. Put OUT inside the Engineering repo: WBSps.ca/Github.WardBeckSystems/Engineering/Scans/<name> (convert_boards.py
   looks there for title blocks).
2. Run with --dry-run to see how many files go to OCR; try --limit 20 first on a new folder.
3. Run it with the EasyOCR venv; it can be stopped and run again, it resumes.
4. Open OUT/index.html, assign homes by hand, save assignments.json into OUT, and run again (or --retag).
5. File the scans into their repos; then make_catalog.py takes them into the search.

Source: [engineering/scan_ingest.py](engineering/scan_ingest.py)

</details>

<details id="t-tools-engineering-tango2kicad-py"><summary><code>engineering/tango2kicad.py</code> — Convert one Tango-PCB Plus V2.02 ASCII board (.PCB) to KiCad (.kicad_pcb).</summary>

It parses the Tango records (BOARD, COMP, PAD, LINE, ARC, VIA, TEXT, POLY) and builds the board through KiCad's own pcbnew API, so the result opens in KiCad 9. Tango units are mils with Y up; KiCad's Y runs down, so Y is flipped about the board's workspace. Layers: 0 top copper, 1 bottom copper, 8 top silk, 9 bottom silk, the edge layer (default 14) becomes Edge.Cuts, and every other layer N goes to a KiCad User layer so nothing is lost. Components come first; pads, lines, arcs and text that carry a component id join that component's footprint (pads of no component go to a footprint "H"). With --net, the nets of a Tango netlist ([ref footprint value] / (net ref,pin ...)) are put on the pads, but only when at least 60% of the netlist's pins land on the board (an older revision's netlist is left off).

- **Reads:** <board.PCB> (Tango-PCB Plus ASCII); the --net netlist (.NET)
- **Writes:** <out folder>/<board>.kicad_pcb and <board>.convert.json (source, layers used, counts, net match); prints the summary
- **Status:** active (run by tools/engineering/convert_boards.py for each Tango board)
- **Rerun:** safe, overwrites the two files in the out folder
- **Needs:** KiCad 9's pcbnew Python module (the system python3 where KiCad is installed)
- **Related:** tools/engineering/convert_boards.py

- **Did:** 6 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/tango2kicad.py --help
python3 tools/engineering/tango2kicad.py BOARD.PCB OUTDIR                       # board only
python3 tools/engineering/tango2kicad.py BOARD.PCB OUTDIR --net BOARD.NET [--edge-layer 14]
```

Tutorial:

1. Usually run through convert_boards.py, which finds the netlist and names the folder. Run it by hand for one board.
2. Open the .kicad_pcb in KiCad 9; check Edge.Cuts outlines the board. If the outline landed on a User layer, run
   again with --edge-layer set to the Tango layer that holds it (see tango_layers_used in the .convert.json).
3. Check nets.applied and pins_matched in the .convert.json: false means the netlist did not fit.

Source: [engineering/tango2kicad.py](engineering/tango2kicad.py)

</details>

<details id="t-tools-engineering-titles-py"><summary><code>engineering/titles.py</code> — Read a WBS drawing title block (or a document's heading) into drawing number, device, title and type.</summary>

The OCR text of a title block (or, for a document, its best heading among the first 40 lines) is cleaned of Ward-Beck boilerplate (company name, address, DRN/CKD/SCALE labels), words split by OCR are joined again against a vocabulary (the system word list plus title-block words), and digits read as letters inside model numbers are repaired. The text keeps the title block's wording and capitals. It finds the drawing number (14-302-01-003, also written B 14 306 06 001), the device (a known code first, then anything shaped like one: M441M, IKR-10A, SA14-307, POD 7) and the document type (SCHEMATIC, COMPONENT LAYOUT, FRONT PANEL, ...), and makes a display name from them: info = title_info(text, title_block, rel, codes) info['display_name'] -> '14-302-01-003 · IKR-10A · INTERCOM KEY CONTROL & AUDIO · FUNCTIONAL'

- **Reads:** /usr/share/dict/words (once, at import, if present); the text it is given
- **Writes:** nothing (run on its own, it prints what it reads from a text file)
- **Status:** library (imported by tools/engineering/scan_ingest.py and convert_boards.py)
- **Rerun:** safe; no side effects
- **Needs:** standard library only
- **Related:** tools/engineering/scan_ingest.py, tools/engineering/convert_boards.py

- **Did:** 6 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: _tools moved to the site's tools/engineering (WBSps.ca): everything that builds the site lives in tools/; 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did

Usage:

```sh
python3 tools/engineering/titles.py --help
python3 tools/engineering/titles.py OCR.txt [--title-block TB.txt] [--rel "path/as/filed.pdf"]   # print the fields
```

Tutorial:

1. In code: `from titles import title_info, safe_filename, drawing_numbers, DWG_RE` (put tools/engineering on
   sys.path). codes maps each upper-case or hyphen-free device code to its canonical form.
2. To test a reading by hand, save the OCR text to a file and run this script on it; check dwg_no, device and title.
3. A new OCR misreading: add the word to VOCAB, the label to BOILER or STRIP, or the prefix to PART_REFS, and
   rerun scan_ingest.py --retag to apply it to the stored scans.

Source: [engineering/titles.py](engineering/titles.py)

</details>

### tools/simulation/

<details id="t-tools-simulation-abs1-panel-extract-py"><summary><code>simulation/abs1_panel_extract.py</code> — ABS-1 panel artwork for the device simulator (abs1.js), lifted from the line art in the ABS-1 manual.</summary>

The ABS-1 has no 2016 "SILK (CURVE)" PDF and no product photos in the archive, and its silkscreen source ABS1SS.CDR (CorelDRAW 5, 1998) only half-converts with libcdr (the drill crosshairs and bars come through, the text does not). The same artwork is printed as clean vector line art on page 1 of "ABS-1 Manual PDF.pdf" (2002), with callout leader lines on top. It renders that page at 600 dpi (pdftoppm), crops the front and rear panels, removes the thin callout leaders (a morphological opening; only long thin removed fragments are deleted, so thin text strokes stay) and their arrowheads, redraws the two panel outlines the leaders crossed, and writes black-ink and white-ink transparent PNGs. The crop boxes, arrowheads and outlines are hand-measured for this one page. Control positions in abs1.js were checked against the ABS1SS.CDR drill crosshairs.

- **Reads:** "ABS-1 Manual PDF.pdf" page 1 (default: in the PRODUCTS.BITBUDDY repo, ABS1 - #Master/ABS1 - Bit Spitter - #Engineering/, found with tools/wbs_home.py)
- **Writes:** OUTDIR/abs1-front-black.png, abs1-front-white.png, abs1-rear-black.png, abs1-rear-white.png (default OUTDIR: PRODUCTS.BITBUDDY/SIMULATION/assets/); SCRATCH/man600-1.png (the 600 dpi render, reused if present)
- **Status:** one-off (done by 2026-11-12: the ABS-1 panel PNGs, now in PRODUCTS.BITBUDDY SIMULATION/assets/)
- **Rerun:** safe, overwrites the four PNGs; the boxes only fit this manual page
- **Needs:** pdftoppm (poppler-utils), numpy, scipy, Pillow
- **Related:** tools/simulation/silk_extract.py, tools/simulation/make_previews.js, tools/sim_home.py

- **Did:** 3 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/simulation/abs1_panel_extract.py --help
python3 tools/simulation/abs1_panel_extract.py                              # the default manual, assets and scratch
python3 tools/simulation/abs1_panel_extract.py MANUAL.pdf OUTDIR SCRATCH    # explicit paths (the old form)
```

Tutorial:

1. Only needed again if the art must be redone (another dpi, other ink levels).
2. Run it; it prints the front and rear image sizes. SCRATCH keeps the 600 dpi page, so later runs are quick.
3. Check the four PNGs over the panel colour in the simulator (siumulation.html, plugin abs1), then commit them in
   PRODUCTS.BITBUDDY.

Source: [simulation/abs1_panel_extract.py](simulation/abs1_panel_extract.py)

</details>

<details id="t-tools-simulation-build-catalog-js"><summary><code>simulation/build_catalog.js</code> — The device simulator's plugin catalogue, siumulation-plugins/plugins.js, rebuilt from _manifest.json and the plugins.</summary>

For each product in siumulation-plugins/_manifest.json it finds the plugin in its device's repository (<dir><file>, dir = that repo's SIMULATION/ folder as the site serves it; tools/sim_home.py writes it). A "ready" plugin is run in a sandbox (node:vm, with a stand-in DOM and SIM API) to collect what it registers with SIM.register(): name, product, year, summary, highlights, footnotes, depth and tabs. Errors (no register call, a crash, an id mismatch) are recorded on the entry and printed.

- **Reads:** siumulation-plugins/_manifest.json; each ready plugin <repo>/SIMULATION/<id>.js
- **Writes:** siumulation-plugins/plugins.js (window.SIM_CATALOG and window.SIM_PLUGIN_FILES)
- **Status:** active (run after tools/sim_home.py dirs, and after a plugin changes its name, summary or tabs)
- **Rerun:** safe, rewrites plugins.js
- **Needs:** Node 18+ (no packages)
- **Related:** tools/sim_home.py, tools/simulation/make_previews.js

- **Did:** 3 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
node tools/simulation/build_catalog.js --help
node tools/simulation/build_catalog.js --dry-run     # load every plugin, print the counts and errors, write nothing
node tools/simulation/build_catalog.js               # rewrite siumulation-plugins/plugins.js
```

Tutorial:

1. After adding a plugin: add its entry to _manifest.json (id, file, repo, folder, family, tier, status) and run
   python3 tools/sim_home.py dirs to fill in "dir".
2. Run with --dry-run; fix any "ERROR <id>" line (usually a missing file or no SIM.register call).
3. Run it, open siumulation-index.html and siumulation.html?plugin=<id>, then node tools/simulation/make_previews.js <id>.

Source: [simulation/build_catalog.js](simulation/build_catalog.js)

</details>

<details id="t-tools-simulation-dms-mpasm-py"><summary><code>simulation/dms-mpasm.py</code> — A minimal MPASM-compatible assembler for the DMS-1 front-panel PIC sources (PIC16C73B / PIC16F73).</summary>

It assembles exactly what the DMS1V100-V102 sources use: #INCLUDE (a P16xxx processor header becomes the built-in SFR table), MACRO/ENDM without parameters, EQU, ORG, RES, END, ERRORLEVEL/LIST (ignored), case-insensitive symbols (/c-), decimal default radix (/rdec), and 0x.., B'..', D'..', ..H numbers, over the 35 PIC16 instructions, in two passes. The Asm object holds the result: code (address -> 14-bit word), refs (address -> source file and line), labels and ram (RAM symbols). Given an Intel HEX file, it compares the words and lists any differences. The DMS simulator (PRODUCTS.DMS SIMULATION/dms.js) runs the firmware assembled this way; its V102 result matches the MPLAB backup DMS1V101.BKX word for word (1094 words, 0 differences).

- **Reads:** <source folder>/<main .asm> and its includes; optionally an Intel HEX (.hex / .BKX) to compare
- **Writes:** nothing (prints the word count, last address, RAM use, and the differences against the hex)
- **Status:** one-off (done 2026-11-12: assembled DMS1V100-V102 for the DMS simulator, dms.js); kept to re-check them
- **Rerun:** safe, read-only
- **Needs:** standard library only; the sources (PIC VERSIONS/Dms1v100..Dms1v102 of the archive folder "#DMS #SERIES/XXX - DMS - #OBSOLETE #Archive") are NOT IN ANY REPO and nowhere on this disk (searched 2026-12-06: 2026/, every clone under WBSps.ca/Github.WardBeckSystems incl. the stale WBSps.ca clone, git history). Get them from the archive drive; their home is the DMS-1's repo, PRODUCTS.DMS (e.g. DMS1/PIC VERSIONS/).
- **Related:** tools/simulation/build_catalog.js, tools/sim_home.py

- **Did:** 4 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
python3 tools/simulation/dms-mpasm.py --help
python3 tools/simulation/dms-mpasm.py FOLDER MAIN.asm                 # assemble, print a summary
python3 tools/simulation/dms-mpasm.py FOLDER MAIN.asm BACKUP.BKX      # and compare with a hex backup
```

Tutorial:

1. Point it at one firmware version's folder (e.g. Dms1v102) and its main .asm.
2. Give the MPLAB hex backup from the same folder as the third argument: "diffs 0" means the assembly is exact.
3. For other uses, load the file with importlib (its name has a hyphen) and read Asm(folder, main).run().code,
   .refs, .labels and .ram.

Source: [simulation/dms-mpasm.py](simulation/dms-mpasm.py)

</details>

<details id="t-tools-simulation-make-previews-js"><summary><code>simulation/make_previews.js</code> — Preview pictures for siumulation-index.html: one PNG per ready plugin, its front panel as the simulator draws it.</summary>

For each "ready" plugin in siumulation-plugins/plugins.js it opens siumulation.html?plugin=<id>#<tab> in headless Chrome (DevTools protocol over Node's own WebSocket, a random debug port and a fresh profile, nothing to install), seeks to mid-second so meters and displays are lit, hides the header, transport and tabs, and photographs the largest panel drawing in the view (an <svg> or <img>, trying the first four tabs; failing those, a canvas or the first card), at most 720 px wide. A preview newer than its plugin file is skipped unless --force.

- **Reads:** siumulation-plugins/plugins.js; siumulation.html and each plugin <repo>/SIMULATION/<id>.js (by file://)
- **Writes:** <repo>/SIMULATION/<id>.png beside each plugin, in its device's repository
- **Status:** active (run after a plugin's drawing changes; the index shows the PNG on the product's card)
- **Rerun:** safe; only missing or stale previews are drawn unless --force
- **Needs:** Node 22+ (its own fetch and WebSocket); google-chrome or chromium
- **Related:** tools/simulation/build_catalog.js, tools/sim_home.py

- **Did:** 3 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
node tools/simulation/make_previews.js --help
node tools/simulation/make_previews.js --dry-run [id ...]   # list the previews it would draw, start nothing
node tools/simulation/make_previews.js [id ...] [--force]   # no ids: every ready plugin
```

Tutorial:

1. Run node tools/simulation/build_catalog.js first, so plugins.js knows the plugin and its tabs.
2. Run with --dry-run to see which previews are missing or stale.
3. Run it (about 2-3 s a plugin). "with nothing to show" lists plugins with no panel drawing to photograph.
4. Look at the PNGs, then commit them in each device repo (they sit in its SIMULATION/ folder).

Source: [simulation/make_previews.js](simulation/make_previews.js)

</details>

<details id="t-tools-simulation-silk-extract-py"><summary><code>simulation/silk_extract.py</code> — Cut real panel silkscreen out of a Ward-Beck "... SILK (CURVE).pdf" for the device simulator.</summary>

The 2016|49 drafting sets (#ARTWORK #DA #2016) print each panel face as a separate ink separation (e.g. POD33-M1 GREEN, POD33-M1 WHITE, POD33-M2 WHITE) between crop marks, in black ink, with purple dashed guide lines over the top. It renders the PDF at 200 dpi on a transparent background (pdftocairo), keeps the black ink and drops the purple guides (re-filling ink the guides crossed), crops each separation between the crop marks you give, recolours it to its real ink colour and saves a transparent PNG. Stack the PNGs for one face over the panel colour in the plugin's SVG; image pixels are the SVG units, so place controls on the artwork's drill crosshairs.

- **Reads:** one "... SILK (CURVE).pdf" (in the device's repo, found with tools/wbs_home.py)
- **Writes:** OUTDIR/<name>.png for each NAME:BOX:COLOUR given (the device repo's SIMULATION/assets/); --marks writes nothing
- **Status:** active (made the <device>-front-green / -white / -rear-white PNGs now in each repo's SIMULATION/assets/)
- **Rerun:** safe, overwrites the named PNGs
- **Needs:** pdftocairo (poppler-utils), numpy, Pillow
- **Related:** tools/simulation/abs1_panel_extract.py, tools/simulation/make_previews.js, tools/sim_home.py

- **Did:** 3 commits, 2026-12-04 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
python3 tools/simulation/silk_extract.py --help
python3 tools/simulation/silk_extract.py "POD33-FRONT&REAR-SILK (CURVE).pdf" --marks     # print the crop marks
python3 tools/simulation/silk_extract.py "POD33-FRONT&REAR-SILK (CURVE).pdf" OUTDIR         pod33-front-green.png:268,109,1972,421:52,168,83         pod33-front-white.png:268,641,1972,952:240,240,236         pod33-rear-white.png:268,1146,1972,1457:240,240,236
```

Tutorial:

1. Find the PDF in the device's repo (`python3 -c "import sys; sys.path.insert(0,'tools'); import wbs_home;
   print(wbs_home.repo_dir('PRODUCTS.PODS'))"`) under its #ARTWORK #DA #2016 folder.
2. Run with --marks: it prints the rows and columns of the crop marks (pixels at 200 dpi).
3. For each separation give name.png:x0,y0,x1,y1:r,g,b (the box between its marks; the ink's colour).
   OUTDIR is the repo's SIMULATION/assets/.
4. Open the PNGs, then place them in the plugin's SVG and check the controls sit on the drill crosshairs.

Source: [simulation/silk_extract.py](simulation/silk_extract.py)

</details>

### tools/shuffler_sidecars/

<details id="t-tools-shuffler-sidecars-core-py"><summary><code>shuffler_sidecars/core.py</code> — Shared helpers for the WBS - DATA SHUFFLER sidecar generator (run.py) and its extractors.</summary>

Keywords by frequency (part-number-like tokens weighted up, stop words dropped), a short summary from the first sentences of the text, paragraph splitting, a capped text reader that tolerates any encoding, a binary sniffer, and cli(), the command line every extractor offers to try it on one file. It also states the contract every extractor in extractors/ follows (below). Extractor contract (extractors/<family>.py) ------------------------------------------ `extract` returns a dict; every key is optional: Extractors must never modify or execute the file, must not import heavy modules at top level unless installed, and must finish quickly (core kills a file after TIMEOUT seconds and falls back to the generic extractor).

- **Reads:** only the files handed to it
- **Writes:** nothing
- **Status:** library (imported by tools/shuffler_sidecars/run.py and every extractors/*.py)
- **Rerun:** n/a; no side effects
- **Needs:** standard library only
- **Related:** tools/shuffler_sidecars/run.py, tools/shuffler_sidecars/extractors/ EXTS = {'pdf', ...}          # lowercase extensions (no dot) this module handles; # use '' for files with no extension NAMES = {'makefile', ...}    # optional: lowercase exact file names handled def extract(path: str) -> dict kind        'document' | 'source' | 'data' | 'binary' type        human description, e.g. 'Verilog HDL source' title       document title if known meta        list of (label, value) facts, e.g. [('Pages', 12), ('Author', 'X')] summary     str: set this only if the format has a better summary than the automatic one (e.g. a header comment). Otherwise core builds one. keywords    list[str]: extra keywords to put first (part numbers, module names) paragraphs  list of str | {'heading': str}: the FULL text in reading order, one paragraph per item. Headings like {'heading': 'Page 3'}. functions   list of dicts: {'name','kind','line','signature','doc', 'params': [(name, type/dir, note)], 'returns': str, 'calls': [names]} outline     list of str | {'heading': str}: other structure (modules, ports, sheets, archive entries ...) rendered as a list code_lang   language tag used for signature code fences ('c','verilog','vhdl'...) notes       list[str]: caveats ('No text layer - needs OCR', 'truncated' ...)

- **Did:** 3 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
cd tools/shuffler_sidecars && python3 -c "import core; print(core.keywords(open('core.py').read()))"
cd tools/shuffler_sidecars && python3 -m extractors.pdf FILE.pdf        # any extractor, through core.cli()
```

Tutorial:

1. A new file family: add extractors/<family>.py with EXTS (and NAMES), extract(path) returning the dict below,
   and at the end `if __name__ == '__main__': core.cli(extract, __doc__)`.
2. Try it on one file with python3 -m extractors.<family> FILE, then on a sample with run.py test --ext ... .
3. Keep extractors read-only and quick: run.py stops one after 120 s and uses the generic reader.

Source: [shuffler_sidecars/core.py](shuffler_sidecars/core.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-init-py"><summary><code>shuffler_sidecars/extractors/__init__.py</code> — The sidecar extractors, one module per file family; run.py loads each and core.py states their contract.</summary>


- **Did:** 3 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Source: [shuffler_sidecars/extractors/__init__.py](shuffler_sidecars/extractors/__init__.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-asm-py"><summary><code>shuffler_sidecars/extractors/asm.py</code> — Sidecar text for assembly sources, compiler and assembler listings, linker scripts and maps, and firmware images.</summary>

Assembly, compiler/assembler listings, linker scripts/maps and firmware images. Handles: PIC MPASM, Atmel AVR (Atmel asm + ImageCraft ICCAVR compiler output), 8051, ADI SHARC / ADSP-21xx / Blackfin, GNU as / ARM / XMOS, IAR; listings (.lis/.lst); linker maps (GNU, MPLINK, XC8, ADI) plus doxygen image maps and Xilinx/Quartus text reports that share the .map extension; linker scripts (.ld/.lds/.ldf/.icf/.xcl/.lk); Intel HEX and Motorola S-records; and the non-assembly look-alikes that share these extensions in the archive (Altera AHDL .inc prototypes, Xilinx/Altera .sym schematic symbols, ImageCraft .src project lists, IAR C-SPY .mac macro files).

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** standard library only; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.asm --help
cd tools/shuffler_sidecars && python3 -m extractors.asm FILE.asm          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext asm --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/asm.py](shuffler_sidecars/extractors/asm.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-csource-py"><summary><code>shuffler_sidecars/extractors/csource.py</code> — Sidecar text for C-family and other high-level sources: each function with its signature, comment, parameters and calls.</summary>

C-like and high-level source extractor: C/C++ (incl. preprocessed .i), Java, C#, JavaScript, IDL, Arduino/Processing sketches, Visual Basic (classic + .NET), Python. Produces a per-function breakdown (name, kind, line, signature, doc, params, returns, calls), an outline (includes, #define constants, types, globals, classes, pragmas), a cleaned header-comment summary and keywords. Parsing strategy (C family): comments, strings and preprocessor directives are masked to spaces (same length, newlines kept) so offsets line up with the original; braces/semicolons are then scanned scope by scope. Doc comments and signatures are taken from the original text.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** standard library only; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.csource --help
cd tools/shuffler_sidecars && python3 -m extractors.csource FILE.c          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext c --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/csource.py](shuffler_sidecars/extractors/csource.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-eda-cad-py"><summary><code>shuffler_sidecars/extractors/eda_cad.py</code> — Sidecar text for PCB, schematic and mechanical-CAD files: the design's parts, nets, layers and labels, not raw dumps.</summary>

PCB / EDA / mechanical-CAD extractor for the WBS - DATA SHUFFLER sidecars. Detects by content (extensions in this archive are ambiguous), then pulls the meaningful design content rather than raw dumps: Altium Designer SchDoc / SchLib / PcbDoc / PcbLib (OLE), ASCII SchDoc, PrjPcb, PrjPcbStructure, OutJob, *Preview thumbnails, LDP / RUL / APR / DRR / annotation text reports P-CAD / ACCEL binary .pcb/.sch/.p01/.s01 (best-effort strings), ACCEL_ASCII .pcb/.sch/.net, pick-and-place, BOM Tango / Protel Tango-PCB ASCII, Tango/Protel [ ] ( ) netlists OrCAD Capture .dsn (OLE) best-effort parts / labels CAM Gerber RS-274-D/X, Excellon NC drill, IPC-D-356 netlist, Altium EIA binary drill, CAM350/Autoview job files Mechanical DXF (text, layers, extents), DWG (version + recovered strings), DWF, STEP header, HPGL plot labels Artwork CorelDRAW .cdr (version + text objects) Misc look-alikes ICCAVR .dp2 dependency lists, Xilinx .asy symbols and XML schematics, Altera SignalTap .stp, XMOS .xn ...

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** olefile for Altium and OrCAD OLE files (optional: without it those fall back to strings); the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.eda_cad --help
cd tools/shuffler_sidecars && python3 -m extractors.eda_cad FILE.schdoc          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext schdoc --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/eda_cad.py](shuffler_sidecars/extractors/eda_cad.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-fpga-project-py"><summary><code>shuffler_sidecars/extractors/fpga_project.py</code> — Sidecar text for FPGA project, constraint, script and schematic-symbol files: devices, pins, sources, settings.</summary>

FPGA project / constraint / script / schematic-symbol files. Altera Quartus II & MAX+PLUS II (qsf qpf qip qdf qar sdc tcl bsf bdf gdf tdf vwf scf acf fit hif mif cdf jdi ppf), Xilinx ISE / CORE Generator (ucf ncf pcf xdc xco cgp cgc xise gise ise prj xst spl tfi xaw ipf cpj), ModelSim (mpf mti do), Lattice lpf, plus a few P-CAD/Gerber/report formats that share these extensions in the archive (bsm bss bst tsm tss apr apr_lib sta) and misc binaries (qpw qws rlf).

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** standard library only; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.fpga_project --help
cd tools/shuffler_sidecars && python3 -m extractors.fpga_project FILE.qsf          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext qsf --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/fpga_project.py](shuffler_sidecars/extractors/fpga_project.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-misc-py"><summary><code>shuffler_sidecars/extractors/misc.py</code> — Sidecar text for archives, Java bytecode, images, audio and video, build and shell scripts, and files with no extension.</summary>

Misc extractor: archives, Java bytecode, images, audio/video, build/shell scripts and files without an extension. Everything is read in place and in memory only: archives are listed from their central directory / headers (never extracted to disk), media files only have their headers parsed, and nothing is ever executed.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** Pillow for image facts (optional); other families' extractors for archive members it hands on; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.misc --help
cd tools/shuffler_sidecars && python3 -m extractors.misc FILE.zip          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext zip --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/misc.py](shuffler_sidecars/extractors/misc.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-office-py"><summary><code>shuffler_sidecars/extractors/office.py</code> — Sidecar text for office documents and spreadsheets: Word, RTF, WordPerfect, PowerPoint, Excel, CSV, Access and more.</summary>

Office documents and spreadsheets. Word (.doc/.dot/.wbk via catdoc, .docx/.docm XML), RTF (own stripper), WordPerfect 5/6+ (.wpd, own best-effort decoder), PowerPoint (.ppt via catppt, .pptx XML), Excel (.xls via xlrd, .xlsx/.xlsm via openpyxl), CSV, SYLK (.slk), Outlook .msg (olefile), Access .mdb (own Jet3/Jet4 reader), OpenDocument (.odt/.ods), Works (.wps). Formats are sniffed from the file's magic bytes, not trusted from the extension: in this archive many .xls are really xlsx, some .doc are RTF or WordPerfect, .slk are Gerber silkscreen layers, .dot are Graphviz graphs and .msg are Synplify log files.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** catdoc and catppt (old Word and PowerPoint), xlrd (.xls), openpyxl (.xlsx), olefile (.msg, OLE); each optional; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.office --help
cd tools/shuffler_sidecars && python3 -m extractors.office FILE.doc          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext doc --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/office.py](shuffler_sidecars/extractors/office.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-pdf-py"><summary><code>shuffler_sidecars/extractors/pdf.py</code> — Sidecar text for PDFs: every page's text in reading order, running headers and footers dropped.</summary>

PDF extractor (PyMuPDF / fitz). Per page: a {'heading': 'Page N'} followed by the page's text blocks in reading order, one paragraph per block. Hyphenated line breaks are joined, ordinary wrapped lines become spaces, table-like blocks of short lines keep their line breaks. Running headers/footers repeated on most pages are dropped.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** PyMuPDF (fitz); the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.pdf --help
cd tools/shuffler_sidecars && python3 -m extractors.pdf FILE.pdf          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext pdf --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/pdf.py](shuffler_sidecars/extractors/pdf.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-textdocs-py"><summary><code>shuffler_sidecars/extractors/textdocs.py</code> — Sidecar text for plain text, markup, logs, reports and config files, typed by their content.</summary>

Text, markup, logs, reports and config files. HTML (generic, Doxygen, Javadoc, Altium DRC, Xilinx/Altera generated pages), XML (typed by root element; Ant targets become functions), MD5 lists, INI-style config / properties, tool reports and build logs (tool, version, device, error/warning counts, status), plain text, Altium *Preview files.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** standard library only; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.textdocs --help
cd tools/shuffler_sidecars && python3 -m extractors.textdocs FILE.txt          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext txt --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/textdocs.py](shuffler_sidecars/extractors/textdocs.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-verilog-py"><summary><code>shuffler_sidecars/extractors/verilog.py</code> — Sidecar text for Verilog and SystemVerilog: modules with ports and parameters, functions, tasks, blocks, instances.</summary>

Verilog / SystemVerilog extractor. Breaks a Verilog-family file into modules (ports + parameters), functions, tasks, always/initial blocks and submodule instances. Recognises tool-generated files (Quartus MegaWizard wrappers, Synplify/Quartus VQM netlists, Xilinx sch2hdl .vf schematics, CORE Generator .veo templates) and summarises them.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** standard library only; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.verilog --help
cd tools/shuffler_sidecars && python3 -m extractors.verilog FILE.v          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext v --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/verilog.py](shuffler_sidecars/extractors/verilog.py)

</details>

<details id="t-tools-shuffler-sidecars-extractors-vhdl-py"><summary><code>shuffler_sidecars/extractors/vhdl.py</code> — Sidecar text for VHDL: entities, architectures, processes, functions, components, packages, signals, instances.</summary>

VHDL extractor: entities, architectures, processes, functions/procedures, components, packages; libraries, signals, constants, types, instances. Also handles tool-generated VHDL (Altera MegaWizard / IP Toolbench, Quartus .cmp component files, Xilinx CORE Generator .vho templates, sch2hdl .vhf and netgen netlists). Non-VHDL .cmp files (Eagle/Gerber component-side plots and anything else) are detected by content and fall back to plain text.

- **Reads:** the one file it is given, read-only and in memory (never executed, never extracted to disk)
- **Writes:** nothing (run.py writes the sidecar from the dict extract() returns; see core.py for its keys)
- **Status:** one-off (done 2026-11-12: loaded by tools/shuffler_sidecars/run.py for the extensions in EXTS, for the WBS - DATA SHUFFLER sidecars; that folder is not in any repo)
- **Rerun:** safe; no side effects
- **Needs:** standard library only; the input, WBS - DATA SHUFFLER, is not in any repo nor on this disk
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/run.py

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
cd tools/shuffler_sidecars && python3 -m extractors.vhdl --help
cd tools/shuffler_sidecars && python3 -m extractors.vhdl FILE.vhd          # print what it reads, as JSON
python3 tools/shuffler_sidecars/run.py test --ext vhd --limit 30           # sample sidecars into preview/
```

Tutorial:

1. To improve how a file reads, run this module on it and look at the JSON (paragraphs, functions, outline).
2. Change the parser, run it again, then run.py test --ext <the extensions> on a sample and read preview/.
3. Keep it read-only and quick (run.py falls back to the generic reader after 120 s).

Source: [shuffler_sidecars/extractors/vhdl.py](shuffler_sidecars/extractors/vhdl.py)

</details>

<details id="t-tools-shuffler-sidecars-run-py"><summary><code>shuffler_sidecars/run.py</code> — Write a <file>.md sidecar beside every file in WBS - DATA SHUFFLER, so each file can be searched and read as text.</summary>

Pass 1 (hash) takes the SHA-256 of every file into hashes.tsv, so each sidecar can list the identical copies elsewhere. Pass 2 (write) runs, for each file, the extractor that handles its extension or name (extractors/*.py, see core.py for the contract; a generic text-or-binary reader otherwise, also when an extractor fails or takes over 120 s) and writes the sidecar: summary and keywords, file facts (type, modified date as YYYY|n, size, SHA-256, identical copies, the extractor used), functions with signatures, parameters and calls, the structure, and the full text. Files run in a pool of worker processes. It never overwrites a .md it did not write (it marks its own); a clash gets <file>.sidecar.md. Test mode writes a sample into a preview folder instead of the archive.

- **Reads:** every file under the archive folder (default: WBS - DATA SHUFFLER at the WBSps.ca root; --root to change); tools/shuffler_sidecars/hashes.tsv
- **Writes:** hash: tools/shuffler_sidecars/hashes.tsv; write: <file>.md beside every file in the archive, and write_log.tsv (files that failed); test: <out>/<rel>.md and <out>/_test_log.tsv (default out: preview/)
- **Status:** one-off (done 2026-11-12: hashed 321,742 files and wrote 321,744 sidecars in 357 s, no failures). The archive folder is no longer on this machine (it was beside the repo root; the Google Drive copy is "wbsPS-NOT UPLOADED/WBS - OFFICIAL data shuffler")
- **Rerun:** safe: sidecars it wrote are rewritten, hand-written .md files are never touched. hash rewrites hashes.tsv.
- **Needs:** python3; extractors use PyMuPDF (pdf), openpyxl / python-docx / olefile (office) when installed and fall back to the generic reader without them. The input, WBS - DATA SHUFFLER (321,742 files), is NOT IN ANY REPO (checked 2026-12-06: RECOVERY.WBSPS-Not-Uploaded holds other "wbsPS-NOT UPLOADED" drawings, not it; RECOVERY.APK-Archives holds only Drive shortcuts, WBS - DATA SHUFFLER.gsheet and WBS_DATA_SHUFFLER_2016/)
- **Related:** tools/shuffler_sidecars/core.py, tools/shuffler_sidecars/extractors/

- **Did:** 4 commits, 2026-11-18 to 2026-12-06. Latest — 2026-12-06: Tools: everything that builds the site now in tools/, with a README of what each does and did; 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Usage:

```sh
python3 tools/shuffler_sidecars/run.py --help
python3 tools/shuffler_sidecars/run.py write --dry-run                    # count files per extractor, write nothing
python3 tools/shuffler_sidecars/run.py hash                               # pass 1: hashes.tsv
python3 tools/shuffler_sidecars/run.py write                              # pass 2: every sidecar into the archive
python3 tools/shuffler_sidecars/run.py test --ext v,vhd --limit 30 [--out DIR]   # a sample into DIR (preview/)
```

Tutorial:

1. Put the archive folder back (or pass --root PATH). Run write --dry-run: it lists how many files each extractor
   takes, and any extractor that fails to load.
2. When changing an extractor, run test --ext <its extensions> --limit 30 and read the sidecars in preview/.
3. Run hash, then write (several minutes for 320,000 files on all cores). write_log.tsv lists failures.
4. preview/ is scratch: delete it afterwards.

Source: [shuffler_sidecars/run.py](shuffler_sidecars/run.py)

</details>

### tools/stl/

<details id="t-tools-stl-make-stl-mjs"><summary><code>stl/make_stl.mjs</code> — STL files of the modules: <module repo>/MECHANICAL/<Mxxx>.stl from its <Mxxx>.model.json.</summary>

tools/module_models.py writes a 3-D model description (<Mxxx>.model.json) into each module repo's MECHANICAL/ folder. This builds each one into a mesh with the same builder the site's STL viewer uses (module_model.js, with three.js) and writes it as a binary STL beside the JSON. The module repos are found with tools/wbs_home.py (every clone named MODULES.*, wherever it is nested), never by a hand-built path.

- **Reads:** every MODULES.* clone's MECHANICAL/*.model.json (clones from tools/wbs_home.py repos()); the builder tools/stl/module_model.js (beside this file; the STL viewer 2026/stl.html imports it too)
- **Writes:** <module repo>/MECHANICAL/<Mxxx>.stl
- **Status:** active (run after tools/module_models.py)
- **Rerun:** safe, overwrites the .stl files
- **Needs:** Node 18+, python3 (for tools/wbs_home.py), three.js: cd tools/stl && npm install
- **Related:** tools/stl/module_model.js, tools/module_models.py, tools/wbs_home.py

- **Did:** 3 commits, 2026-11-27 to 2026-12-06. Latest — 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths; 2026-12-06: Tools modernised and catalogued: every tool with a tutorial, --help, the new layout; link QC; skills

Usage:

```sh
node tools/stl/make_stl.mjs --help
node tools/stl/make_stl.mjs --dry-run [Mxxx ...]   # list the STL files it would write, build nothing
node tools/stl/make_stl.mjs [Mxxx ...]             # no module numbers: every module with a model JSON
```

Tutorial:

1. Once: cd tools/stl && npm install (three 0.170.0, from package.json).
2. Run python3 tools/module_models.py first, so each module has its <Mxxx>.model.json.
3. Run with --dry-run, then without; it prints the STL count and the triangles in all.
4. Open an STL (or the site's STL viewer) to check it, then commit the .stl in each module repo.

Source: [stl/make_stl.mjs](stl/make_stl.mjs)

</details>

<details id="t-tools-stl-module-model-js"><summary><code>stl/module_model.js</code> — A module as a 3-D model from its wbs-model/1 JSON (tools/module_models.py): the front panel with the holes and cut-outs its drawing draws, the knobs of its controls, and the PC card (or rack chassis) behind it. The same code makes the STL files (tools/stl/make_stl.mjs, under node) and the STL viewer (2026/stl.html, which imports this file from tools/stl/): three.js is passed in, so neither needs the other's way of loading it.</summary>

buildModule(THREE, model, opts) -> THREE.Group opts: {knobs, body, holes, t, d, segments} toSTL(THREE, object, name) -> ArrayBuffer (binary STL, mm)


- **Did:** 1 commit, 2026-12-06 to 2026-12-06. Latest — 2026-12-06: Tools read their inputs from the repos, not from 2026/ or gone paths

Source: [stl/module_model.js](stl/module_model.js)

</details>

---

© Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca)
