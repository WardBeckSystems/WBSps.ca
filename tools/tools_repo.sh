#!/usr/bin/env bash
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
#
# Keep tools/ and its private home repo, "WBSps.ca Site building tools", in step.
#
# The private repo WardBeckSystems/WBSps.ca-Site-building-tools is the home of every site-building tool (user,
# 2026-12-06); WBSps.ca keeps tools/ as a public mirror, because the GitHub Pages build runs tools/pages_build.py and a
# private repo cannot be a submodule of the public site. git subtree carries tools/ and its history both ways.
#
# Reads:   WBSps.ca's history of tools/; the private repo on GitHub (network)
# Writes:  push: the private repo's main; pull: a merge commit in WBSps.ca bringing its changes into tools/
# Status:  active
# Rerun:   safe: push only adds commits (fails if the private repo has changes WBSps.ca lacks: pull first)
# Needs:   git (with subtree), network, the WardBeckSystems GitHub login
#
# Usage:
#     tools/tools_repo.sh --help
#     tools/tools_repo.sh status      # what each side has that the other lacks
#     tools/tools_repo.sh push        # WBSps.ca tools/ -> the private repo (after committing tool changes here)
#     tools/tools_repo.sh pull        # the private repo -> WBSps.ca tools/ (after edits made in its own clone)
#
# Tutorial:
#     1. Change tools in WBSps.ca/tools as usual; regenerate the catalogue (python3 tools/make_tools_readme.py);
#        commit with explicit paths and push WBSps.ca.
#     2. Run `tools/tools_repo.sh push`: the private repo gets the same commits (only their tools/ part).
#     3. Edited a clone of the private repo instead? Push it there, then `tools/tools_repo.sh pull` here (a merge
#        commit touching only tools/), check `git show --stat HEAD`, push WBSps.ca.
#     4. `status` first when unsure; never force-push either side.
#
# Related: tools/make_tools_readme.py, tools/README.md, .github/workflows/pages.yml

set -euo pipefail
URL="https://github.com/WardBeckSystems/WBSps.ca-Site-building-tools.git"
ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
cd "$ROOT"

case "${1:-}" in
  -h|--help|"")
    sed -n '3,/^set -euo/{/^set -euo/d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]}"; exit 0 ;;
  push)
    split=$(git subtree split --prefix=tools -q)
    git push "$URL" "$split:refs/heads/main"
    echo "private repo main = $split" ;;
  pull)
    [ -z "$(git status --porcelain -- tools)" ] || { echo "tools/ has uncommitted changes: commit them first" >&2; exit 1; }
    git subtree pull --prefix=tools "$URL" main -m "tools: changes from the private tools repo (WBSps.ca Site building tools)" ;;
  status)
    split=$(git subtree split --prefix=tools -q)
    git fetch -q "$URL" main
    remote=$(git rev-parse FETCH_HEAD)
    echo "WBSps.ca tools/ : $split"
    echo "private repo    : $remote"
    if [ "$split" = "$remote" ]; then echo "in step"
    else
      echo "only here: $(git rev-list --count "$remote..$split") commit(s); only there: $(git rev-list --count "$split..$remote") commit(s)"
    fi ;;
  *) echo "unknown command: $1 (push | pull | status | --help)" >&2; exit 2 ;;
esac
