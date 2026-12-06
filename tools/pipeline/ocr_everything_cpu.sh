#!/usr/bin/env bash
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
#
# Help the GPU OCR pass finish sooner: read the same pictures and PDFs on the CPU, starting from the other end of the list.
#
# Runs ocr_media.py with OCR_REVERSE=1 and three workers at low priority (nice 10) over the same folders as
# ocr_everything.sh. Before each page it checks the database, so a page the GPU job already read is skipped; the two
# meet in the middle.
#
# Reads:   WBSps.ca/WBSps.env, tools/pipeline/data/converted, tools/pipeline/data/unzipped
# Writes:  wbs_timeline.db tables documents and pages (OCR text added); logs/ocr_everything_cpu.log;
#          logs/ocr_everything_cpu.progress ("<done> <total>")
# Status:  one-off (done 2026-10-18: worked the archive-wide OCR list from the end, with ocr_everything.sh)
# Rerun:   safe; resumable, only pages not yet in the database are read
# Needs:   public/extractors/ocr_tool/venv (EasyOCR, CPU torch), poppler-utils
#
# Usage:
#     tools/pipeline/ocr_everything_cpu.sh --help
#     tools/pipeline/ocr_everything_cpu.sh --dry-run    # print the command it would run, nothing started
#     tools/pipeline/ocr_everything_cpu.sh              # OCR from the end of the list (runs for hours)
#
# Tutorial:
#     1. Start ocr_everything.sh first (same drop folder laid out), then this one beside it.
#     2. Watch logs/ocr_everything_cpu.progress; the log ends "ocr_everything_cpu finished <date>".
#     3. Both may finish at once: each stops when the other has read the rest.
#
# Related: tools/pipeline/ocr_everything.sh, tools/pipeline/ocr_media.py
set -uo pipefail   # no -e: the finished line is written even when OCR stops on an error
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree, WBSps.ca/2026 (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv/bin/python"
case "${1:-}" in
  -h|--help) sed -n '4,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
  --dry-run) echo "would run: OCR_REVERSE=1 OCR_PROGRESS=$HERE/logs/ocr_everything_cpu.progress nice -n 10 $PY ocr_media.py $HERE/wbs_timeline.db 3 $ARCHIVE $HERE/data/converted $HERE/data/unzipped > $HERE/logs/ocr_everything_cpu.log"; exit 0 ;;
  '') ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
cd "$HERE"
OCR_REVERSE=1 OCR_PROGRESS="$HERE/logs/ocr_everything_cpu.progress" nice -n 10 "$PY" ocr_media.py "$HERE/wbs_timeline.db" 3 \
  "$ARCHIVE" "$HERE/data/converted" "$HERE/data/unzipped" > "$HERE/logs/ocr_everything_cpu.log" 2>&1
echo "ocr_everything_cpu finished $(date)" >> "$HERE/logs/ocr_everything_cpu.log"
