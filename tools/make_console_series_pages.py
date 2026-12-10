#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Write the console series pages, PAGES/Series-<name>.md and .html, for Renaissance, R2K and R2K Cool Grey.

The facts of each series (what it is, read from its manuals; dated evidence; sizes; modules; specifications) are in
SERIES below, each with where it was read. The files come from 2026/Consoles/Models/R series (Renaissance)/<folder>
(the pipeline's working tree; the same folders are in the CONSOLE.MODEL.R-series-Renaissance clone), each series
taking the files its 'take' rule picks; web thumbnails (<name>_small beside <name>) and traced copies are left out.
Each page shows a large lead picture, the manuals split by section (tools/explode_manual.py, read from the clone's
section READMEs), then every photo, drawing and manual as a Google Drive tile with its note, then the text. The .html is
the markdown rendered into the chrome of PAGES/Project-R2K.html. The consoles index gets a "Console series" section,
index.html rows for R2K and R2K Cool Grey after R1400, the project pages a link, and the CONSOLE.MODEL.R2K clone's
README a "The console" block.

Reads:   2026/Consoles/Models/R series (Renaissance)/**; 2026/_catalog/drive/*.json (Drive ids, make_drive_links.py);
         _catalog/exploded.json; the CONSOLE.MODEL.R-series-Renaissance clone (section READMEs); PAGES/Project-R2K.html
Writes:  PAGES/Series-Renaissance, Series-R2K, Series-R2K-Cool-Grey (.md and .html); PAGES/Consoles.md/.html (the
         section); index.html (series rows); PAGES/Project-Renaisance.* and Project-R2K.* (a link, once);
         README.md of the CONSOLE.MODEL.R2K clone (the block between <!-- console: --> markers)
Status:  active
Rerun:   safe: the pages are rewritten whole and every inserted section or row is replaced, not doubled
Needs:   python package markdown

Usage:
    python3 tools/make_console_series_pages.py --help
    python3 tools/make_console_series_pages.py      # write the three series pages and the links to them

Tutorial:
    1. Change a fact in SERIES (with its source in the archive), or add files to the series' folders.
    2. If a manual was split since, run tools/explode_manual.py first so its sections show here.
    3. Run it; it prints each page with its file count. Open PAGES/Series-R2K.html: lead picture, sections, tiles.
    4. Check `git diff --stat` touches only the pages named above; commit WBSps.ca with explicit paths and the
       CONSOLE.MODEL.R2K clone's README in its own repo.

Related: tools/explode_manual.py, tools/make_project_repos.py, tools/pipeline/make_drive_links.py, tools/wbs_home.py
"""
import argparse
import glob
import html as H
import json
import os
import re
import sys
from urllib.parse import quote

import markdown

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import wbs_home  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Y = os.path.join(ROOT, '2026')
PAGES = os.path.join(ROOT, 'WBSps.ca', 'PAGES')
RS = 'Consoles/Models/R series (Renaissance)'
FOOT = 'Archive: Anthony Peter Kuzub · [WBSps.ca](https://WBSps.ca)'
SHOWN = ('.pdf', '.jpg', '.jpeg', '.png', '.gif', '.tif', '.tiff', '.docx', '.doc', '.wpg')
PHOTO_DIRS = ('Renaisance Console', 'WBS renaisance console')

# The modules each Cool Grey manual section names (Cool Grey Manual, Input Modules Manual); the rest of R2K/ is the R2K.
COOL = re.compile(r'Cool Grey|INPUT MODULES MANUAL|\bR2(?:4\d|50|58|59)\b', re.I)


def yt(y):
    return f'{y}|{int(y) - 1967}'


def ylink(y):
    bar = yt(y).replace('|', '\\|')   # the | escaped inside a markdown table
    return f'[{bar}](Year-{y}.md)'


SERIES = {
    'Renaissance': dict(
        title='Renaissance — Stereo Radio Audio Console',
        dirs=['Renaisance', 'Renaisance Console', 'WBS renaisance console'],
        take=lambda rel: True,
        next='R2K', lead='Screen shot 2010-03-25 at 9.20.22',
        about=[
            'The Renaissance is Ward-Beck Systems\' standard stereo radio audio console of the 1990s, built from the M900 '
            'series of modules in a desk-top frame with a meter bridge. It came in three standard sizes, MKI, MKII and '
            'MKIII, each with its own control panel (CPMK I, II, III); each standard console shipped with a test '
            'result, a module list, the product manuals of its modules and its system drawings.',
            'Its mixing buses (from the console summing-bus drawing): MUSIC and VOICE program, MIX, CUE, AUX, '
            'with inserts and metering. Custom consoles were drawn from it under job numbers 940238 and 940444 (1994).',
            'It was followed by the [R2K](Series-R2K.md) (the "Renaissance R2K Audio Console") and the '
            '[R2K Cool Grey](Series-R2K-Cool-Grey.md). The earlier R series of 1990 (R1400, R2200, R2400) is on the '
            '[R1400](R1400.md) page.',
        ],
        evidence=[
            (1994, 'drawing numbers 940238-02-070, 940238-02-080, 940444-02-100, 940444-02-200: the Renaissance module '
                   'schematics (job numbers, first two digits the year)'),
            (1997, 'MKI, MKII and MKIII manuals: every system drawing (MKIL03 … MKIIIL33) issue 1/97'),
            (2010, 'screen shots of the Renaissance console, 2010-03-25'),
        ],
        marks=('Size', [
            ('MKI', '25.75 in (654 mm)', '24-5/8 in', 'CPMK I'),
            ('MKII', '37.75 in (959 mm)', '36-5/8 in', 'CPMK II'),
            ('MKIII', '49.75 in (1264 mm)', '48-5/8 in', 'CPMK III'),
        ], 'All three: 7.50 in (190 mm) above the desk, 17.20 in (437 mm) total height, 24.85 in (631 mm) deep; '
           'desk cutout 22-3/16 in deep (tolerance −0.0 / +1/16 in).'),
        modules=[
            ('M901A', 'Input Module'), ('M901B', 'Mic Input Module'), ('M901C', 'Stereo Line Input Module'),
            ('M901D', 'Stereo Input Module'), ('M901E', 'Stereo Input Module'),
            ('M905A', 'Control Room Monitor Module'), ('M905B', 'Studio Monitor Module'),
            ('M907', 'Summing / Program Output Amplifier Module'), ('M908', 'Dual 10×1 Stereo Selector Module'),
            ('M909', 'Meter Mix / Minus Module'), ('M922', 'Stereo Equalizer Module'), ('M922A', 'Mono Equalizer Module'),
            ('M924B', 'Power Supply'), ('TMR-IR', 'Timer'), ('CLK-IR', 'Clock'),
            ('CPMK', 'Control Panel (CPMK I / II / III)'),
        ],
        modules_from='the "List of separately supplied standard product manuals" in the MKI and MKIII manuals',
        specs=[
            ('Mic inputs', '150 Ω source; input impedance greater than 1500 Ω balanced; sensitivity −60 to −30 dBm, '
                           'continuously variable; 23 dB headroom'),
            ('Line inputs', '600 Ω or less source; input impedance greater than 20 kΩ balanced; sensitivity −10 to '
                            '+10 dBu, continuously variable; 23 dB headroom'),
            ('Program outputs', '60 Ω balanced, into 600 Ω or greater; +4 dBu nominal, +27 dBm maximum'),
            ('Monitor outputs', '60 Ω balanced, into 600 Ω or greater; +20 dBu maximum'),
            ('Frequency response', '±0.25 dB 30 Hz – 15 kHz; ±0.5 dB 20 Hz – 20 kHz'),
            ('Distortion (THD)', 'line channels less than 0.07 %, mic channels less than 0.2 %, 20 Hz – 20 kHz at +14 dBu'),
            ('Noise', 'mic EIN lower than −125 dBm; high level S/N greater than 85 dB below +14 dBu, 20 Hz – 20 kHz'),
            ('Crosstalk / separation', 'greater than 75 dB / left-right greater than 60 dB'),
            ('Power', '85–264 V ac, 47–63 Hz'),
        ],
        specs_from='"Renaissance Stereo Radio Consoles — Technical Specifications", MKI manual pp. 59–60',
    ),
    'R2K': dict(
        title='R2K — Renaissance R2K Audio Console',
        dirs=['R2K'],
        take=lambda rel: not COOL.search(os.path.basename(rel)),
        prev='Renaissance', next='R2K-Cool-Grey', lead='R2K - Manual.pdf',
        about=[
            'The R2K ("Renaissance R2K Audio Console") is the successor of the [Renaissance](Series-Renaissance.md): '
            'a stereo radio console of R200 modules, drawn from 1998 to 2000. Its technical instruction manual has '
            'one section per module, then the console diagrams, the guest turret and the Torpey clock '
            '(the remote time display by Torpey Controls & Engineering).',
            'The R201 and R221 stereo input modules accept two balanced stereo inputs, A or B, with front-panel trims '
            'for left and right; MONO sums left and right. Stereo balanced insert points come before the FADER and '
            'CHANNEL ON switch (bypass jumpers on the board); CUE is pre-fader, pre-CHANNEL ON, to the cue speaker in '
            'the meter bridge. The signal can be assigned to stereo PROGRAM 1–4 and MONO MIX 1–2, all buses balanced; '
            'the R221 adds front-panel send levels to MONO MIX 1 and 2. A stereo DIRECT output follows CHANNEL ON, '
            'and every switch has an LED. DIP switches on each input set its mode of external control: four control '
            'inputs and four control outputs (CH ON, CH OFF, A SEL, tallies, cue) in eight preset modes.',
            'Followed by the [R2K Cool Grey](Series-R2K-Cool-Grey.md).',
        ],
        evidence=[
            (1998, '"NOV 11, 1998" on the R2K functional diagram and the R202 and R205 functionals'),
            (1999, '32 dated drawings, Jan 21 1999 (R202 schematic) to Dec 1 1999 (R221 issue 2)'),
            (2000, 'R210 studio monitor schematics, Oct 27 2000; R253, Jan 27 2000'),
            (2002, 'guest turret, Jan 2 2002'),
            (2007, 'manual cover: "Renaissance R2K Audio Console, as of May 1st 2007"'),
        ],
        modules=[
            ('R201', 'Stereo Input Module'), ('R221', 'Stereo Input Module, with MONO MIX send levels'),
            ('R202', 'Stereo Output Module'), ('R203', 'Control Room Monitor Module'), ('R204', 'Studio Monitor Module'),
            ('R205', '8 × 2 Stereo Line Selector'), ('R206', 'Utility Module (R206, R206A)'),
            ('R207', 'Stereo Input Module'), ('R208', 'Equalizer Module'), ('R209', 'Clean Feed Module (R209, R209A)'),
            ('R210', 'Studio Monitor Module'), ('R251', 'module address board (12, 20 and 28 channel consoles)'),
            ('R253', 'meter board'), ('R257', 'schematic'), ('Turret', 'Guest turret'), ('Torpey', 'Torpey clock (remote time display)'),
        ],
        modules_from='the section titles of the R2K manual (sections 1–12) and the drawings',
    ),
    'R2K-Cool-Grey': dict(
        title='R2K Cool Grey — Radio Audio Console',
        dirs=['R2K'],
        take=lambda rel: bool(COOL.search(os.path.basename(rel))),
        prev='R2K', lead='Cool Grey Manual',
        about=[
            'The Cool Grey is the R2K in its later form: the same console layout and manual (turret, Torpey clock, '
            'console drawings) with the R240 / R250 modules. The R241 Stereo Input Module is "the basic input '
            'channel module for the Cool Grey radio audio console series"; the R242 adds individual level controls on '
            'the two mono sends; the R243 and R244 are the R241 and R242 with a SAS CD8 router control head in place '
            'of the A / B / MONO input selector, taking one stereo input from the SAS router.',
            'Except for the four right-hand positions, any input module fits any slot. Inserts come before the FADER '
            'and CHANNEL ON; the signal goes to any of four stereo program or two mono send buses, all balanced, with '
            'a stereo DIRECT output after the fader. Each input has four programmable control inputs and four outputs '
            '(eight modes), can drive the MUTE A, B, C, AUTO CUE or TIMER RESET buses, and has an RS485 serial port '
            'so some functions can be under serial control.',
        ],
        evidence=[
            (2003, 'Cool Grey manual: the Torpey clock section in its fifth edition, March 2003'),
            (2005, 'R241 input module drawings, issues 5 and 6, to Dec 2005'),
        ],
        modules=[
            ('R241', 'Stereo Input Module (A / B / MONO)'), ('R242', 'Stereo Input Module with mono send levels'),
            ('R243', 'Stereo Input Module with SAS CD8 router control head'), ('R244', 'R242 with SAS CD8 router control head'),
            ('R245', 'Stereo Output Module'), ('R246', 'Control Room Monitor Module'), ('R247', 'Studio Monitor Module'),
            ('R248', 'Utility Module'), ('R249', 'manual section 6'), ('R250', 'Studio Monitor Module (studio I/O board)'),
            ('R258', 'Clean Feed Module'), ('R259', 'Equalizer Module'), ('Turret', 'Guest turret'), ('Torpey', 'Torpey clock'),
        ],
        modules_from='the section titles of the Cool Grey manual and the Input Modules manual',
    ),
}


def load_drive():
    m = {}
    for f in glob.glob(os.path.join(Y, '_catalog', 'drive', '*.json')):
        m.update(json.load(open(f, encoding='utf-8')))
    return m


def original(path):
    """The note's "Original file" (where the file came from), as a Drive-map key."""
    note = path + '.md'
    if os.path.exists(note):
        m = re.search(r'\*\*Original file:\*\* `([^`]+)`', open(note, encoding='utf-8').read(4000))
        if m:
            return '../' + m.group(1)


def drive_of(rel, path, drive):
    for k in (rel, rel.replace(RS + '/', 'Consoles/1990-1999/'), original(path)):
        if k and k in drive:
            return drive[k]


def view(d):
    return f'https://drive.google.com/file/d/{d[0]}/view' + (f'?resourcekey={quote(d[1])}' if len(d) > 1 and d[1] else '')


def thumb(d):
    return f'https://drive.google.com/thumbnail?sz=w480&id={d[0]}' + (f'&resourcekey={quote(d[1])}' if len(d) > 1 and d[1] else '')


def big(d):
    return f'https://drive.google.com/thumbnail?sz=w1600&id={d[0]}' + (f'&resourcekey={quote(d[1])}' if len(d) > 1 and d[1] else '')


def tile(d, n, rel, p, dv):
    """A gallery tile: the picture (or a PDF's first page) from Google Drive, its name, its note."""
    src = thumb(dv) if dv else '../2026/' + quote(rel)
    note = f'<a href="{H.escape(viewer(rel + ".md"))}" style="color:var(--faint)">note</a>' if os.path.exists(p + '.md') else ''
    return (f'<div><a href="{H.escape(view(dv) if dv else viewer(rel))}"><img loading="lazy" src="{H.escape(src)}" '
            f'alt="{H.escape(label(n, d))}" data-f="{H.escape(rel)}" data-size="320" onerror="wbsOff(this)" '
            f'style="height:150px">{H.escape(label(n, d))}</a>{note}</div>')


def viewer(rel):
    return '../viewer.html?f=' + quote('2026/' + rel, safe='/()')   # the site's viewer (2026/ is not published)


def files_of(s):
    out = []
    for d in s['dirs']:
        base = os.path.join(Y, RS, d)
        names = set(os.listdir(base))
        stems = {os.path.splitext(n)[0] for n in names}
        for n in sorted(names):
            stem, ext = os.path.splitext(n)
            if ext.lower() not in SHOWN or '(traced)' in n:
                continue
            if stem.endswith('_small') and stem[:-6] in stems:
                continue                                   # a web thumbnail of the picture beside it
            rel = f'{RS}/{d}/{n}'
            if s['take'](rel):
                out.append((d, n, rel, os.path.join(base, n)))
    return out


def kind(d, n):
    ext = os.path.splitext(n)[1].lower()
    if d in PHOTO_DIRS:
        return 'photo'
    if re.search(r'manual|guide|setup|DIP SWITCH|report|newsletter|Guest Turret|MODIFIED|R201R207|R201 R221 Input|\bone\b|\bfile\b|1st|MKI', n, re.I) \
            or ext in ('.docx', '.doc'):
        return 'manual'
    return 'drawing'


def label(n, d):
    stem, ext = os.path.splitext(n)
    tag = '' if ext.lower() in ('.pdf', '.jpg', '.jpeg', '.png') else f' ({ext[1:].lower()})'
    return re.sub(r'^\d{4} - (?:' + re.escape(d) + r'|R2K|Renaisance) - ', '', stem) + tag


CLONE_REPO = 'CONSOLE.MODEL.R-series-Renaissance'   # its clone: wbs_home.repo_dir(CLONE_REPO), looked up when used
EXPLODED = os.path.join(ROOT, 'WBSps.ca', '_catalog', 'exploded.json')


def exploded(s):
    """The manuals split into a folder per section (tools/explode_manual.py), in this series' folders: [(title, folder
    rel to the clone, [(section, pages, note, first piece rel to the site)])]."""
    out = []
    CLONE = wbs_home.repo_dir(CLONE_REPO)
    for d in s['dirs']:
        for sub in sorted(os.listdir(os.path.join(CLONE, d))) if os.path.isdir(os.path.join(CLONE, d)) else []:
            rd = os.path.join(CLONE, d, sub, 'README.md')
            if not os.path.exists(rd) or not s['take'](f'{RS}/{d}/{sub}'):
                continue
            txt = open(rd, encoding='utf-8').read()
            if '| Section | Pages |' not in txt:
                continue
            title = re.search(r'^# (.+)$', txt, re.M).group(1)
            rows = []
            for m in re.finditer(r'^\| \[([^\]]+)\]\([^)]*\) \| ([^|]*) \| ([^|]*) \|$', txt, re.M):
                sec = m.group(1)
                pdfs = sorted(f for f in os.listdir(os.path.join(CLONE, d, sub, sec)) if f.endswith('.pdf'))
                first = os.path.relpath(os.path.join(CLONE, d, sub, sec, pdfs[0]), ROOT).replace(os.sep, '/') if pdfs else None
                rows.append((sec, m.group(2).strip(), m.group(3).strip(), first))
            out.append((title, f'{d}/{sub}', rows))
    return out


def page(key, s, drive):
    files = files_of(s)
    name = key.replace('-', ' ')
    md = ['---', 'type: "console series"', f'title: "{name}"', 'category: "CONSOLE"',
          f'year: {s["evidence"][0][0]}', 'tags: ["console series", "console", "radio"]', '---', '',
          f'# {s["title"]}', '', '[← Consoles & jobs](Consoles.md)', '', '|  |  |', '|---|---|',
          '| Type | console series |', '| Maker | Ward-Beck Systems Ltd., 841 Progress Avenue, Scarborough, Ontario |',
          f'| Dated evidence | {", ".join(ylink(y) for y, _ in s["evidence"])} |']
    if s.get('prev'):
        md.append(f'| Before it | [{s["prev"].replace("-", " ")}](Series-{s["prev"]}.md) |')
    if s.get('next'):
        md.append(f'| After it | [{s["next"].replace("-", " ")}](Series-{s["next"]}.md) |')
    md += [f'| Folder | [{d}](../2026/{quote(RS + "/" + d)}/) |' for d in s['dirs']]
    md += [f'| Files | {len(files)} |', '']
    groups = {'photo': [], 'manual': [], 'drawing': []}
    gone = set(json.load(open(EXPLODED, encoding='utf-8'))) if os.path.exists(EXPLODED) else set()
    files = [f for f in files if f[1] not in gone]   # a package split into sections is shown by section below
    for d, n, rel, p in files:
        groups[kind(d, n)].append((d, n, rel, p, drive_of(rel, p, drive)))
    every = groups['photo'] + groups['drawing'] + groups['manual']
    lead = next((f for f in every if s.get('lead') and s['lead'] in f[1]), every[0] if every else None)
    if lead:                                           # the pictures first: one large, then every one as a tile
        d, n, rel, p, dv = lead
        src = big(dv) if dv else '../2026/' + quote(rel)
        md += ['<p class="lead" style="margin:6px 0 18px"><a href="' + H.escape(view(dv) if dv else viewer(rel)) + '">'
               f'<img src="{H.escape(src)}" alt="{H.escape(label(n, d))}" data-f="{H.escape(rel)}" data-size="1200" '
               'onerror="wbsOff(this)" style="display:block;width:100%;max-height:560px;object-fit:contain;'
               'background:#fff;border:1px solid var(--rule)"></a>'
               f'<small>{H.escape(label(n, d))}</small></p>', '']
    for title, folder, rows in exploded(s):
        gh = 'https://github.com/WardBeckSystems/CONSOLE.MODEL.R-series-Renaissance/tree/main/' + quote(folder)
        md += [f'## {title}', '', f'By section, a folder each ([on GitHub]({gh})):', '', '| Section | Pages | |', '|---|---|---|']
        md += [f'| [{sec}](../viewer.html?f={quote(first)}) | {pg} | {what} |' if first else f'| {sec} | {pg} | {what} |'
               for sec, pg, what, first in rows] + ['']
    for k, title in (('photo', 'Photos'), ('drawing', 'Drawings'), ('manual', 'Manuals and documents')):
        if groups[k]:
            md += [f'## {title} ({len(groups[k])})', '',
                   '<div class="thumbs" style="grid-template-columns:repeat(auto-fill,minmax(170px,1fr))">']
            md += [tile(*f) for f in groups[k]] + ['</div>', '']
    md += ['## The series', ''] + [p + '\n' for p in s['about']]
    md += ['## Dated evidence', '', '| Year | Evidence |', '|---|---|'] + [f'| {ylink(y)} | {e} |' for y, e in s['evidence']]
    md += ['', '_File names in the archive start with 1994 for the whole R series folder; the dates above are read from the files themselves._', '']
    if s.get('marks'):
        title, rows, note = s['marks']
        md += ['## Sizes', '', '| Mark | Width | Desk cutout width | Control panel |', '|---|---|---|---|']
        md += [f'| {a} | {b} | {c} | {d} |' for a, b, c, d in rows] + ['', note, '']
    md += ['## Modules', '', f'_From {s["modules_from"]}._', '', '| Module | What it is |', '|---|---|']
    for code, what in s['modules']:
        md.append(f'| {f"[{code}]({code}.md)" if os.path.exists(os.path.join(PAGES, code + ".md")) else code} | {what} |')
    md.append('')
    if s.get('specs'):
        md += ['## Specifications', '', f'_{s["specs_from"]}._', '', '|  |  |', '|---|---|']
        md += [f'| {a} | {b} |' for a, b in s['specs']] + ['']
    md += ['---', FOOT, '']
    return '\n'.join(md), len(files)


def shell():
    """Head and foot of the wiki pages (the archive's paper look), from an existing page."""
    s = open(os.path.join(PAGES, 'Project-R2K.html'), encoding='utf-8').read()
    head = s[:s.index('<h1')]
    tail = s[s.index('<div class="foot">'):]
    return head, tail


def to_html(md, title, src):
    head, tail = shell()
    body = md.split('---\n', 2)[2] if md.startswith('---') else md
    body = body.rsplit('\n---\n', 1)[0]
    h = markdown.markdown(body, extensions=['tables'])
    h = re.sub(r'href="(?!https?:|\.\./)([^"#]+)\.md', r'href="\1.html', h)
    head = re.sub(r'<title>[^<]*</title>', f'<title>{H.escape(title)}</title>', head)
    tail = re.sub(r'generated from [^<]*', f'generated from {src}', tail)
    return head + h + tail


def link_index(made):
    """The "Console series" section in Consoles.md/.html, a link on the project pages."""
    rows = ['## Console series', '', '| Series | What it is | Files |', '|---|---|---|']
    rows += [f'| [{k.replace("-", " ")}](Series-{k}.md) | {SERIES[k]["title"].split(" — ")[1]} | {n} |' for k, n in made]
    sec = '\n'.join(rows) + '\n\n'
    f = os.path.join(PAGES, 'Consoles.md')
    s = open(f, encoding='utf-8').read()
    s = re.sub(r'## Console series\n.*?(?=^## )', '', s, flags=re.S | re.M)
    s = s.replace('## Console models\n', sec + '## Console models\n', 1)
    open(f, 'w', encoding='utf-8').write(s)
    f = os.path.join(PAGES, 'Consoles.html')
    s = open(f, encoding='utf-8').read()
    s = re.sub(r'<h2>Console series</h2>.*?(?=<h2>)', '', s, flags=re.S)
    part = re.sub(r'href="([^"#:]+)\.md', r'href="\1.html', markdown.markdown(sec, extensions=['tables']))
    s = s.replace('<h2>Console models</h2>', part + '\n<h2>Console models</h2>', 1)
    open(f, 'w', encoding='utf-8').write(s)
    f = os.path.join(ROOT, 'WBSps.ca', 'index.html')
    s = open(f, encoding='utf-8').read()
    s = re.sub(r'<li class="row" data-code="[^"]*" data-m="(?:R2K|R2K Cool Grey)" data-n="[^"]*" data-cat="Models" data-series>.*?</li>', '', s)
    rows = ''.join(f'<li class="row" data-code="{k.lower().replace("-", " ")}  " data-m="{k.replace("-", " ")}" '
                   f'data-n="{H.escape(SERIES[k]["title"].split(" — ")[1])}" data-cat="Models" data-series>'
                   f'<a href="PAGES/Series-{k}.html">{k.replace("-", " ")}</a><span class="ti">{H.escape(SERIES[k]["title"].split(" — ")[1])}</span>'
                   f'<span class="nm"></span><span class="ctx">{n} files</span><span>{yt(SERIES[k]["evidence"][0][0])}</span></li>'
                   for k, n in made if k.startswith('R2K'))
    i = s.index('data-m="R1400"'); j = s.index('</li>', i) + 5
    s = s[:j] + rows + s[j:]
    open(f, 'w', encoding='utf-8').write(s)
    for proj, key in (('Project-Renaisance', 'Renaissance'), ('Project-R2K', 'R2K')):
        line = f'Console series: [{key}](Series-{key}.md)' + (' · [R2K Cool Grey](Series-R2K-Cool-Grey.md)' if key == 'R2K' else '')
        for ext in ('.md', '.html'):
            f = os.path.join(PAGES, proj + ext)
            s = open(f, encoding='utf-8').read()
            if 'Console series:' in s:
                continue
            if ext == '.md':
                s = s.replace('[← Consoles & projects](Consoles.md)\n', f'[← Consoles & projects](Consoles.md)\n\n{line}\n', 1)
            else:
                part = re.sub(r'href="([^"#:]+)\.md', r'href="\1.html', markdown.markdown(line)).strip()
                s = s.replace('&amp; projects</a></p>', '&amp; projects</a></p>\n' + part, 1)
            open(f, 'w', encoding='utf-8').write(s)


def repo_readme():
    """CONSOLE.MODEL.R2K (the R2K's own repo, what the index's model list opens): its console page and manuals."""
    f = os.path.join(wbs_home.repos()['CONSOLE.MODEL.R2K'], 'README.md')
    s = open(f, encoding='utf-8').read()
    site = 'https://wardbecksystems.github.io/WBSps.ca/PAGES/'
    gh = 'https://github.com/WardBeckSystems/CONSOLE.MODEL.R-series-Renaissance/tree/main/'
    blk = ['<!-- console: tools/make_console_series_pages.py -->', '## The console', '',
           f'The R2K console page: [{SERIES["R2K"]["title"]}]({site}Series-R2K.html) — its manuals by section, drawings, '
           f'modules and dated evidence; the later [R2K Cool Grey]({site}Series-R2K-Cool-Grey.html).', '',
           'Manuals, a folder per section:', '']
    for key in ('R2K', 'R2K-Cool-Grey'):
        blk += [f'- [{t}]({gh}{quote(folder)})' for t, folder, _ in exploded(SERIES[key])]
    blk += ['<!-- /console -->']
    s = re.sub(r'<!-- console: .*?<!-- /console -->\n*', '', s, flags=re.S)
    i = s.index('<!-- simulations') if '<!-- simulations' in s else len(s)
    s = s[:i] + '\n'.join(blk) + '\n\n' + s[i:]
    open(f, 'w', encoding='utf-8').write(s)


def main():
    argparse.ArgumentParser(description='Write PAGES/Series-<name> for the Renaissance, R2K and R2K Cool Grey '
                            'consoles, and the links to them.').parse_args()
    drive = load_drive()
    made = []
    for key, s in SERIES.items():
        md, n = page(key, s, drive)
        base = os.path.join(PAGES, f'Series-{key}')
        open(base + '.md', 'w', encoding='utf-8').write(md)
        open(base + '.html', 'w', encoding='utf-8').write(to_html(md, s['title'], f'Series-{key}.md'))
        made.append((key, n))
        print(f'PAGES/Series-{key}: {n} files')
    link_index(made)
    repo_readme()


if __name__ == '__main__':
    main()
