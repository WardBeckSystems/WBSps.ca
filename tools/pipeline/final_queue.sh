#!/usr/bin/env bash
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
#
# After the archive-wide GPU OCR: the photos inside zips, prices, title-block parsing, then the full rebuild (run_all.sh).
#
# Waits until no GPU ocr_media.py is running, then runs in turn: ocr_media.py on data/unzipped (photos found inside
# zips), prices.py, title_blocks.py parse and run_all.sh. A failed step does not stop the next. ROOT is the pipeline's
# working tree WBSps.ca/2026 (untracked; not the site root); ARCHIVE is WBSps.ca/WBSps.env.
#
# Reads:   wbs_timeline.db, data/unzipped, WBSps.env (price lists), the 2026/ tree
# Writes:  wbs_timeline.db (pages, prices, title_blocks ...); logs/ocr_unzipped.log, prices.log, title_blocks_parse.log,
#          run_all.log (and everything run_all.sh writes)
# Status:  one-off (done 2026-10-18: the first queue after the GPU OCR; final_queue2.sh and final_queue3.sh followed)
# Rerun:   safe; every step skips what is already done, run_all.sh rebuilds the tree
# Needs:   public/extractors/ocr_tool/venv-gpu (EasyOCR on the GPU), pgrep, everything run_all.sh needs
#
# Usage:
#     tools/pipeline/final_queue.sh --help
#     tools/pipeline/final_queue.sh --dry-run    # print the steps, nothing started
#     nohup tools/pipeline/final_queue.sh &      # run the queue (hours)
#
# Tutorial:
#     1. Start it while the GPU OCR (ocr_media.py) still runs; it waits for it to end.
#     2. Follow logs/run_all.log; "final_queue done <date>" is its last line.
#     3. Use final_queue3.sh instead when CPU OCR (ocr_everything*.sh) or a rebuild may also be running.
#
# Related: tools/pipeline/final_queue2.sh, tools/pipeline/final_queue3.sh, tools/pipeline/ocr_media.py, tools/pipeline/run_all.sh
set -uo pipefail   # no -e: one failed step must not stop the rest of the queue
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree, WBSps.ca/2026 (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
GPY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv-gpu/bin/python"
case "${1:-}" in
  -h|--help) sed -n '4,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
  --dry-run) printf '%s\n' "would wait for the GPU ocr_media.py, then run in $HERE:" \
               "  OCR_GPU=1 $GPY ocr_media.py wbs_timeline.db 2 $HERE/data/unzipped > logs/ocr_unzipped.log" \
               "  OCR_GPU=1 $GPY prices.py wbs_timeline.db $ARCHIVE > logs/prices.log" \
               "  python3 -I title_blocks.py parse wbs_timeline.db $ROOT > logs/title_blocks_parse.log" \
               "  ./run_all.sh > logs/run_all.log"
             exit 0 ;;
  '') ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
cd "$HERE" || exit 1
# pgrep, not "ps | grep -q": with pipefail, grep -q quitting early can make the pipe fail and end the wait too soon
while pgrep -f 'venv-gpu/bin/python ocr_media.py' >/dev/null; do sleep 60; done
OCR_GPU=1 "$GPY" ocr_media.py wbs_timeline.db 2 "$HERE/data/unzipped" > logs/ocr_unzipped.log 2>&1   # photos found inside zips
OCR_GPU=1 "$GPY" prices.py wbs_timeline.db "$ARCHIVE" > logs/prices.log 2>&1
python3 -I title_blocks.py parse wbs_timeline.db "$ROOT" > logs/title_blocks_parse.log 2>&1
./run_all.sh > logs/run_all.log 2>&1
echo "final_queue done $(date)" >> logs/run_all.log
