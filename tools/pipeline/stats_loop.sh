#!/usr/bin/env bash
# Refresh 2026/STATUS.md and 2026/status.html every minute (low priority). Stop with: pkill -f stats_loop.sh
HERE="$(cd "$(dirname "$0")" && pwd)"
while true; do
  nice -n 19 python3 -I "$HERE/stats.py" "$(cd "$HERE/../../2026" && pwd)" 2>> "$HERE/logs/stats.log"
  sleep 60
done
