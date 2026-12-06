#!/usr/bin/env bash
# After ocr_queue.sh: finish the module PDF pages, a second title-block pass (both resumable), then prices and parsing.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../../2026" && pwd)"   # the archive working tree (this script: tools/pipeline)
ARCHIVE="$(dirname "$ROOT")/WBSps.env"
PY="$(dirname "$ROOT")/public/extractors/ocr_tool/venv/bin/python"
DB="$HERE/wbs_timeline.db"
while ps -eo args | awk '$2 == "./ocr_queue.sh" {f=1} END {exit !f}'; do sleep 30; done
cd "$HERE" && "$PY" extract_text.py "$DB" 3 --all "$ROOT/Modules" "$ROOT/Products" > "$HERE/logs/extract_all2.log" 2>&1   # finish the PDF pages
"$PY" "$HERE/title_blocks.py" ocr "$DB" "$ROOT" 3 > "$HERE/logs/title_blocks_ocr2.log" 2>&1
"$PY" "$HERE/prices.py" "$DB" "$ARCHIVE" > "$HERE/logs/prices.log" 2>&1
python3 -I "$HERE/title_blocks.py" parse "$DB" "$ROOT" > "$HERE/logs/title_blocks_parse.log" 2>&1
echo "ocr_queue2 done $(date)" >> "$HERE/logs/title_blocks_parse.log"
