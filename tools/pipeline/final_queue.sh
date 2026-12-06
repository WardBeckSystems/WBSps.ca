#!/usr/bin/env bash
# After the archive-wide OCR: prices, title-block parsing, then the full rebuild of 2026 (run_all.sh).
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
GPY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv-gpu/bin/python"
cd "$HERE"
while ps -eo args | grep -q '[v]env-gpu/bin/python ocr_media.py'; do sleep 60; done
OCR_GPU=1 "$GPY" ocr_media.py wbs_timeline.db 2 "$HERE/data/unzipped" > logs/ocr_unzipped.log 2>&1   # photos found inside zips
OCR_GPU=1 "$GPY" prices.py wbs_timeline.db "$ARCHIVE" > logs/prices.log 2>&1
python3 -I title_blocks.py parse wbs_timeline.db "$ROOT" > logs/title_blocks_parse.log 2>&1
./run_all.sh > logs/run_all.log 2>&1
echo "final_queue done $(date)" >> logs/run_all.log
