---
name: link-qc
description: QC test for links in a static website or docs tree (HTML / Markdown). Use after writing, moving or regenerating pages, before a push, or when asked whether a site's links work, are broken, point at missing / unpublished / wrong-case files, or have dead #anchors. Works on any folder; has a deeper live audit for WBSps.ca.
---

# Link QC

Every link in a page must lead somewhere real. Test what you changed, every time, and fail loudly.

## The quick gate (any project)

```sh
T=/home/anthony/Documents/GitProjects/WBSps.ca/tools
python3 $T/qc_links.py --changed                  # pages changed or new in the working tree
python3 $T/qc_links.py --since origin/main        # everything changed since the last push
python3 $T/qc_links.py docs/ site/index.html      # given folders / pages
python3 $T/qc_links.py . --site https://example.org/ --strict --json /tmp/links.json
```

- Run from inside the repo; the site root defaults to the git top level (`--root` to change).
- `--site URL` (repeatable): absolute links to the site itself are checked as local files.
- Fails on: **missing** target, **wrong letter case** (static hosts are case-sensitive), a folder with no
  index, **not published** (on disk but git does not track it), leaving the root. Missing `#anchor` = warning
  (`--strict` = fail). External links only with `--external` (paced per host, polite to 429s).
- Exit 0 pass, 1 failures, 2 bad arguments: usable in hooks and CI.

## Working the result

1. Read the failures grouped by page. Many failures from one page usually mean one generator writes a bad
   pattern: fix the generator or its data, not the page by hand, then regenerate.
2. Moved files: rewrite links with the project's relinker (WBSps.ca: `tools/relink_media.py`, `tools/move_relink.py`).
3. Run the gate again until it passes; say what still fails and why if you stop.
4. Report the counts (pages, links, failed, warnings) — not "looks fine".

## WBSps.ca specifics

- Site root = the WBSps.ca repo root (GitHub Pages serves `main`); pass
  `--site https://wardbecksystems.github.io/WBSps.ca/ --site https://wbsps.ca/`.
- Links into repo clones (`WBSps.ca/Github.WardBeckSystems/…`) are "not published" locally: on the live site those
  repos are submodules built in by `tools/pages_build.py`; they should be linked through their site path or GitHub
  (`tools/public_links.py` rewrites them).
- The full audit — front doors, the last Pages build, a polite live crawl, external sample:
  `python3 $T/audit_site.py` (`--only offline` needs no network). Report in `logs/site_audit/report.html`.
- Details: `python3 $T/qc_links.py --help`, `$T/README.md` (tutorials).
