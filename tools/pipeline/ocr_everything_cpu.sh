#!/usr/bin/env bash
# CPU helper for ocr_everything.sh: same file list, worked from the other end (pages the GPU job already read are skipped).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv/bin/python"
cd "$HERE"
OCR_REVERSE=1 OCR_PROGRESS="$HERE/logs/ocr_everything_cpu.progress" nice -n 10 "$PY" ocr_media.py "$HERE/wbs_timeline.db" 3 \
  "$ARCHIVE" "$HERE/data/converted" "$HERE/data/unzipped" > "$HERE/logs/ocr_everything_cpu.log" 2>&1
echo "ocr_everything_cpu finished $(date)" >> "$HERE/logs/ocr_everything_cpu.log"
