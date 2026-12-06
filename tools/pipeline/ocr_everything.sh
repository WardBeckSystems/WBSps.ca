#!/usr/bin/env bash
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
#
# Read the text of every picture and PDF in the archive drop folder on the GPU, so dates and drawing numbers can be found.
#
# Runs ocr_media.py once over WBSps.env plus the converted images (data/converted) and the zip contents (data/unzipped),
# with one worker (the 6 GB card holds one EasyOCR model). Identical files are read once, thumbnails are skipped, and
# pages already in the database are skipped, so it can be stopped and started again. Start ocr_everything_cpu.sh beside
# it to work the same list from the other end.
#
# Reads:   WBSps.ca/WBSps.env (the drop folder, laid out by archive_store.py view), tools/pipeline/data/converted,
#          tools/pipeline/data/unzipped
# Writes:  wbs_timeline.db tables documents and pages (OCR text added, nothing removed); logs/ocr_everything.log;
#          logs/ocr_everything.progress ("<done> <total>", shown on 2026/status.html)
# Status:  one-off (done 2026-10-18: the archive-wide OCR pass, 16,006 images and pages with ocr_everything_cpu.sh)
# Rerun:   safe; resumable, only pages not yet in the database are read. Hours on a full archive.
# Needs:   public/extractors/ocr_tool/venv-gpu (EasyOCR + CUDA torch), poppler-utils (pdfinfo, pdftotext, pdftoppm)
#
# Usage:
#     tools/pipeline/ocr_everything.sh --help
#     tools/pipeline/ocr_everything.sh --dry-run    # print the command it would run, nothing started
#     tools/pipeline/ocr_everything.sh              # OCR everything new (runs for hours; log in logs/)
#
# Tutorial:
#     1. Lay the archive out first (archive_store.py view) so WBSps.env holds the files; check nvidia-smi is free.
#     2. Start this (in the background, or under nohup); start ocr_everything_cpu.sh as well to finish sooner.
#     3. Watch logs/ocr_everything.progress or 2026/status.html; the log ends "ocr_everything finished <date>".
#     4. Then run ocr_spell.py and run_all.sh so the new text reaches the pages.
#
# Related: tools/pipeline/ocr_media.py, tools/pipeline/ocr_everything_cpu.sh, tools/pipeline/final_queue3.sh
set -uo pipefail   # no -e: the finished line is written even when OCR stops on an error
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree, WBSps.ca/2026 (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv-gpu/bin/python"
case "${1:-}" in
  -h|--help) sed -n '4,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
  --dry-run) echo "would run: OCR_GPU=1 OCR_PROGRESS=$HERE/logs/ocr_everything.progress $PY ocr_media.py $HERE/wbs_timeline.db 1 $ARCHIVE $HERE/data/converted $HERE/data/unzipped > $HERE/logs/ocr_everything.log"; exit 0 ;;
  '') ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
cd "$HERE"
OCR_GPU=1 OCR_PROGRESS="$HERE/logs/ocr_everything.progress" "$PY" ocr_media.py "$HERE/wbs_timeline.db" 1 "$ARCHIVE" "$HERE/data/converted" "$HERE/data/unzipped" \
  > "$HERE/logs/ocr_everything.log" 2>&1
echo "ocr_everything finished $(date)" >> "$HERE/logs/ocr_everything.log"
