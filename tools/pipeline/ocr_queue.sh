#!/usr/bin/env bash
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
#
# Second OCR round, queued behind extract_text.py --all: drawing title blocks, the unsorted scans, then prices and parsing.
#
# Waits until no extract_text.py is running, then in turn: title_blocks.py ocr (title blocks of the drawings in 2026),
# ocr_media.py over four folders of unsorted scans in WBSps.env (RECENT SCANS, the 2013 product documents export, the
# binder spine pictures, Members/APK/wbs 001), prices.py (price lists), and title_blocks.py parse. wbsPS-NOT UPLOADED
# is OCR'd by the Engineering/Scans tools into Engineering/Scans/scans.db instead. Each step is resumable.
#
# Reads:   WBSps.ca/2026 (drawings), WBSps.ca/WBSps.env (scans, price lists), wbs_timeline.db
# Writes:  wbs_timeline.db (title_blocks, documents, pages, prices); logs/title_blocks_ocr.log, scans_ocr.log, prices.log,
#          title_blocks_parse.log
# Status:  one-off (done 2026-10-18: second OCR round; ocr_queue2.sh and final_queue*.sh followed it)
# Rerun:   safe; every step skips what is already in the database
# Needs:   public/extractors/ocr_tool/venv (EasyOCR), poppler-utils; WBSps.env laid out (archive_store.py view)
#
# Usage:
#     tools/pipeline/ocr_queue.sh --help
#     tools/pipeline/ocr_queue.sh --dry-run    # print the steps, nothing started
#     tools/pipeline/ocr_queue.sh              # run the queue (hours)
#
# Tutorial:
#     1. Only needed when a large set of new drawings or scans arrives; otherwise final_queue3.sh covers it.
#     2. Lay WBSps.env out, start it in the background, follow logs/scans_ocr.log.
#     3. When "ocr_queue done" is in logs/title_blocks_parse.log, run run_all.sh to file the newly recognised documents.
#
# Related: tools/pipeline/ocr_queue2.sh, tools/pipeline/title_blocks.py, tools/pipeline/prices.py, tools/pipeline/ocr_media.py
set -uo pipefail   # no -e: one failed step must not stop the rest of the queue
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree, WBSps.ca/2026 (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv/bin/python"
DB="$HERE/wbs_timeline.db"
LOG="$HERE/logs"
case "${1:-}" in
  -h|--help) sed -n '4,/^set -uo/p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
  --dry-run) printf '%s\n' "would wait for extract_text.py, then run:" \
               "  $PY $HERE/title_blocks.py ocr $DB $ROOT 3 > $LOG/title_blocks_ocr.log" \
               "  $PY $HERE/ocr_media.py $DB 3 <4 scan folders in $ARCHIVE/PUBLIC> > $LOG/scans_ocr.log" \
               "  $PY $HERE/prices.py $DB $ARCHIVE > $LOG/prices.log" \
               "  python3 -I $HERE/title_blocks.py parse $DB $ROOT > $LOG/title_blocks_parse.log"; exit 0 ;;
  '') ;;
  *) echo "unknown option: $1 (try --help)" >&2; exit 2 ;;
esac
filter() { grep -v -i -e warn -e quantize; }

while pgrep -f 'extract_text\.py' >/dev/null; do sleep 30; done   # was "^$PY extract_text.py": also matches it run by full path

"$PY" "$HERE/title_blocks.py" ocr "$DB" "$ROOT" 3 2>&1 | filter > "$LOG/title_blocks_ocr.log"
"$PY" "$HERE/ocr_media.py" "$DB" 3 \
  "$ARCHIVE/PUBLIC/RECENT SCANS" \
  "$ARCHIVE/PUBLIC/RAW Photos/METER/WBS PRODUCTS 2013 - documents-export-2013-03-08" \
  "$ARCHIVE/PUBLIC/RAW Photos/WBS BINDER SPINE PICTURES" "$ARCHIVE/PUBLIC/Members/APK/wbs 001" 2>&1 | filter > "$LOG/scans_ocr.log"
"$PY" "$HERE/prices.py" "$DB" "$ARCHIVE" 2>&1 | filter > "$LOG/prices.log"
python3 -I "$HERE/title_blocks.py" parse "$DB" "$ROOT" > "$LOG/title_blocks_parse.log" 2>&1
echo "ocr_queue done $(date)" >> "$LOG/title_blocks_parse.log"
