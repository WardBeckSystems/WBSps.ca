#!/usr/bin/env bash
# OCR every image and PDF in WBSps.env (plus converted images and zip contents) on the GPU, one worker (6 GB card) (resumable; identical files are read once; thumbnails skipped).
# Progress: logs/ocr_everything.progress ("<done> <total>"), shown on 2026/status.html.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv-gpu/bin/python"
cd "$HERE"
OCR_GPU=1 OCR_PROGRESS="$HERE/logs/ocr_everything.progress" "$PY" ocr_media.py "$HERE/wbs_timeline.db" 1 "$ARCHIVE" "$HERE/data/converted" "$HERE/data/unzipped" \
  > "$HERE/logs/ocr_everything.log" 2>&1
echo "ocr_everything finished $(date)" >> "$HERE/logs/ocr_everything.log"
