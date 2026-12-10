#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Show how far the archive work has got: a live status sheet, refreshed every minute while long jobs run.

Measures progress in the timeline database itself (logs are buffered until a step ends): PDF pages OCR'd, drawing
title blocks read, unsorted scans read, hover-link word positions, the OCR passes' progress files, and the
Engineering/Scans databases of other sessions; whether each job is running is read from `ps`. Then the archive's
counts (files, modules, jobs, people, prices, pages ...). Writes them as Markdown and as a typed binder sheet that
reloads itself every 30 s.

Reads:   wbs_timeline.db (read-only); logs/*.progress; ROOT/Engineering/Scans/*/scans.db; WBSps.env (file counts);
         ROOT/PAGES/*.md, ROOT/_previews/manifest.json; `ps -eo args`
Writes:  ROOT/STATUS.md and ROOT/status.html (overwritten each run)
Status:  active (stats_loop.sh runs it every minute during long OCR / rebuild passes)
Rerun:   safe: read-only except the two status files, which it overwrites.
Needs:   standard library only; `ps`

Usage:
    python3 tools/pipeline/stats.py --help
    python3 tools/pipeline/stats.py 2026 --dry-run     # print STATUS.md to the screen, nothing written
    python3 tools/pipeline/stats.py 2026               # write 2026/STATUS.md and 2026/status.html

Tutorial:
    1. While a long OCR or run_all.sh pass runs, start tools/pipeline/stats_loop.sh in the background.
    2. Open 2026/status.html in a browser; it reloads every 30 s. "running" jobs are found by their process names.
    3. For a one-off look, run stats.py ROOT --dry-run and read the table on the screen.
    4. Stop the loop when the work is done (see stats_loop.sh).

Related: tools/pipeline/stats_loop.sh, tools/pipeline/run_all.sh, tools/pipeline/title_blocks.py
"""
import argparse
import datetime
import glob
import html
import json
import os
import re
import sqlite3
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))   # tools/pipeline: wbs_timeline.db and logs/ link to 2026/timelines
DB = os.path.join(HERE, 'wbs_timeline.db')
ROOT = None   # the archive tree (2026), set by main()


def q(con, sql, default=0):
    try:
        r = con.execute(sql).fetchone()
        return r[0] if r and r[0] is not None else default
    except sqlite3.Error:
        return default


def last_progress(path):
    """Last 'N/M' line of a log -> (done, total, line)."""
    try:
        lines = [l.strip() for l in open(path, encoding='utf-8', errors='replace') if l.strip()]
    except OSError:
        return None
    for l in reversed(lines):
        m = re.search(r'(\d+)/(\d+)', l)
        if m:
            return int(m.group(1)), int(m.group(2)), l
    return (None, None, lines[-1]) if lines else None


def running(pattern):
    out = subprocess.run(['ps', '-eo', 'args'], capture_output=True, text=True).stdout
    return any(re.search(pattern, l) for l in out.splitlines() if 'stats.py' not in l and 'grep' not in l)


def main():
    global ROOT
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('root', help='the archive tree (2026): STATUS.md and status.html go here')
    ap.add_argument('--dry-run', action='store_true', help='print STATUS.md to the screen; write nothing')
    a = ap.parse_args()
    ROOT = os.path.abspath(a.root)
    con = sqlite3.connect(f'file:{DB}?mode=ro', uri=True, timeout=10)
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    # progress measured in the database itself (logs are buffered until a step ends)
    arch = os.path.join(os.path.dirname(ROOT), 'WBSps.env')
    scan_dirs = [os.path.join(arch, d) for d in ('PUBLIC/RECENT SCANS', 'PUBLIC/RAW Photos/METER/WBS PRODUCTS 2013 - documents-export-2013-03-08',
                                                 'PUBLIC/RAW Photos/WBS BINDER SPINE PICTURES', 'PUBLIC/Members/APK/wbs 001')]
    scan_total = sum(1 for d in scan_dirs for _, _, fs in os.walk(d) for f in fs
                     if f.lower().endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff', '.pdf')))
    scan_done = sum(q(con, "SELECT COUNT(DISTINCT d.id) FROM documents d JOIN pages p ON p.doc_id = d.id "
                         "WHERE d.category = 'media' AND d.path LIKE '" + d.replace("'", "''") + "%'") for d in scan_dirs)
    pdf_need = q(con, "SELECT SUM(pages) FROM documents WHERE has_text_layer = 0 AND category NOT IN ('media', 'docx') "
                      "AND path LIKE '%.pdf'")
    pdf_done = q(con, "SELECT COUNT(*) FROM pages p JOIN documents d ON d.id = p.doc_id WHERE p.method = 'ocr' "
                      "AND d.has_text_layer = 0 AND d.category NOT IN ('media', 'docx') AND d.path LIKE '%.pdf'")
    draw_re = re.compile(r'\d{3,6}[-_ .]0[1-9][-_ .]\d{3}')
    tb_need = 0
    try:
        seen = set()
        for d, h in con.execute('SELECT dest, sha256 FROM files'):
            if d.lower().endswith(('.jpg', '.jpeg', '.png', '.tif', '.tiff')) and h not in seen and \
                    (draw_re.search(os.path.basename(d)) or d.startswith('Consoles/')):
                seen.add(h)
                tb_need += 1
    except sqlite3.Error:
        pass
    tb_done = q(con, 'SELECT COUNT(*) FROM tb_ocr')
    work = [
        ('Module PDFs — every page (OCR)', (pdf_done, pdf_need, ''), 'running' if running(r'extract_text\.py') else
         ('done' if pdf_need and pdf_done >= pdf_need else 'part of the GPU pass')),
        ('Drawing title blocks (OCR)', (tb_done, tb_need, ''), 'running' if running(r'title_blocks\.py ocr') else
         ('done' if tb_need and tb_done >= tb_need - 25 else 'queued')),
        ('Unsorted scans (OCR)', (scan_done, scan_total, ''), 'done' if scan_total and scan_done >= scan_total else 'part of the GPU pass'),
        ('Rebuild of 2026 (run_all.sh)', None, 'running' if running(r'run_all\.sh') else 'after the OCR'),
    ]
    last_build = os.path.getmtime(os.path.join(ROOT, 'index.html')) if os.path.exists(os.path.join(ROOT, 'index.html')) else None
    work[-1] = ('Rebuild of 2026 (run_all.sh)', None, 'running' if running(r'run_all\.sh') else
                'done ' + (datetime.datetime.fromtimestamp(last_build).strftime('%Y-%m-%d %H:%M') if last_build else ''))
    if work[2][2] == 'part of the GPU pass' and not running(r'ocr_media|ocr_everything'):
        work[2] = (work[2][0], work[2][1], 'done (the rest are blank or unreadable)')
    if work[1][2] == 'queued' and not running(r'title_blocks\.py'):
        work[1] = (work[1][0], work[1][1], 'done (the rest have no readable title block)')
    for label, table, need in (('Hover links: word positions of module numbers', 'hot_boxes',
                                'SELECT COUNT(*) FROM (SELECT DISTINCT sha256, page FROM mentions)'),
                               ('Scanned parts lists re-read (word positions)', 'ocr_boxes', None)):
        try:
            d = q(con, f'SELECT COUNT(*) FROM {table}')
            busy = running(r'hotspots\.py|bom_ocr\.py')
            t = q(con, need) if need and busy else d   # finished: every page that has a picture to read was read
            work.append((label, (d, t, ''), 'running' if busy else 'done'))
        except sqlite3.Error:
            pass
    pc = os.path.join(HERE, 'logs', 'ocr_everything_cpu.progress')   # CPU helper working the same list backwards
    if os.path.exists(pc):
        try:
            d, t = map(int, open(pc).read().split()[:2])
            work.insert(0, ('Everything in WBSps.env (CPU helper, from the end)', (d, t, ''),
                            'running' if running(r'venv/bin/python ocr_media') else 'stopped'))
        except ValueError:
            pass
    pf = os.path.join(HERE, 'logs', 'ocr_everything.progress')   # archive-wide OCR (ocr_everything.sh) writes "<done> <total>"
    if os.path.exists(pf):
        try:
            d, t = map(int, open(pf).read().split()[:2])
            work.insert(0, ('Everything in WBSps.env (GPU OCR)', (d, t, ''), 'running' if running(r'OCR_GPU|ocr_everything') or
                            running(r'venv-gpu/bin/python ocr_media') else ('done' if d >= t else 'stopped')))
        except ValueError:
            pass
    ends = [w for w in work if w[0].startswith('Everything in WBSps.env')]
    if len(ends) == 2 and ends[0][1][0] + ends[1][1][0] >= ends[0][1][1] and not any(w[2] == 'running' for w in ends):
        work = [w for w in work if w not in ends]   # the GPU pass from the start and the CPU helper from the end met
        work.insert(0, ('Everything in WBSps.env (OCR, both ends)', (ends[0][1][1], ends[0][1][1], ''), 'done (the two ends met)'))
    for sdb in sorted(glob.glob(os.path.join(ROOT, 'Engineering', 'Scans', '*', 'scans.db'))):
        try:
            sc = sqlite3.connect(f'file:{sdb}?mode=ro', uri=True, timeout=5)
            n = q(sc, 'SELECT COUNT(*) FROM scans')
            filed = q(sc, "SELECT COUNT(*) FROM scans WHERE confidence IN ('manual','high','medium')")
            src = q(sc, "SELECT value FROM meta WHERE key='source'", os.path.basename(os.path.dirname(sdb)))
            work.append((f'Other session: {src}', (n, None, f'{n} scanned, {filed} with a confident home'),
                         'running' if running(r'scan_ingest') else 'idle'))
        except sqlite3.Error:
            pass

    stats = [
        ('Files filed in 2026', q(con, 'SELECT COUNT(*) FROM files')),
        ('Modules / products / console models', q(con, 'SELECT COUNT(*) FROM modules')),
        ('… with a year', q(con, 'SELECT COUNT(*) FROM modules WHERE year IS NOT NULL')),
        ('… with a name', q(con, "SELECT COUNT(*) FROM modules WHERE name IS NOT NULL AND name != ''")),
        ('Jobs (job / serial numbers)', q(con, 'SELECT COUNT(*) FROM jobs')),
        ('Projects without a job number', q(con, 'SELECT COUNT(*) FROM projects')),
        ('Projects with a client name', q(con, "SELECT COUNT(*) FROM jobs WHERE name != ''")),
        ('People (initials on drawings)', q(con, 'SELECT COUNT(*) FROM people')),
        ('… named', q(con, "SELECT COUNT(*) FROM people WHERE name != ''")),
        ('Drawing title blocks read', q(con, 'SELECT COUNT(*) FROM title_blocks')),
        ('Drawing images OCR\'d for title blocks', q(con, 'SELECT COUNT(*) FROM tb_ocr')),
        ('Prices (list + used value)', q(con, 'SELECT COUNT(*) FROM prices')),
        ('Documents read (PDF, Word, images)', q(con, 'SELECT COUNT(*) FROM documents')),
        ('Pages of text', q(con, 'SELECT COUNT(*) FROM pages')),
        ('… of them OCR', q(con, "SELECT COUNT(*) FROM pages WHERE method = 'ocr'")),
        ('Date mentions found', q(con, 'SELECT COUNT(*) FROM dates')),
        ('Files with original save dates', q(con, 'SELECT COUNT(DISTINCT sha256) FROM file_mtimes')),
        ('History blobs (file_history)', q(con, 'SELECT COUNT(*) FROM blobs')),
        ('Manual sections', q(con, 'SELECT COUNT(*) FROM sections')),
        ('Parts-list rows', q(con, 'SELECT COUNT(*) FROM bom')),
        ('Modules named in other drawings', q(con, 'SELECT COUNT(*) FROM mentions')),
        ('Console lives', q(con, 'SELECT COUNT(*) FROM consoles')),
    ]
    y0, y1 = q(con, 'SELECT MIN(year) FROM modules', None), q(con, 'SELECT MAX(year) FROM modules', None)
    pages = len(glob.glob(os.path.join(ROOT, 'PAGES', '*.md')))
    previews = 0
    try:
        previews = len(json.load(open(os.path.join(ROOT, '_previews', 'manifest.json'), encoding='utf-8')))
    except (OSError, ValueError):
        pass
    stats += [('Wiki pages', pages), ('Browser previews', previews),
              ('Year range', f'{y0}|{y0 - 1967} – {y1}|{y1 - 1967}' if y0 else '—')]

    def bar(p):
        if not p or p[0] is None or not p[1]:
            return ''
        pct = 100 * p[0] / p[1]
        return f'{p[0]:,} / {p[1]:,} ({pct:.0f}%)'

    md = ['# Archive status', '', f'_Updated {now} — refreshed every minute by `tools/pipeline/stats_loop.sh`._', '',
          '## Work in progress', '', '| Job | Progress | State |', '|---|---|---|']
    md += [f'| {n} | {bar(p) or (p[2] if p else "—")} | {s} |' for n, p, s in work]
    md += ['', '## Archive', '', '| | |', '|---|---|'] + [f'| {k} | {v:,} |' if isinstance(v, int) else f'| {k} | {v} |' for k, v in stats]
    if a.dry_run:
        print('\n'.join(md))
        return
    with open(os.path.join(ROOT, 'STATUS.md'), 'w', encoding='utf-8') as f:
        f.write('\n'.join(md) + '\n')

    def typed_bar(p):   # a typed progress line: [########----]  9,975 / 16,006  62%
        if not p or p[0] is None or not p[1]:
            return html.escape(p[2] if p else '—')
        n = round(20 * min(1, p[0] / p[1]))
        return f'<span class="tb">[{"#" * n}{"·" * (20 - n)}]</span> {bar(p)}'

    rows = ''.join(f'<li><span class="k">{html.escape(n)}</span><span class="p">{typed_bar(p)}</span>'
                   f'<span class="s {s.split()[0]}">{html.escape(s)}</span></li>' for n, p, s in work)
    srows = ''.join(f'<li><span class="k">{html.escape(k)}</span><span class="dots" aria-hidden="true"></span>'
                    f'<span class="n">{v:,}</span></li>' if isinstance(v, int) else
                    f'<li><span class="k">{html.escape(k)}</span><span class="dots" aria-hidden="true"></span>'
                    f'<span class="n">{html.escape(str(v))}</span></li>' for k, v in stats)
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="30"><title>Archive Status</title>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Courier+Prime:wght@400;700&display=swap">
<style>
/* a typed status sheet in the black vinyl WBS binder, like the index pages */
:root {{ --vinyl:#151515; --paper:#fbfaf4; --type:#1f1e1c; --faint:#6d6a63; --rule:#d6d0c0; --link:#1f3f6b; --ok:#2e6b34; --run:#a8442a; }}
* {{ box-sizing:border-box }}
html {{ background:var(--vinyl) }}
body {{ margin:0; color:var(--type); font:15px/1.6 "Courier Prime","Courier New",Courier,monospace; padding:28px 16px 60px }}
.page {{ position:relative; max-width:8.5in; min-height:11in; margin:0 auto; background:var(--paper); color-scheme:light;
  padding:clamp(28px,7vw,72px) clamp(20px,7vw,72px) 64px clamp(34px,9vw,96px); box-shadow:0 1px 0 #d8d4c6, 0 18px 40px rgba(0,0,0,.55) }}
/* letter 3-hole punch: 5/16in holes, centres 1/2in from the edge at 1 1/4, 5 1/2 and 9 3/4in */
.page::before {{ content:""; position:absolute; left:.25in; top:0; width:.5in; height:11in; pointer-events:none;
  background: radial-gradient(circle at 50% 1.25in, var(--vinyl) .15625in, rgba(0,0,0,.18) .17in, transparent .19in),
              radial-gradient(circle at 50% 5.5in, var(--vinyl) .15625in, rgba(0,0,0,.18) .17in, transparent .19in),
              radial-gradient(circle at 50% 9.75in, var(--vinyl) .15625in, rgba(0,0,0,.18) .17in, transparent .19in) }}
.top {{ display:flex; flex-wrap:wrap; gap:4px 18px; font-size:13px }} a {{ color:var(--link); text-underline-offset:3px }}
h1 {{ font:700 18px/1.3 inherit; text-transform:uppercase; letter-spacing:.08em; text-align:center; margin:30px 0 4px;
  text-decoration:underline; text-underline-offset:6px }}
.sub {{ text-align:center; color:var(--faint); font-size:13px; margin-bottom:28px }}
h2 {{ font:700 15px/1.4 inherit; margin:30px 0 10px; text-decoration:underline; text-underline-offset:4px }}
ul {{ list-style:none; margin:0; padding:0 }}
.work li {{ display:grid; grid-template-columns:minmax(0,1.3fr) minmax(0,1.6fr) minmax(0,.9fr); gap:2px 1.4ch; padding:5px 0;
  border-bottom:1px dotted var(--rule); align-items:baseline }}
.tb {{ white-space:nowrap; letter-spacing:-.02em }}
.p {{ font-variant-numeric:tabular-nums; font-size:14px }}
.s.done {{ color:var(--ok); font-weight:700 }} .s.running {{ color:var(--run); font-weight:700 }}
.s:not(.done):not(.running) {{ color:var(--faint) }}
.facts li {{ display:flex; align-items:baseline; gap:.6ch; padding:2px 0 }}
.facts .dots {{ flex:1; border-bottom:1.5px dotted var(--faint); transform:translateY(-4px); min-width:2ch }}
.facts .n {{ font-variant-numeric:tabular-nums; white-space:nowrap }}
.foot {{ position:absolute; left:0; right:0; bottom:22px; text-align:center; color:var(--faint); font-size:13px }}
@media (max-width:620px) {{ .page::before {{ display:none }} .work li {{ grid-template-columns:1fr }} .page {{ min-height:0 }} }}
</style></head><body>
<article class="page">
  <div class="top"><a href="index.html">← Index</a><a href="Home.html">Wiki</a><a href="timelines/timeline.html">Timeline</a><a href="everything.html">Everything</a></div>
  <h1>Archive&nbsp;&nbsp;status</h1>
  <div class="sub">Typed {now} · retyped every 30 seconds</div>
  <h2>Work in progress:</h2><ul class="work">{rows}</ul>
  <h2>The archive holds:</h2><ul class="facts">{srows}</ul>
  <div class="foot">An archive by Anthony Peter Kuzub · WBSps.Kuzub.com · WBSps.ca</div>
</article>
<script src="_catalog/wbs_scan.js"></script></body></html>'''
    with open(os.path.join(ROOT, 'status.html'), 'w', encoding='utf-8') as f:
        f.write(page)


if __name__ == '__main__':
    main()
