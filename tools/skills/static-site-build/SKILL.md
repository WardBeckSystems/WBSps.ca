---
name: static-site-build
description: Rebuild and publish pages of a generated static site (GitHub Pages) safely — regenerate only what changed from its data with the tool that owns it, keep the shared skin/chrome, check links, then commit and push. Use for WBSps.ca pages (index, wiki sheets, folder pages, engineering/PCB pages, catalogues) or any site whose pages are written by scripts.
---

# Static site build

## The method (generic)

1. **Outputs come from data, by one tool per kind of output.** Never hand-edit a generated page: fix the data or
   the generator, rerun it. If a page *was* hand-edited after its generator last ran, a rerun loses those edits —
   check `git log -- <page>` before rerunning, and carry the edit into the generator.
2. **Scope every run** to the folders you changed. Site-wide passes rewrite thousands of pages (and pages inside
   submodules); snapshot `git diff --name-only` first and revert what you didn't mean to change.
3. **Look at it** (page-screenshot skill) and **test the links** (link-qc skill) before committing.
4. **Every output says what made it** (a generator meta tag or footer line).
5. Commit the pages with the tool change, explicit paths; push the branch the host serves.

## WBSps.ca (`T=/home/anthony/Documents/GitProjects/WBSps.ca/tools`)

- The site **is the repo root** on `main` (GitHub Pages). CI: `.github/workflows/pages.yml` runs
  `$T/pages_build.py _site --max-bytes 1000000 --jobs 16` (the root + every public submodule, files ≤ 1 MB).
- Look: wiki sheets, folder pages and the index binder are **typed paper** (`data-skin="wiki"|"binder"`); the
  dark front-panel skin (`_catalog/wbs_skin.css`, source `$T/pipeline/wbs_skin.css`) dresses only the viewer,
  simulator and drawings.
- Which tool writes what:
  | Page | Tool |
  |---|---|
  | root `index.html` (the binder) | `$T/engineering/make_index.py` (`--check` says if the page drifted; hand facts in `index_extra.json`) |
| `PAGES/Module-SVGs.html` (every module's SVGs) | `$T/make_module_svg_gallery.py` |
  | folder `index.html` pages | `$T/pipeline/folder_index.py ROOT --tree NAME`, then `$T/pipeline/page_chrome.py` on the same folders |
  | wiki sheets `PAGES/*.html` | `$T/pipeline/make_wiki.py` / `make_html.py` |
  | Engineering/PCB boards | `$T/engineering/convert_boards.py`, `link_subassemblies.py` |
  | skin + scanner script on every page | `$T/pipeline/page_chrome.py` (`--dry-run` first; it walks everything) |
  | links into repos → public URLs | `$T/public_links.py`; after moves `$T/relink_media.py` |
- The pipeline (`$T/pipeline/run_all.sh`) works in the untracked `2026/` tree; its state is `2026/timelines/`.
- After a move: `$T/move_relink.py OLD NEW ...` rewrites the links.
- After: `python3 $T/qc_links.py --changed --site https://wardbecksystems.github.io/WBSps.ca/`, a screenshot,
  then commit with paths and `git push origin main`. Never push `site/`.
- Every tool: `--help`; all tutorials: `$T/README.md`.
