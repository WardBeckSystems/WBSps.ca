# WBSps.ca: everything put away

Goal (Anthony, 2026-11-27): `2026/` emptied, every file in its repository, the site at the root linking them.
No duplicate copies on disk or on the site.

> **Changed 2026-11-27 (user):** "this is where I expect everything to live AND this is where all the sub modules shall live",
> "Products should be phased out … i want WBSps.ca/Github.WardBeckSystems to be the base". Every repo's one local copy is
> its clone in `WBSps.ca/Github.WardBeckSystems/<repo>`, and every submodule is registered there
> (`tools/move_submodules_home.py`). Done: the 382 module repos (was `Products/Modules/<CAT>/<M>`). The pipeline sees them
> as `2026/Modules/<CAT>/<M>` links (`tools/modules_home.py`). Next: Console and Intercom, then the `Products/<SERIES>`
> folders into their `PRODUCTS.*` repos, and then `Products/` is gone. The layout below is superseded where it says `Products/`.

## Target layout

```
WBSps.ca/                        the published site (GitHub Pages serves the root)
  index.html Home.html search.html viewer.html timeline …   site chrome, generated
  Products/
    Modules/<CATEGORY>/<Mxxx>/   submodule -> MODULES.<CAT>.<Mxxx>-<Function>
                                 its index.html = the device page (today PAGES/Mxxx.html)
    <SERIES>/<product>/          submodule -> PRODUCTS.<SERIES> (8200, METERING, MICRO, PODS, OPENGEAR …)
                                 its index.html = the product page (today PAGES/<product>.html)
    Console/                     submodule index -> CONSOLE.* and CONSOLE.MODEL.* (one repo per job)
    Intercom/                    submodule index -> INTERCOM.*, Microcom, Microcom-Simulator
  PAGES/                         wiki pages that are not one device: years, people, series, transformers, registers
  PHOTOS/ DOCUMENTS/ ADVERTISEMENTS/ Engineering/ "WEBSITE HISTORY"/
                                 submodules -> their repos; every .md sidecar beside its picture IN the repo
  tools/                         the whole pipeline: tools/pipeline (was 2026/timelines), tools/engineering
                                 (was Engineering/_tools), tools/ (done 2026-12-06; see tools/README.md)
  WBSps.env/  (gitignored)       pipeline state and private material: _catalog db, _sidecars, _traces,
                                 _previews, _packages, extractors, _inbox, _private
```

`2026/` and `hard drive recovery/` are gone at the end.

## Where each part of 2026/ goes

| 2026/…            | size  | goes to |
|---|---|---|
| Modules (382 submodules) | 63 G | `Products/Modules/<CAT>/<M>` (git mv; same repos) |
| Consoles          | 18 G | CONSOLE.* / INTERCOM.* repos (built 2026-11-27); local copy deleted once verify_repos.py says every file is on GitHub |
| Products          | 2.6 G | PRODUCTS.<SERIES> repos, checked out as `Products/<SERIES>` |
| PAGES             | 67 M | device pages -> each device's own folder (index.html + README.md); the rest -> root `PAGES/` |
| PHOTOS DOCUMENTS ADVERTISEMENTS Engineering "WEBSITE HISTORY" PARTS | | their repos; sidecars moved beside the pictures |
| Premo             | 1.1 G | `Premote` submodule (public) |
| siumulation-plugins, _lib | | root (site code) |
| timelines, data   | | `tools/` (scripts) + `WBSps.env/` (outputs) |
| _catalog _sidecars _traces _previews _packages extractors | 30 G | `WBSps.env/` (state; the site keeps only what pages load) |
| _inbox _private   | 13 G | `WBSps.env/` (never published) |

`hard drive recovery/` (7 G) -> RECOVERY.* repos (3 exist: WBSPS-Documents, -RAW-Photos, -Not-Uploaded);
WBS_DATA_SHUFFLER_2016, Ward-Beck Systems, Downloads_WBS_Assets, APK-WBS_Archives sorted into the module /
product / console repos where a file belongs to one, else RECOVERY.<source>. Private review first:
anything e-mail / personal stays private.

`Engineering/` -> the public `Engineering` repo (CAM, IO, KICAD, ORCAD, PCB, Plots, RTO-144, symbols), with
`Engineering/H drive` (the R&D engineering drive: D2000, D8212F, DK Technology, IKR, IPH, M7XX, PIC files,
Microcom software, RS8216, Word Perfect masters …) as a PRIVATE repo `ENGINEERING.RD-H-Drive`, a private
submodule kept out of the Pages build (private submodules break it).

`2030.env/vst` (C++ VST/CLAP: M402 … M7880, XTM meters, POD22, R6400, Master strip) -> each plugin in its own
module's repo (`<module>/SOFTWARE/vst`), the shared core / clap_wrapper / mxl / standalone in
Ward-Beck-Plugin-Core; the rest of 2030.env (engine, wbs_mxl_host, wbs_shell, web, gantt, presentations)
to its own repo.

`2030.env` is the VST plugin development tree: renamed `Ward-Beck-VST-Plugins`, its own public repo
WardBeckSystems/Ward-Beck-VST-Plugins, a submodule at WBSps.ca/Github.WardBeckSystems/Ward-Beck-VST-Plugins (every submodule lives there: user, 2026-11-27). Each module's plugin
is also linked from that module's repo (SOFTWARE/README), not copied (one copy only).

Duplicates (user, 2026-11-27): when two documents are the same, the newest / best copy stays (pictures:
highest resolution, then sharpest, as audit_images.py) and the old ones go to the desktop Trash
(`gio trash`, restorable), never `rm`. Every sweep is listed in tools/trash_log.csv.

## Finding (2026-11-27): the 2026 pipeline must change first

