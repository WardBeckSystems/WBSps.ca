#!/usr/bin/env bash
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
#
# Deploy the XTM console to its web host in one step, then check that the public sites still answer.
#
# It runs XTM.WBSps.ca/deploy.py (which bumps the XTM version, builds it and uploads it by FTP), passing every
# argument on to it, and then runs tools/smoke_test.py, which requests wbsps.ca, xtm.wbsps.ca and the GitHub Pages
# mirror and logs what answered. Either step is skipped with a note when its script is not there.
#
# Reads:   XTM.WBSps.ca/ (the XTM submodule at the WBSps.ca root and its deploy.py), tools/smoke_test.py, the network
# Writes:  the XTM's version bump (package.json), its build, the files on the FTP site; logs/smoke_test.log
# Status:  active
# Rerun:   yes; every run bumps the XTM version again and uploads a new build
# Needs:   bash, python3, npm (the XTM build), FTP credentials (docker/.env or the environment), network
#
# Usage:
#     tools/deploy.sh --help
#     tools/deploy.sh                     # deploy the XTM (patch bump), then the smoke test
#     tools/deploy.sh --bump minor        # any deploy.py option is passed on (python3 XTM.WBSps.ca/deploy.py --help)
#
# Tutorial:
#     1. Commit or at least review the XTM change first: deploy.py builds what is on disk.
#     2. Run tools/deploy.sh from anywhere; it finds the WBSps.ca root from its own place in tools/.
#     3. Read the smoke test lines at the end: every endpoint should answer. Its log is logs/smoke_test.log.
#     4. Commit the build as "Build x (deployed)", staging only the build files (see the XTM's own docs).
#
# Related: XTM.WBSps.ca/deploy.py, tools/smoke_test.py, tools/audit_site.py
set -euo pipefail

if [ "${1:-}" = "-h" ] || [ "${1:-}" = "--help" ]; then
    sed -n '3,/^set -euo/{/^set -euo/d;s/^# \{0,1\}//;p}' "${BASH_SOURCE[0]}"
    exit 0
fi

HERE="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"   # the archive root (this script: tools/)
XTM_DIR="$HERE/XTM.WBSps.ca"

echo "===================================================================="
echo " WBSps.ca Ecosystem Coordinated Deployment"
echo "===================================================================="

# 1. Deploy XTM standalone application
if [ -d "$XTM_DIR" ] && [ -f "$XTM_DIR/deploy.py" ]; then
    echo ">> Deploying XTM application..."
    python3 "$XTM_DIR/deploy.py" "$@"
else
    echo ">> Skipping XTM deploy: XTM.WBSps.ca directory or deploy.py not found."
fi

# 2. Run ecosystem smoke test check-in
if [ -f "$HERE/tools/smoke_test.py" ]; then
    echo ""
    echo ">> Running post-deploy smoke test check-in..."
    python3 "$HERE/tools/smoke_test.py"
fi

echo "===================================================================="
echo " Ecosystem Deployment & Health Check Complete"
echo "===================================================================="
