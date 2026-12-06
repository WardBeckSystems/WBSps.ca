#!/usr/bin/env bash
# Final pass, after every OCR process (GPU forwards + CPU backwards) and any rebuild have finished:
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
GPY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv-gpu/bin/python"
cd "$HERE"

sleep 300
while ps -eo args | grep -qE "[o]cr_media.py|[r]un_all.sh|[o]cr_everything"; do sleep 60; done
OCR_GPU=1 "$GPY" ocr_media.py wbs_timeline.db 2 "$HERE/data/unzipped" > logs/ocr_unzipped.log 2>&1   # photos found inside zips
OCR_GPU=1 "$GPY" title_blocks.py ocr wbs_timeline.db "$ROOT" 1 > logs/title_blocks_ocr3.log 2>&1   # drawings new in the rebuilt tree
OCR_GPU=1 "$GPY" prices.py wbs_timeline.db "$ARCHIVE" > logs/prices.log 2>&1
python3 -I title_blocks.py parse wbs_timeline.db "$ROOT" > logs/title_blocks_parse.log 2>&1
./run_all.sh > logs/run_all.log 2>&1
echo "final_queue3 done $(date)" >> logs/run_all.log
