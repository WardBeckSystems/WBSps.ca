#!/usr/bin/env bash
# Second OCR round, run after extract_text.py --all: drawing title blocks, unsorted scans, then prices and title-block parsing.
# wbsPS-NOT UPLOADED is OCR'd by the Engineering/Scans tools into Engineering/Scans/scans.db instead.
# Each step is resumable. Afterwards run run_all.sh to file the newly recognised documents with their devices.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv/bin/python"
DB="$HERE/wbs_timeline.db"
LOG="$HERE/logs"
filter() { grep -v -i -e warn -e quantize; }

while pgrep -f "^$PY extract_text.py" >/dev/null; do sleep 30; done

"$PY" "$HERE/title_blocks.py" ocr "$DB" "$ROOT" 3 2>&1 | filter > "$LOG/title_blocks_ocr.log"
"$PY" "$HERE/ocr_media.py" "$DB" 3 \
  "$ARCHIVE/PUBLIC/RECENT SCANS" \
  "$ARCHIVE/PUBLIC/RAW Photos/METER/WBS PRODUCTS 2013 - documents-export-2013-03-08" \
  "$ARCHIVE/PUBLIC/RAW Photos/WBS BINDER SPINE PICTURES" "$ARCHIVE/PUBLIC/Members/APK/wbs 001" 2>&1 | filter > "$LOG/scans_ocr.log"
"$PY" "$HERE/prices.py" "$DB" "$ARCHIVE" 2>&1 | filter > "$LOG/prices.log"
python3 -I "$HERE/title_blocks.py" parse "$DB" "$ROOT" > "$LOG/title_blocks_parse.log" 2>&1
echo "ocr_queue done $(date)" >> "$LOG/title_blocks_parse.log"
