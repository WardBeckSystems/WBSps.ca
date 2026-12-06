#!/usr/bin/env bash
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
# Turn the PSDs a repo already holds into JPEGs, then commit and push that repo.
#
# For each CLONE given: if it holds any .psd, tools/psd_to_jpg.py --git converts every one (flattened, at most
# 4000 px and 1 MB) and stages the change; a .gitattributes line that sent *.psd to Git LFS is dropped; everything
# but PSDs is staged, committed ("PSDs are JPEGs now") and pushed to origin. A clone with no PSD is skipped; a
# failed conversion is reported and that clone left uncommitted.
#
# Reads:   each CLONE's *.psd files
# Writes:  X.jpg beside each X.psd (the PSD deleted), notes renamed .psd.md -> .jpg.md; a commit pushed in each CLONE
# Status:  one-off (done 2026-11-26: every console PSD a JPEG); still works for a repo that gets new PSDs
# Rerun:   yes; a clone with no PSD left is skipped
# Needs:   ImageMagick (convert, identify), git with push rights to the repos
#
# Usage:
#     tools/psd_sweep.sh --help
#     tools/psd_sweep.sh --dry-run CLONE...     # list the PSDs that would be converted; nothing written or pushed
#     tools/psd_sweep.sh CLONE...               # convert, commit and push each clone
#
# Tutorial:
#     1. Give clone folders (paths from WBSps.ca, e.g. WBSps.ca/Github.WardBeckSystems/CONSOLE/CONSOLE.730050).
#     2. Run --dry-run first; make sure no other session has uncommitted work in those clones (it stages with add -A).
#     3. Run it; each "swept" line is the pushed commit, each "FAIL" a clone to look at by hand.
#     4. Open a few JPEGs to check the flattened image looks like the PSD did.
#
# Related: tools/psd_to_jpg.py, tools/distribute_to_repo.py, tools/shrink_jpegs.py
set -euo pipefail

usage() { sed -n '3,26p' "$0" | sed 's/^# \{0,1\}//'; }
dry=0
args=()
for a in "$@"; do
  case "$a" in
    -h|--help) usage; exit 0 ;;
    --dry-run) dry=1 ;;
    *) args+=("$a") ;;
  esac
done
[ "${#args[@]}" -gt 0 ] || { usage; exit 2; }

cd "$(dirname "$0")/.."
for c in "${args[@]}"; do
  [ -n "$(find "$c" -path "$c/.git" -prune -o -type f -iname '*.psd' -print -quit)" ] || continue
  if [ "$dry" = 1 ]; then
    python3 tools/psd_to_jpg.py "$c" --dry-run || true
    continue
  fi
  python3 tools/psd_to_jpg.py "$c" --git || { echo "FAIL convert $c"; continue; }
  if [ -f "$c/.gitattributes" ] && grep -qi 'psd' "$c/.gitattributes"; then
    grep -vi '\.psd[[:space:]]' "$c/.gitattributes" > "$c/.gitattributes.new" || true
    mv "$c/.gitattributes.new" "$c/.gitattributes"
    git -C "$c" add .gitattributes
  fi
  git -C "$c" add -A -- . ':!*.psd'
  git -C "$c" commit -q -m "PSDs are JPEGs now (flattened, at most 4000 px and 1 MB)

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>" && git -C "$c" push -q origin HEAD && echo "swept $c: $(git -C "$c" log --oneline -1)"
done
