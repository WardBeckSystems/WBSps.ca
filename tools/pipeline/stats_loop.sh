#!/usr/bin/env bash
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
#
# Keep the archive status sheet fresh while long jobs run.
#
# Runs stats.py on the archive tree every 60 seconds at the lowest priority (nice 19), forever, appending its errors
# to logs/stats.log. The archive tree is ARCHIVE_ROOT if given, else 2026/ beside tools/.
#
# Reads:   whatever stats.py reads (wbs_timeline.db, logs, the archive tree)
# Writes:  2026/STATUS.md and 2026/status.html (through stats.py); logs/stats.log (errors)
# Status:  active (a helper beside long OCR / run_all.sh passes)
# Rerun:   safe; each pass overwrites the two status files. Runs until stopped.
# Needs:   bash, python3, nice
#
# Usage:
#     tools/pipeline/stats_loop.sh --help
#     nohup tools/pipeline/stats_loop.sh >/dev/null 2>&1 &          # refresh 2026/status.html every minute
#     tools/pipeline/stats_loop.sh /path/to/archive-tree              # another tree
#
# Tutorial:
#     1. Start it in the background when a long OCR pass or run_all.sh starts.
#     2. Open 2026/status.html; it reloads itself every 30 s.
#     3. If the page stops changing, read logs/stats.log.
#     4. Stop it with: pkill -f 'pipeline/stats_loop[.]sh'   (the [.] keeps pkill from matching its own command line)
#
# Related: tools/pipeline/stats.py, tools/pipeline/run_all.sh
set -uo pipefail   # not -e: one failed pass must not end the loop
case "${1:-}" in -h|--help) sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;; esac
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="${1:-$(cd "$HERE/../../2026" && pwd)}"
while true; do
  nice -n 19 python3 -I "$HERE/stats.py" "$ROOT" 2>> "$HERE/logs/stats.log"
  sleep 60
done
