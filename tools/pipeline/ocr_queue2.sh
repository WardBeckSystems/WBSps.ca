#!/usr/bin/env bash
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
#
# Third OCR round, queued behind ocr_queue.sh: every page of the module and product PDFs, a second title-block pass, prices.
#
# Waits until ocr_queue.sh has finished, then runs extract_text.py --all over 2026/Modules and 2026/Products (every page,
# not only the first two and last four), title_blocks.py ocr again, prices.py and title_blocks.py parse. Each step is
# resumable.
#
# Reads:   WBSps.ca/2026/Modules (links to the module clones in WBSps.ca/Github.WardBeckSystems), WBSps.ca/2026/Products,
#          WBSps.ca/WBSps.env (price lists), wbs_timeline.db
# Writes:  wbs_timeline.db (documents, pages, title_blocks, prices); logs/extract_all2.log, title_blocks_ocr2.log,
#          prices.log, title_blocks_parse.log
# Status:  one-off (done 2026-10-18: finished the module PDF pages; final_queue*.sh followed it)
# Rerun:   safe; every step skips what is already in the database
# Needs:   public/extractors/ocr_tool/venv (EasyOCR), poppler-utils
#
# Usage:
#     tools/pipeline/ocr_queue2.sh --help
#     tools/pipeline/ocr_queue2.sh --dry-run    # print the steps, nothing started
#     tools/pipeline/ocr_queue2.sh              # run the queue (hours)
#
# Tutorial:
#     1. Start it after (or while) ocr_queue.sh runs; it waits for that one to end.
#     2. Follow logs/extract_all2.log; "ocr_queue2 done" lands in logs/title_blocks_parse.log at the end.
#     3. Then run run_all.sh.
#
# Related: tools/pipeline/ocr_queue.sh, tools/pipeline/extract_text.py, tools/pipeline/title_blocks.py
set -uo pipefail   # no -e: one failed step must not stop the rest of the queue
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree, WBSps.ca/2026 (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv/bin/python"
DB="$HERE/wbs_timeline.db"
case "${1:-}" in
  -h|--help) sed -n '4,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
  --dry-run) printf '%s\n' "would wait for ocr_queue.sh, then run:" \
               "  $PY extract_text.py $DB 3 --all $ROOT/Modules $ROOT/Products > $HERE/logs/extract_all2.log" \
               "  $PY $HERE/title_blocks.py ocr $DB $ROOT 3 > $HERE/logs/title_blocks_ocr2.log" \
               "  $PY $HERE/prices.py $DB $ARCHIVE > $HERE/logs/prices.log" \
               "  python3 -I $HERE/title_blocks.py parse $DB $ROOT > $HERE/logs/title_blocks_parse.log"; exit 0 ;;
  '') ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
# was: ps args field 2 == "./ocr_queue.sh" (only when started as ./ocr_queue.sh from this folder)
while pgrep -f '(^|/| )ocr_queue\.sh( |$)' >/dev/null; do sleep 30; done
cd "$HERE" && "$PY" extract_text.py "$DB" 3 --all "$ROOT/Modules" "$ROOT/Products" > "$HERE/logs/extract_all2.log" 2>&1   # finish the PDF pages
"$PY" "$HERE/title_blocks.py" ocr "$DB" "$ROOT" 3 > "$HERE/logs/title_blocks_ocr2.log" 2>&1
"$PY" "$HERE/prices.py" "$DB" "$ARCHIVE" > "$HERE/logs/prices.log" 2>&1
python3 -I "$HERE/title_blocks.py" parse "$DB" "$ROOT" > "$HERE/logs/title_blocks_parse.log" 2>&1
echo "ocr_queue2 done $(date)" >> "$HERE/logs/title_blocks_parse.log"
