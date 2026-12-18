#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Check that the live sites answer after a deploy: WBSps.ca, XTM.WBSps.ca and the GitHub Pages mirror.

It looks up the three host names, then fetches a fixed list of pages and files (ENDPOINTS) eight at a time, with a
6 s timeout each, and prints one line per URL: pass or fail, HTTP status, time and size. A summary line (and every
failure) is appended to logs/smoke_test.log. The exit code is 1 if anything failed, so a deploy script can stop on it.

Reads:   the network: DNS and HTTPS/HTTP of the ENDPOINTS below
Writes:  logs/smoke_test.log (appended; git-ignored)
Status:  active (run by tools/deploy.sh after the XTM deploy)
Rerun:   safe; read-only apart from the log line
Needs:   standard library only; network access

Usage:
    python3 tools/smoke_test.py --help
    python3 tools/smoke_test.py                    # check every endpoint, print the report, append to the log

Tutorial:
    1. Run it after a deploy (tools/deploy.sh does), or when the site seems down.
    2. Read the first line: OK (n/n passed) or FAIL. Each failing URL has its error in [ ].
    3. GitHub Pages may answer 429 when hit fast; run again before chasing a single 429.
    4. When a page moves or goes, update ENDPOINTS here (they must exist at the site root: check the file in the repo).

Related: tools/deploy.sh, tools/audit_site.py
"""
import argparse
import sys
import time
import socket
import ssl
import urllib.request
import urllib.error
from datetime import datetime, timezone
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "smoke_test.log"

ENDPOINTS = [
    ("wbsps.ca (HTTPS)",           "https://wbsps.ca/"),
    ("wbsps.ca (HTTP)",            "http://wbsps.ca/"),
    ("archive /search.html",      "https://wardbecksystems.github.io/WBSps.ca/search.html"),
    ("archive /viewer.html",      "https://wardbecksystems.github.io/WBSps.ca/viewer.html"),
    ("archive /PARTS",            "https://wardbecksystems.github.io/WBSps.ca/PARTS.html"),
    ("archive WBS_Logo.svg",      "https://wardbecksystems.github.io/WBSps.ca/WBS_Logo.svg"),
    ("archive wbs_panel.js",      "https://wardbecksystems.github.io/WBSps.ca/_catalog/wbs_panel.js"),
    ("archive wbs_scan.js",       "https://wardbecksystems.github.io/WBSps.ca/_catalog/wbs_scan.js"),
    ("xtm.wbsps.ca",               "https://xtm.wbsps.ca/"),
    ("xtm.wbsps.ca /version.json", "https://xtm.wbsps.ca/version.json"),
    ("xtm.wbsps.ca cards",         "https://xtm.wbsps.ca/module-cards.json"),
    ("ward-beck.ca",              "https://ward-beck.ca/"),
    ("ward-beck.com",             "https://ward-beck.com/"),
    ("mediaexchangelayer.com",    "https://mediaexchangelayer.com/"),
    ("mccurdyradio.ca",           "https://mccurdyradio.ca/"),
    ("leitchclocks.com",          "https://leitchclocks.com/"),
    # the second LEITCH domain (user, 2026-12-18: "leitchtechnology.com should be routing shortly", "add it to the smoke tests")
    ("leitchtechnology.com",      "https://leitchtechnology.com/"),
    ("leitchtechnology.com /version.json", "https://leitchtechnology.com/version.json"),
    ("xtm.wbsps.ca Audio Tab",     "https://xtm.wbsps.ca/tools/ward-beck-audio-tab.py"),
    ("gh-pages Root",              "https://wardbecksystems.github.io/WBSps.ca/"),
]


def check(item, ctx):
    name, url = item
    t0 = time.perf_counter()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "WBSps-Smoke/1.0"})
        with urllib.request.urlopen(req, context=ctx, timeout=6) as r:
            ms = (time.perf_counter() - t0) * 1000
            sz = len(r.read())
            return (True, name, url, r.status, ms, sz, None)
    except urllib.error.HTTPError as e:
        ms = (time.perf_counter() - t0) * 1000
        return (e.code in (200, 301, 302), name, url, e.code, ms, 0, f"HTTP {e.code}")
    except Exception as e:   # any failure is a failed check, never a crash
        ms = (time.perf_counter() - t0) * 1000
        return (False, name, url, 0, ms, 0, str(e))


def main():
    argparse.ArgumentParser(description=__doc__.split('\n')[0]).parse_args()
    ts = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    ctx = ssl.create_default_context()
    t_start = time.perf_counter()

    # DNS check
    dns = {}
    for h in ("wbsps.ca", "xtm.wbsps.ca", "wardbecksystems.github.io"):
        try:
            dns[h] = socket.gethostbyname(h)
        except OSError as e:
            dns[h] = f"ERR: {e}"

    # Concurrent HTTP checks
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(lambda item: check(item, ctx), ENDPOINTS))

    elapsed = time.perf_counter() - t_start
    fails = [r for r in results if not r[0]]

    # 1. Check-in log to stdout
    print(f"[{ts}] Smoke Test: {'OK' if not fails else 'FAIL'} ({len(results) - len(fails)}/{len(results)} passed in {elapsed:.2f}s)")
    print(f"  DNS: wbsps.ca={dns.get('wbsps.ca')} | xtm={dns.get('xtm.wbsps.ca')} | gh={dns.get('wardbecksystems.github.io')}")
    for ok, name, url, status, ms, sz, err in results:
        mark = "✓" if ok else "✗"
        sz_str = f"{sz/1024:>6.1f}KB" if sz else "     -"
        err_str = f" [{err}]" if err else ""
        print(f"  {mark} {status or 'ERR':>3} {ms:>5.0f}ms {sz_str}  {name}{err_str}")

    # 2. File log (append-only)
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        summary = f"{ts} | {'PASS' if not fails else 'FAIL'} | {len(results)-len(fails)}/{len(results)} ok | {elapsed:.2f}s"
        f.write(summary + "\n")
        if fails:
            for _, name, url, status, ms, _, err in fails:
                f.write(f"   FAIL: {name} ({url}) -> status={status} err={err}\n")

    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