`2026/timelines/run_all.sh` treats 2026/ as the master copy: build.py re-sorts 2026/{Modules,Products,Consoles,
ADVERTISEMENTS,DOCUMENTS,PHOTOS} from WBSps.env every run (old trees moved aside as _old_*), and make_site.py copies
the result to the root. Since the media went to the repos, the repos are the master. So before anything leaves
2026/: the page generators run with ROOT = the WBSps.ca root (writing in place, the root folders are already
make_site's copy of the same layout), the sorting stages (archive_store view / build.py --apply / make_site copy)
are retired, and 26 tools that say '2026' get one path constant (tools/paths.py). Phase 6 therefore runs as
phase 2; the module move follows it.

Added by the user, 2026-11-27 (evening):
- `ADVERTISEMENTS/` -> its own repo (WardBeckSystems/ADVERTISEMENTS), a submodule.
- `Engineering/ORCAD`: the Renaissance TV console drawings go to their modules (M920, M921, M923, M926 ->
  `<M>/SCHEMATICS/ORCAD/<set>/`), M719 to M719, POD3/4/5/7 to their PODs, SA14-321 / SA14-330 to their
  sub-assemblies.
- Sub-assemblies: every SA (SA14-xxx board assembly) its own repo `SUBASSEMBLY.SA14-xxx-<Function>`,
  collected in `Products/SubAssemblies/` (a submodule index like Console), from PARTS/SUB.ASSEMBLY,
  Engineering/PCB (`14-xxx - SA14-xxx …` boards; boards named for a module or product go to that repo) and
  Engineering/ORCAD.

## Order (each phase ends with the site working, audit_site.py clean, pushed)

1. Console + Intercom submodules -> `Products/` (git mv); `Products/Consoles` retired after
   2026/Consoles notes are scrubbed (no e-mail addresses, banned files left out).
2. Modules -> `Products/Modules`; the 18 tools that say `2026/Modules` and the viewer's `f=Modules/…`
   paths updated; links relinked (a path-move relinker: every link into or out of a moved tree).
3. Device pages generated straight into each device folder (make_wiki / page_chrome write there);
   `PAGES/Mxxx.html` becomes a redirect so old links keep working.
4. Products series -> PRODUCTS.* submodules; product pages into them.
5. PHOTOS / DOCUMENTS / ADVERTISEMENTS / Engineering: sidecars into the repos beside their pictures.
6. Pipeline: make_site.py no longer copies 2026 -> root; generators write in place; state to WBSps.env/.
   **Partly done 2026-12-06** (user: "make index tool can be worked backwards to make the page now ... roll out set";
   "the physical disk to represent the git — no shuffling at commit"). Done:
   - `make_site.py` is the publishing gate only (`configure`, `is_banned`, `PRIVATE_SRC`, `scrub`, `strip_hidden`,
     `public_text`, `publish`); its copy/build main is retired (tools/RETIRED.tsv) and `site/` (the old build copy,
     another history, nothing unique in it) is in the Trash (tools/trash_log.csv). run_all.sh has no copy step.
   - Root mode, each with `--check` (exit 1 on drift), through the gate: `make_index.py` (index.html, earlier),
     `make_sim.py` (simulator.html: identical), `make_viewer.py` (viewer.html: the live hand edits carried into
     viewer_template.html; FILE-TYPES.md/.html; _catalog/folders/), `make_everything.py` (everything.html; its data
     only when WBSps.env is laid out), `folder_index.py . --tree PAGES` (PAGES/index.html).

   Left, and why:
   - **The wiki** (`make_wiki.py` + `make_html.py`: PAGES/*.md|html, Home.*) still writes 2026/. A fresh run against
     the live root (2026-12-06): of 1,428 live .md pages it makes 1,276; 355 live pages are redirects to the module
     repos, 152 it no longer makes come from other tools or older runs (sim_pages.py, internal_parts.py,
     make_console_series_pages.py, the Parts / Engineering / Year sheets); of the pages both have, 141 are identical and 780 differ: 9,320 lines only in their
     links (relink passes moved them into the clones; 8,158 link pairs, 1,235 path rules) and 930 lines of real
     text in 334 pages (the database still has the old module categories, drawing names before [DWG …], console
     folders before their repos). The live .html were relinked apart from their .md (rendering the live .md matches
     5 of 1,073 live .html). Next: (a) the data first — module category from its repo name, file paths from
     _catalog/moved and tools/project_repos.json (a "where does this 2026 path live now" resolver used by flink());
     (b) leave every page another tool or a redirect owns; (c) render .html from the fixed .md; then compare again
     with `make_wiki.py --out` and qc_links.py before any root run.
   - **The timeline** (`make_timeline.py`): the site's timelines/ is moving into its own repo (timelines, another
     session, 2026-12-06); root mode once that home is settled.
   - **The catalogues** pages load (_catalog/drive/, hotspots.js, rotation.js, traces/ + _traces/): their makers
     (make_drive_links.py, hotspots.py, make_rotation.py, trace_drawings.py) still write 2026/_catalog; each needs a
     root mode through `make_site.publish` (the old copy applied strip_hidden / the Drive-ID filter to them).
   - **search.html** (`tools/engineering/make_catalog.py`) already defaults to the root; another session is changing
     it (2026-12-06).
   - State to WBSps.env/: not started.

> **Added 2026-12-06:** Console and Intercom are index repos that home their projects: every CONSOLE.* /
> CONSOLE.MODEL.* clone is checked out inside `CONSOLE/Console/<job folder>` and every INTERCOM.* inside
> `INTERCOM/Intercom/<job folder>` (another session, commit f0a34ea5e; RULEBOOK 1.2). Step 1 above is superseded.
7. hard drive recovery -> repos.
8. `2026/` removed; verify_repos.py: nothing left only on this disk.
