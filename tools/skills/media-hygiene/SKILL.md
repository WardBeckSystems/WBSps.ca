---
name: media-hygiene
description: Keep an archive's pictures, scans, PDFs and CAD files publishable — dedupe pictures (highest resolution wins, then sharpest), PSD to JPEG, shrink JPEGs to about 1 MB / 4000 px, split big PDF packages into a folder per section, render PDFs beside CAD files. Use when files are too big for a site or repo, duplicated, in formats a browser can't show, or when asked to tidy media.
---

# Media hygiene

## The rules

1. **Highest resolution wins, then the sharpest.** A perceptual match can be wrong (screenshots of different pages
   with the same layout): check a sample by eye before removing anything.
2. **Publishable sizes:** pictures at most ~1 MB and 4000 px; PDF packages split into a folder per section, each
   piece under ~1 MB. Original scans are not shrunk unless asked.
3. **Browser formats:** PSD → JPEG (flattened); CAD (DWG/DXF/SchDoc/CDR/Gerbers) gets a PDF rendered beside it.
4. **Never `rm` archive material.** Losers go to the Trash (`gio trash`) and are logged; keep the winner's note.
5. Count files before and after; a silent drop only shows in the numbers.
6. Fix every link to a moved or renamed file afterwards (the link-qc skill).

## WBSps.ca tools (`T=/home/anthony/Documents/GitProjects/WBSps.ca/tools`)

| Job | Tool |
|---|---|
| Find thumbnails / duplicates, pick winners | `$T/audit_images.py OUT ROOT…` → report, `losers.tsv` |
| Apply the audit | `$T/apply_audit.py` (`--dry-run` first) |
| PSD → JPEG | `$T/psd_to_jpg.py FILES` |
| JPEG ≤ 1 MB / 4000 px, commit per repo | `$T/shrink_jpegs.py LIST [--no-push]` |
| PDF package → folder per section (+ OCR) | `$T/explode_manual.py` (sections in `_catalog/manual_sections.json`) |
| PDF beside every CAD file | `$T/render_cad_pdfs.py` (`--dry-run`) |
| Web thumbnails off wiki pages | `$T/drop_thumbnails.py` |

Each answers `--help`; tutorials in `$T/README.md`. Files over 100 MB in git need LFS.
