#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Read every device's inputs, outputs, power and control from its own documents, for devices without an RTO-144 sheet.

Ward-Beck's manuals and connector-layout sheets name every pin's signal ("600 OHM INPUT", "AUX 'A' DIRECT OUT +",
"+24V", "SOLO TALLY OUTPUT", "AUDIO COMMON"). Ports: on the pages about connections (connector, pin, terminal, edge,
wiring, layout …) every short label-like line is sorted by its words into power, ground, input, output or control; a
balanced pair ("… OUTPUT +" and "… OUTPUT -") is one port; supply rails are also read from prose ("±24 Volts DC").
Pins: every contact a page gives a number and a signal, with how sure the reading is: high (the RTO-144 sheet, or a
connector-layout page listing "pin  signal"), medium (the rows of a rear-view drawing fitted by word positions, or a
sentence of the manual), low (a P2-7 / J1-3 call-out on a schematic), variant (none of its own: a variant's pins,
drawn faded). A pin no page names is not listed.

Reads:   DB tables modules, files, documents, pages, pages_spell (ocr_spell.py), training_boxes (make_training.py);
         ROOT_2026/Engineering/RTO-144/<code>/<code>.rto144.json (ROOT_2026 = WBSps.ca/2026, the archive working tree)
Writes:  DB tables io_ports and io_pins (dropped and rebuilt); ROOT_2026/Engineering/IO/<CODE>.io.json (RTO-144 sheet
         shape, derived: true) and <CODE>.pins.json; the old *.io.json / *.pins.json there are removed first
Status:  active (run_all.sh, after import_cam.py; make_wiki.py draws the results with wbs_spice.js and wbs_pinout.py)
Rerun:   safe; tables and files are rebuilt from the documents each time
Needs:   standard library only

Usage:
    python3 tools/pipeline/make_io.py --help
    python3 -I tools/pipeline/make_io.py [DB_PATH] [ROOT_2026]    # rebuild Engineering/IO and the two tables
    (no --dry-run: reading and writing are interleaved; run it on a copy of the database to try a change)

Tutorial:
    1. Run after OCR, ocr_spell.py and make_training.py --detect (the rear-view word boxes), as run_all.sh does.
    2. Read the two lines: devices that name connections (ports), and devices with pins of their own / from a variant.
    3. Check one device: Engineering/IO/<CODE>.pins.json lists each pin with the file, page and quote it came from.
    4. A wrong pin is a wrong reading; fix the OCR or the vocabulary here (VOCAB, OCR_FIX), never the JSON by hand.
    5. Then make_wiki.py and make_html.py draw the connections on the device pages.

Related: tools/pipeline/wbs_pinout.py, tools/pipeline/make_wiki.py, tools/pipeline/make_contents.py, tools/pipeline/ocr_spell.py
"""
import argparse, json, os, re, sqlite3
from collections import defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
TOP = os.path.dirname(os.path.dirname(HERE))   # the WBSps.ca repo
DB = ROOT = OUT = None   # set by main() from the command line
ABOUT_PINS = re.compile(r'(?i)connector|\bpins?\b|terminal|edge|wiring|connections?|layout|\bP\d\b|\bJ\d\b|pin.?out|rear panel')
POWER = re.compile(r'^([+-])\s?(\d{1,2}(?:\.\d)?)\s?V(?:DC|OLTS?)?\b|\b(VCC|VEE|VDD|VSS)\b', re.I)
GROUND = re.compile(r'\b(GND|GROUND|COMMON|CHASSIS|EARTH)\b', re.I)
INPUT = re.compile(r'\b(INPUTS?|IN|I/P|RETURN|RTN|RCV|RECEIVE)\b', re.I)
OUTPUT = re.compile(r'\b(OUTPUTS?|OUT|O/P|SEND|DRIVE)\b', re.I)
CONTROL = re.compile(r'\b(TALLY|CTL|CONTROL|ENABLE|EN|RESET|CLK|CLOCK|LOGIC|REMOTE|MUTE|START|STOP|ON/OFF|CUE|SOLO|PFL|RELAY|LAMP|LED|SWITCH)\b', re.I)
PIN = re.compile(r'^(?:(P\d{1,2})[-\s])?(\d{1,2})[\s.:)-]+(?=[A-Z+-])', re.I)
SIGN = re.compile(r'\s*(?:\(\s*[+-]\s*\)|[+-]|\b(?:HI|LO|HOT|COLD)\b)\s*$', re.I)
LIMIT = 16   # per kind, per device: a manual can list every pin of a console


RAIL = re.compile(r'(±|\+/-|[+-])\s?(\d{1,2}(?:\.\d)?)\s?(?:V\b|VDC|V DC|VOLTS?\b)', re.I)   # in prose too: "±24 Volts DC"


def label(line):
    """A connection label, or None: short, mostly capitals, no sentence, no OCR debris."""
    s = re.sub(r'\s+', ' ', line).strip(' .,;:|_~*')
    if not 3 <= len(s) <= 42 or len(s.split()) > 7 or re.search(r'[.?!]\s+\w|\b(the|and|is|are|of|to|for|with|when|this)\b', s):
        return None
    if re.search(r'[^A-Za-z0-9 \'&/+()#-]', s) or sum(len(w) == 1 and w not in "AB+-&" for w in s.split()) >= 2:
        return None   # "C~P\"'C'To", "I NSER T IN": read badly
    letters = [c for c in s if c.isalpha()]
    if len(letters) < 2 or sum(c.isupper() for c in letters) / len(letters) < .7:
        return None
    return s.upper()


NOT_A_PIN = re.compile(r'\b(MODULE|ASSEMBLY|ASSEMBL|LAYOUT|COMPONENT|FRAME|TABLE|EEPROM|SCHEMATIC|DRAWING|BLOCK|DIAGRAM|WITH|LOGIC ARRAY|'
                       r'FUNCTIONS?|SYSTEM|CONTROLLERS?|BUFFER|NETWORKS?|DECODE)\b|&', re.I)   # descriptions and headings


def kind_of(s):
    if NOT_A_PIN.search(s):
        return None
    if POWER.search(s) and len(s) <= 14:
        return 'power'
    if GROUND.search(s) and len(s) <= 22:
        return 'ground'
    if OUTPUT.search(s) and INPUT.search(s) and re.search(r'INPUTS?\W+(AND|&)\W*OUTPUTS?', s):
        return None   # a heading: "INPUTS & OUTPUTS"
    if OUTPUT.search(s) and not INPUT.search(s.replace('INSERT', '')):
        return 'out'
    if INPUT.search(s):
        return 'in'
    if CONTROL.search(s):
        return 'control'
    return None


def _json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def _write_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=1)


def main():
    global DB, ROOT, OUT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('db', nargs='?', default=os.path.join(HERE, 'wbs_timeline.db'), help='the timeline database')
    ap.add_argument('root', nargs='?', default=os.path.join(TOP, '2026'), help='the archive working tree (default: WBSps.ca/2026)')
    args = ap.parse_args()
    DB, ROOT = args.db, os.path.abspath(args.root)
    OUT = os.path.join(ROOT, 'Engineering', 'IO')
    ports_main()


def ports_main():
    con = sqlite3.connect(DB, timeout=120)
    con.executescript('DROP TABLE IF EXISTS io_ports; CREATE TABLE io_ports (code TEXT, kind TEXT, signal TEXT, pin TEXT, sha256 TEXT, page INTEGER);')
    mods = {c for c, in con.execute('SELECT code FROM modules')}
    found = defaultdict(lambda: defaultdict(dict))   # code → kind → signal → (pin, sha, page)
    for code, sha, page, text in con.execute('SELECT d.code, d.sha256, p.page, p.text FROM pages p JOIN documents d ON d.id = p.doc_id '
                                             'WHERE d.code IS NOT NULL AND d.code != "" ORDER BY d.code, d.path, p.page'):
        if code not in mods or not text:
            continue
        for m in RAIL.finditer(text):   # its supply rails, wherever the text gives them
            for sign in (('+', '-') if m.group(1) in ('±', '+/-') else (m.group(1),)):
                v = float(m.group(2))
                if v in (5, 12, 15, 24, 28, 48) and len(found[code]['power']) < 6:
                    found[code]['power'].setdefault(f'{sign}{v:g}V', (None, sha, page))
        if not ABOUT_PINS.search(text):
            continue
        for line in text.splitlines():
            pin = None
            m = PIN.match(line.strip())
            if m:
                pin = (m.group(1) + '-' if m.group(1) else '') + m.group(2)
                line = line.strip()[m.end():]
            s = label(line)
            if not s:
                continue
            parts = re.split(r'(?<=\S) (?=(?:INPUT|OUTPUT)\b)', s)   # "INPUT 14 LEFT INPUT 14 RIGHT" is two labels
            if len(parts) > 1:
                s = parts[0]
            k = kind_of(s)
            if not k:
                continue
            base = SIGN.sub('', s).strip() if k in ('in', 'out') else s
            if k == 'power':
                pm = POWER.search(s)
                base = (f'{pm.group(1)}{float(pm.group(2)):g}V' if pm.group(2) else pm.group(3).upper())
            key = re.sub(r'[^A-Z0-9]', '', base)
            if base and len(found[code][k]) < LIMIT and not any(key in re.sub(r'[^A-Z0-9]', '', b) or re.sub(r'[^A-Z0-9]', '', b) in key
                                                                for b in found[code][k]):
                found[code][k][base] = (pin, sha, page)
    os.makedirs(OUT, exist_ok=True)
    for f in os.listdir(OUT):   # written fresh each time
        if f.endswith('.io.json'):
            os.remove(os.path.join(OUT, f))
    rto_dir = os.path.join(ROOT, 'Engineering', 'RTO-144')
    have_rto = {c for c in os.listdir(rto_dir) if os.path.exists(os.path.join(rto_dir, c, f'{c}.rto144.json'))
                and _json(os.path.join(rto_dir, c, f'{c}.rto144.json')).get('audio')} if os.path.isdir(rto_dir) else set()
    cols = [c[1] for c in con.execute('PRAGMA table_info(modules)')]   # "name" arrives with make_wiki.py, later in a fresh build
    names = dict(con.execute('SELECT code, name FROM modules')) if 'name' in cols else {}
    rows, written = [], 0
    for code, kinds in found.items():
        for k, sigs in kinds.items():
            rows += [(code, k, s, p, h, pg) for s, (p, h, pg) in sigs.items()]
        ins, outs = list(kinds.get('in', {}).items()), list(kinds.get('out', {}).items())
        if not (ins or outs) or not (kinds.get('power') or kinds.get('ground') or (ins and outs)):
            continue   # a page that only mentions an input in passing
        audio = [{'port': f'I{n}', 'signal': s.title(), 'dir': 'in', 'pos': p or f'I{n}P', 'neg': f'I{n}N', 'src_page': pg}
                 for n, (s, (p, h, pg)) in enumerate(ins, 1)] + \
                [{'port': f'O{n}', 'signal': s.title(), 'dir': 'out', 'pos': p or f'O{n}P', 'neg': f'O{n}N', 'src_page': pg}
                 for n, (s, (p, h, pg)) in enumerate(outs, 1)]
        gnd = next(iter(kinds.get('ground', {})), None)
        power = []
        for s, (p, h, pg) in kinds.get('power', {}).items():
            v = re.match(r'([+-]\d+(?:\.\d)?)V', s)
            power.append({'rail': s, 'volts': float(v.group(1)) if v else None, 'supply': p or s, 'ground': gnd or 'GND', 'max_a': None})
        data = {'code': code, 'series': None, 'type': f'{code} - {names.get(code) or ""}'.strip(' -'), 'impedance': {},
                'audio': audio, 'power': power, 'logic': [{'signal': s.title(), 'pin': p or ''} for s, (p, h, pg) in kinds.get('control', {}).items()],
                'ground': list(kinds.get('ground', {})), 'bus_out': [], 'bus_in': [], 'jumpers': [], 'derived': True,
                'sources': sorted({h for k in kinds.values() for (_, h, _) in k.values()}),
                'note': 'Read from the signal names in its own documents; pin numbers where the page gives them. '
                        'The RTO-144 sheet wins wherever there is one.' + (' (this device has one)' if code in have_rto else '')}
        _write_json(os.path.join(OUT, f'{re.sub(r"[^A-Za-z0-9.-]+", "_", code)}.io.json'), data)
        written += 1
    con.executemany('INSERT INTO io_ports VALUES (?,?,?,?,?,?)', rows)
    con.commit()
    print(f'{len(found)} devices name connections; {written} with inputs / outputs and power -> Engineering/IO/')
    pins_main(con, mods, names, rto_dir)


# ------------------------------------------------------------ pins: every contact a page gives a number and a signal
# Out: table io_pins and Engineering/IO/<CODE>.pins.json {code, derived, variant_of, connectors: [{name, rows, letters, size}],
#   pins: [{conn, pin, row, side, signal, kind, conf, how, pair, src: {sha, file, page}, quote, also: [...]}]}, drawn by
#   wbs_pinout.py on the wiki page. Each pin keeps where it was read and how sure the reading is:
#     high     the RTO-144 sheet, or a connector-layout page that lists "pin  signal" line by line
#     medium   the rows of a connector rear-view drawing (word positions fitted to the pin numbers printed on it),
#              or a sentence of the manual ("applied to pins 1 and 2 of the edge connector")
#     low      a P2-7 / J1-3 call-out on a schematic and the words beside it
#     variant  nothing of its own: a variant's pins (M441 shows M441M's), drawn faded
# A pin no page names is not listed.
LETTERS = 'ABCDEFHJKLMNPRSTUVWXYZ'   # edge-connector letters, no G I O Q (M441M's manual: pins 8 and J, 11 and M, 12 and N)
CONF = {'high': 3, 'medium': 2, 'low': 1, 'variant': 0}
HOW = {'table': 5, 'rto-144': 4, 'drawing rows': 3, 'prose': 2, 'schematic': 1}
VOCAB = {'SHIELD', 'INPUT', 'OUTPUT', 'EXTERNAL', 'COMMON', 'CHASSIS', 'GROUND', 'METER', 'STEREO', 'MASTER', 'CONTROL',
         'RETURN', 'SEND', 'TALLY', 'SOLO', 'MONITOR', 'PROGRAM', 'LEFT', 'RIGHT', 'MUTE', 'LAMP', 'DIRECT', 'SUPPLY',
         'BOOSTER', 'FOLDBACK', 'TALKBACK', 'RELAY', 'REMOTE', 'CONTACT', 'REVERB', 'INSERT', 'SIGNAL', 'PREAMP'}
OCR_FIX = [(r'\b1?NPUT\b', 'INPUT'), (r'\bSHTEL[DI]\b|\bSHIELI\b', 'SHIELD'), (r'\bD/RECT\b|\bDRECT\b', 'DIRECT'),
           (r'\b0UT\b', 'OUT'), (r'\bSHELD\b', 'SHIELD'), (r'^#', '±'), (r'\bSUE\b', 'SUB'), (r'\bN/C\b', 'NC')]
SIGWORDS = VOCAB | {'IN', 'OUT', 'OUTPUTS', 'INPUTS', 'COM', 'GND', 'CTL', 'MIC', 'LINE', 'AUX', 'SUB', 'PFL', 'CUE', 'PGM', 'MIX',
                    'BUS', 'BUSS', 'ON', 'OFF', 'CH', 'LED', 'VCC', 'VEE', 'GAIN', 'SET', 'BAL', 'UNBAL', 'HI', 'LO', 'L', 'R', 'A', 'B',
                    'NC', 'ECHO', 'SPARE', 'VU', 'PPM', 'ATT', 'PRE', 'POST', 'FADER', 'TB', 'IFB', 'PL', 'COMMON', 'TIE'}
TOC = re.compile(r'\b(GENERAL|TECHNICAL DATA|PARTS LIST|DESCRIPTION|DRAWINGS?|WARRANTY|INSTALLATION|OPERATION|SPECIFICATIONS?|'
                 r'MAINTENANCE|SECTION|CONTENTS|ALIGNMENT|PROCEDURE|LAYOUT|SCHEMATIC)\b')
PAGE_PINS = re.compile(r'(?i)connector|pin.?outs?|rear view|edge conn|connections')
TAB = re.compile(r'^\s*(?:PIN\s*)?(\d{1,2})(?!\d)\s*([}\]]?)\s*(.*)$', re.I)
PTOK = r'(?:[PJ]\d\s?-\s?)?(?:\d{1,2}|[A-HJ-NPR-Z])(?![\w-])'
PROSE = re.compile(r'\bpins?\s*\(?\s*(' + PTOK + r'(?:\s*(?:,\s*(?:and\s+)?|and\s+|&\s*)' + PTOK + r')*)')
CALLOUT = re.compile(r'(?<![A-Za-z0-9])([PJ])\s?([1-9Zz])\s?[-:]\s?(\d{1,2}|[A-HJ-NPR-Z])(?![A-Za-z0-9])')
SIZE = re.compile(r'(?i)connector\W{0,4}(\d{2})\s*-?\s*pin|(\d{2})\s*-?\s*pin\s+(?:edge\s+|card\s+)?connector')
BOOKISH = re.compile(r'(?i)\b(the|a|an|these|this|its|their|it|of|is|are|appears?|appearing|operates?|available|brought|out|'
                     r'coupled|applied|connected|wired|fed|routed|through|via|to|at|on|from|module|edge|connector|con|nector|'
                     r'card|rear|which|and|while|with|by|means|in|connects?|[PJ]\d)\s*$')
VERB = re.compile(r'\s(?:is|are|appears?|appearing|connects?|operates?|applied|provided|available|will|can|may|which|that|feeds?)\b', re.I)


def clean_label(seg):
    """'SH IELD GND' -> 'SHIELD GND'; None for OCR debris."""
    s = re.sub(r'\s+', ' ', seg.upper()).strip(' .,;:|_~*>')
    for a, b in OCR_FIX:
        s = re.sub(a, b, s)
    w = s.split()
    i = 0
    while i < len(w) - 1:   # a word the scan split in two or three: "SH IELD", "CHA SSI S"
        for n in (3, 2):
            if i + n <= len(w) and ''.join(w[i:i + n]) in VOCAB and w[i] not in VOCAB:
                w[i:i + n] = [''.join(w[i:i + n])]
                break
        i += 1
    s = re.sub(r'^([+-])\s(\d)', r'\1\2', ' '.join(w))   # "- 25 V" -> "-25 V"
    if re.fullmatch(r'[+\-±]?\d{1,2}(\.\d)?\s?V(DC)?', s):
        return s
    w = s.split()
    if not 2 <= len(s) <= 40 or re.search(r"[^A-Z0-9 ±+\-/&'.,()#]", s) or sum(c.isalpha() for c in s) < 2:
        return None
    if sum(len(re.sub(r'[^A-Z]', '', x)) >= 2 or re.fullmatch(r'[+\-±]?\d+(\.\d)?V?|[A-Z0-9]', x) is not None for x in w) < len(w) * .75:
        return None
    return s


def pin_kind(s):
    u = s.upper()
    if re.fullmatch(r'N/?C|NOT (?:USED|CONNECTED)|SPARE|UNUSED|IC', u.strip()):
        return 'nc'
    if re.search(r'\b(GND|GROUND|COM|COMMON|SHIELD|CHASSIS|EARTH|0 ?V)\b', u):
        return 'ground'
    if re.search(r'(^|\s)[+\-±]\s?\d{1,2}(\.\d)?\s?V|\b\d{1,2}\s?(V|VOLTS?)\b.*\b(SUPPLY|DC|REG)|\b(SUPPLY|VCC|VEE|VDD|POWER)\b', u):
        return 'power'
    if re.search(r'\b(CTL|CONTROL|TALLY|LAMP|LOGIC|RELAY|REMOTE|ENABLE|RESET|CLK|CLOCK|STATUS|CONTACT|TIE|ON/OFF|MUTE|'
                 r'START|STOP|CH ON|LED|SWITCH)\b', u):
        return 'control'
    if re.search(r'\b(OUTPUTS?|OUT|O/P|SEND|DRIVE|METER)\b', u):
        return 'out'
    if re.search(r'\b(INPUTS?|IN|I/P|RETURN|RTN|MIC|MICROPHONE|LINE)\b', u):
        return 'in'
    if re.search(r'\b(PFL|SOLO|CUE|ECHO|REVERB|FOLDBACK|BUSS?|MIX|PGM|PROGRAM|AUDIO)\b', u):
        return 'audio'
    return 'other'


def split_pin(tok):
    """'P2-8' -> ('P2', '8'); '8' -> ('', '8'); 'J' -> ('', 'J')"""
    m = re.match(r'([PJ])\s?([1-9Zz])\s?-\s?(\w+)$', tok.strip())
    if m:
        return f'{m.group(1).upper()}{"2" if m.group(2) in "Zz" else m.group(2)}', m.group(3).upper()
    return '', tok.strip().upper()


def pins_from_table(text, about_pins=True):
    """A connector-layout page: "1 / 2 } INPUT / 3 SHIELD GND / … / 21 +25 V" (a brace takes the bare number above it).
    On a page that does not say connector / pin out, most of the labels must be signals (not a parts list)."""
    got, order, pending, bare = {}, [], None, []
    for line in text.splitlines():
        m = TAB.match(line)
        br = re.match(r'^\s*[}\]]\s*(\S.*)$', line) if not m else None
        if br and len(bare) >= 2 and bare[-2] == bare[-1] - 1:   # "11 / 12 / } EXTERNAL": the brace on a line of its own
            lab = clean_label(re.split(r'\s{2,}|\t', br.group(1).strip())[0])
            for k in bare[-2:]:
                if lab and k not in got:
                    got[k] = lab
                    order.append(k)
            bare = []
        if not m:
            continue
        n, rest = int(m.group(1)), m.group(3).strip()
        bare = bare + [n] if not rest else []
        seg = re.split(r'\s{2,}|\t', rest)[0] if rest else ''
        lab = clean_label(seg) if seg and (not re.match(r'\d', seg) or re.match(r'\d{1,2}\s?V\b', seg)) else None
        if not lab:
            pending = n if not rest else None
            continue
        if m.group(2) and pending == n - 1 and pending not in got:
            got[pending] = lab
            order.append(pending)
        if n not in got:
            got[n] = lab
            order.append(n)
        pending = None
    if len(order) < 4 or max(order) > 60 or sum(b > a for a, b in zip(order, order[1:])) < .7 * (len(order) - 1):
        return []
    sig = sum(pin_kind(v) != 'other' for v in got.values())
    if sig < (max(4, .6 * len(got)) if not about_pins else .5 * len(got)) or \
            sum(bool(TOC.search(v)) for v in got.values()) >= 2:   # a table of contents: "1 TECHNICAL DATA / 2 GENERAL"
        return []
    return [('', str(n), lab, None) for n, lab in got.items()]


def pins_from_prose(text):
    """'The microphone input is coupled through the module edge connector (pins 1 and A)' -> 1, A: MICROPHONE INPUT"""
    out = []
    flat = re.sub(r'(\w)- (?=[a-z])', r'\1', re.sub(r'\s+', ' ', text))   # "con- nector"
    sents = re.split(r'(?<=[.;])\s+(?=[A-Z])', flat)
    for k, sent in enumerate(sents):
        if not re.search(r'(?i)edge|connector|connection|terminal|rear', sent) or len(sent) > 400:
            continue
        for m in PROSE.finditer(sent):
            before, after = sent[max(0, m.start() - 30):m.start()], sent[m.end():m.end() + 25]
            if re.search(r'(?i)\b[ZUQ]\s?\d{1,3}\b\W*$|\bIC\b|part o\w? \w+\W*$|test point|\bTP\d', before) or \
                    re.search(r'(?i)^\W*(of|on)\s+(the\s+)?([ZUQ]\s?\d|PC\b|board)', after):
                continue
            toks = [t for t in re.split(r'\s*(?:,\s*(?:and\s+)?|and\s+|&\s*)', m.group(1)) if t]
            head = sent[:m.start()]
            for _ in range(14):
                h = BOOKISH.sub('', head.rstrip(' ,(').rstrip())
                if h == head:
                    break
                head = h
            if re.match(r'(?i)\W*(adjust|connect|apply|set|measure|check|monitor|remove|install|turn|switch|insert|refer)\b', sent):
                continue   # an alignment step, not the module's wiring
            head = re.split(r'\b(?:The|An?)\s+(?=[a-z0-9+±/-])', head)[-1]   # the sentence's subject: after its last capital "The"
            head = re.sub(r'(?i)^(the|a|an)\s+', '', head.strip(' ,(')).strip()
            if re.match(r'(?i)(these|this|they|it)\b', head) or not head:
                head = re.sub(r'(?i)^.*\b(?:of|either|the)\s+', '', sents[k - 1].rstrip('. '))[-48:] if k else ''
            subj, _, pred = VERB.split(head, 1)[0], None, (VERB.split(head, 1)[1:] or [''])[0]
            lab = None
            for part in (subj, pred):   # the subject ("the busy tally output"), else what it is ("powered by a +32 volt … source")
                for _ in range(14):
                    h = BOOKISH.sub('', part.rstrip(' ,(').rstrip())
                    if h == part:
                        break
                    part = h
                words = [w for n, w in enumerate(re.sub(r'(?i)^(the|a|an|by|to)\s+', '', part.strip(' ,(')).split())
                         if n == 0 or w.lower() != part.split()[n - 1].lower()][:7]   # "Input Input One"
                cand = clean_label(' '.join(words)) or (re.sub(r'[^A-Z0-9 +\-/]', '', ' '.join(words).upper())[:48].strip() if words else None)
                if cand and pin_kind(cand) != 'other' and not re.search(r'DESCRIPTION|WARD.?BECK|SYSTEMS LTD|OPERATES AS|\b[RCQUZ]\d{1,3}\b|'
                                                                        r'\b(UPON|SERVES|REMOVED|ENABLE THE|SO THAT|WHILE|WHEN|IF)\b', cand):
                    lab = cand
                    break
            if not lab or len(toks) > 6:
                continue
            for t in toks:
                c, p = split_pin(t)
                out.append((c, p, lab, sent[:300]))
    return out


def pins_from_callouts(text):
    """'SHIELD P2-7', '+25v P2-21', 'COMMON P2-1' on a schematic: the call-out and the words next to it on the line."""
    out = []
    cut = r'\s{2,}|[>~]|[PJ]\s?\w\s?-\s?\w+'
    for line in text.splitlines():
        for m in CALLOUT.finditer(line):
            c, p = f'{m.group(1).upper()}{"2" if m.group(2) in "Zz" else m.group(2)}', m.group(3).upper()
            if p.isdigit() and not 1 <= int(p) <= 50:
                continue
            lab = None
            left = re.split(cut, line[:m.start()])[-1].strip().split()[-3:]
            right = re.split(cut, line[m.end():])[0].strip().split()[:3]
            for side, words in (('l', left), ('r', right)):   # signal words only: a schematic's neighbours are often part values
                sig = lambda w: re.sub(r'[^A-Z]', '', w.upper()) in SIGWORDS or re.fullmatch(r'[+\-±]?\d{1,2}V?|\d', w.upper())
                for n in range(len(words), 0, -1):
                    ws = words[-n:] if side == 'l' else words[:n]
                    cand = clean_label(' '.join(ws)) if all(sig(w) for w in ws) else None
                    if cand and pin_kind(cand) != 'other':
                        lab = cand
                        break
                if lab:
                    break
            out.append((c, p, lab or '', line.strip()[:160]))
    return out


def pins_from_boxes(boxes, text=''):
    """A connector rear-view drawing (word boxes, 0–1 page coordinates): labels | A 1 | labels, one row per contact.
    The rows are counted from the pin numbers the scan read (two or more on the drawing, so the pitch is measured, not
    assumed); the label left of the column is the lettered contact, right of it the numbered one (470-04-008, 463-04-002 …)."""
    W = [(b[0], b[1], b[2], b[3], str(b[4]).strip()) for b in boxes if len(b) >= 5 and str(b[4]).strip()]
    nums = [((x0 + x1) / 2, (y0 + y1) / 2, int(t)) for x0, y0, x1, y1, t in W if re.fullmatch(r'\d{1,2}', t) and 1 <= int(t) <= 44]
    heads = [((x0 + x1) / 2, y1, t.upper()) for x0, y0, x1, y1, t in W if re.fullmatch(r'[PJ]\d', t, re.I)]
    cols = []
    for x, y, n in sorted(nums):
        if cols and abs(cols[-1][-1][0] - x) < .025:
            cols[-1].append((x, y, n))
        else:
            cols.append([(x, y, n)])
    fits = []
    for col in cols:
        best = None   # the pitch from each pair of numbers; keep the one most numbers agree with
        for (xa, ya, na) in col:
            for (xb, yb, nb) in col:
                if nb <= na:
                    continue
                pitch = (yb - ya) / (nb - na)
                if not .008 < pitch < .08:
                    continue
                ok = [a for a in col if abs(ya + (a[2] - na) * pitch - a[1]) < pitch * .3]
                if not best or len(ok) > len(best[0]):
                    best = (ok, pitch, ya - (na - 1) * pitch)
        fits.append((col, best))
    pitches = sorted(b[1] for _, b in fits if b and len(b[0]) >= 2)
    if not pitches:
        return []
    top = max([n for c, _ in fits for _, _, n in c] + [22])
    used = [f for f in fits if (f[1] and len(f[1][0]) >= 2) or len(f[0]) == 1]
    named = list(dict.fromkeys(t.upper() for t in re.findall(r'(?m)^\s*([PJ]\d)\s*$', '\n'.join(text.splitlines()[:12]))))
    out = []
    for col, best in fits:
        if best and len(best[0]) >= 2:
            pitch, y1 = best[1], best[2]
        elif len(col) == 1:   # one number read: the pitch of the drawing's other connector
            pitch = pitches[len(pitches) // 2]
            y1 = col[0][1] - (col[0][2] - 1) * pitch
        else:
            continue
        cx = sorted(x for x, _, _ in col)[len(col) // 2]
        others = [c2[0][0] for c2, _ in fits if abs(c2[0][0] - cx) > .05]
        lo = max([(o + cx) / 2 for o in others if o < cx], default=0)
        hi = min([(o + cx) / 2 for o in others if o > cx], default=1)
        head = min((h for h in heads if abs(h[0] - cx) < .08 and h[1] < y1), key=lambda h: abs(h[0] - cx), default=None)
        conn = head[2] if head else named[used.index((col, best))] if len(named) == len(used) and (col, best) in used else ''
        # (no heading in the word boxes: the page's own text names them, left to right: "P1 / P2")
        rows = defaultdict(list)
        for x0, y0, x1, yb, t in W:
            xc, yc = (x0 + x1) / 2, (y0 + yb) / 2
            if not lo <= xc <= hi or (re.fullmatch(r'\d{1,2}|[A-Z]', t) and abs(xc - cx) < .03):
                continue
            r = (yc - y1) / pitch + 1
            n = round(r)
            if abs(r - n) > .3 or not 1 <= n <= top:
                continue
            side = 'letter' if x1 < cx - .008 else 'num' if x0 > cx + .004 else None
            if side:
                rows[(n, side)].append((x0, t))
        for (n, side), ws in sorted(rows.items()):
            lab = clean_label(' '.join(t for _, t in sorted(ws)))
            if not lab or (side == 'letter' and n > len(LETTERS)):
                continue
            out.append((conn, str(n) if side == 'num' else LETTERS[n - 1], lab,
                        f'row {n} of the drawing, {"left" if side == "letter" else "right"} of the pin column'))
    return out if len(out) >= 6 else []


def pins_main(con, mods, names, rto_dir):
    con.executescript('DROP TABLE IF EXISTS io_pins; CREATE TABLE io_pins (code TEXT, conn TEXT, pin TEXT, signal TEXT, kind TEXT, '
                      'conf TEXT, how TEXT, sha256 TEXT, page INTEGER, variant_of TEXT);')
    ev = defaultdict(lambda: defaultdict(list))   # code -> (conn, pin) -> [evidence]
    size = {}
    one = lambda item: [x.strip() for x in (item or '').split(',') if x.strip() in mods]
    seen = set()
    q = ('SELECT f.dest, f.item, d.code, d.sha256, p.page, p.text, s.text FROM files f JOIN documents d ON d.sha256 = f.sha256 '
         'JOIN pages p ON p.doc_id = d.id LEFT JOIN pages_spell s ON s.doc_id = p.doc_id AND s.page = p.page ORDER BY f.dest, p.page')
    for dest, item, dcode, sha, page, raw, spell in con.execute(q).fetchall():
        its = one(item)
        code = its[0] if len(its) == 1 else dcode if dcode in mods and not its else None
        if not code or not raw or (code, sha, page) in seen:
            continue
        seen.add((code, sha, page))
        src = {'sha': sha, 'file': dest, 'page': page}
        found = []
        found += [(c, p, l, qt, 'table', 'high') for c, p, l, qt in pins_from_table(raw, bool(PAGE_PINS.search(dest) or PAGE_PINS.search(raw)))]
        if os.path.splitext(dest)[1].lower() not in ('.dwg', '.dxf', '.pcb', '.brd', '.dsn', '.plt'):
            for t in {raw, spell or raw}:
                found += [(c, p, l, qt, 'prose', 'medium') for c, p, l, qt in pins_from_prose(t)]
            found += [(c, p, l, qt, 'schematic', 'low') for c, p, l, qt in pins_from_callouts(raw)]
        for m in SIZE.finditer(raw):
            line = raw[max(0, m.start() - 30):m.end() + 30]
            if not re.search(r"(?i)'\s?D\s?'|\bD.?TYPE|\bDIP\b|socket", line):
                size.setdefault(code, (int(m.group(1) or m.group(2)), src, re.sub(r'\s+', ' ', raw[m.start():m.end()]).strip()))
        for c, p, l, qt, how, conf in found:
            ev[code][(c, p)].append({'signal': l, 'how': how, 'conf': conf, 'src': src, 'quote': qt})
    for sha, data in con.execute('SELECT sha256, data FROM training_boxes').fetchall():   # rear-view drawings: their word boxes
        for dest, item in con.execute('SELECT dest, item FROM files WHERE sha256 = ?', (sha,)).fetchall():
            its = one(item)
            if len(its) != 1 or not re.search(r'(?i)rear vi?e?w|pin.?outs?|connector layout', dest):
                continue
            try:
                txt = con.execute('SELECT p.text FROM documents d JOIN pages p ON p.doc_id = d.id WHERE d.sha256 = ? AND p.page = 1',
                                  (sha,)).fetchone()
                got = pins_from_boxes(json.loads(data), (txt or [''])[0] or '')
            except (ValueError, TypeError, IndexError):
                got = []
            for c, p, l, qt in got:
                ev[its[0]][(c, p)].append({'signal': l, 'how': 'drawing rows', 'conf': 'medium', 'src': {'sha': sha, 'file': dest, 'page': 1}, 'quote': qt})
            break
    rto_pdf = {}
    for dest, item in con.execute("SELECT dest, item FROM files WHERE dest LIKE '%RTO-144 Connections.pdf'"):
        rto_pdf.setdefault(item, dest)
    for code in (os.listdir(rto_dir) if os.path.isdir(rto_dir) else []):   # the RTO-144 sheet: every pin it wires
        f = os.path.join(rto_dir, code, f'{code}.rto144.json')
        if code not in mods or not os.path.exists(f):
            continue
        d = _json(f)
        src = {'sha': None, 'file': rto_pdf.get(code) or os.path.relpath(f, ROOT).replace(os.sep, '/'), 'page': 1}

        def put(pin, sig, kind, pair=None, pol=None, code=code, src=src):
            ev[code][split_pin(str(pin))].append({'signal': sig, 'how': 'rto-144', 'conf': 'high', 'src': src, 'quote': None,
                                                  'kind': kind, 'pair': pair, 'pol': pol})
        for a in d.get('audio') or []:
            k = pin_kind(a['signal'].replace('-', ' '))   # the signal name wins over the sheet's direction (M466: OUT marked "in")
            k = k if k in ('in', 'out', 'control') else {'in': 'in', 'out': 'out'}.get(a.get('dir'), 'audio')
            for pol in ('pos', 'neg'):
                if a.get(pol):
                    put(a[pol], re.sub(r'\s*-\s*', ' ', a['signal'].upper()).strip(), k, a.get('port'), '+' if pol == 'pos' else '-')
        for pw in d.get('power') or []:
            v = pw.get('volts')
            if pw.get('supply'):
                put(pw['supply'], f'{v:+g} V' if isinstance(v, (int, float)) else pw.get('rail') or 'SUPPLY', 'power')
            if pw.get('ground'):
                put(pw['ground'], 'COMMON', 'ground')
        for lg in d.get('logic') or []:
            if lg.get('pin'):
                put(lg['pin'], lg['signal'].upper(), 'control')
        if d.get('chassis'):
            put(d['chassis'], 'CHASSIS', 'ground')
    own = {}
    for code, pins in ev.items():
        out = []
        for (c, p), es in pins.items():
            if not ((p.isdigit() and 1 <= int(p) <= 60) or (len(p) == 1 and p in LETTERS)):
                continue
            es.sort(key=lambda e: (-CONF[e['conf']], -HOW[e['how']], not e['signal']))
            best = es[0] if es[0]['signal'] else next((e for e in es if e['signal']), es[0])   # a named reading wins over a bare call-out
            out.append({'conn': c, 'pin': p, 'row': int(p) if p.isdigit() else LETTERS.index(p) + 1,
                        'side': 'num' if p.isdigit() else 'letter', 'signal': best['signal'],
                        'kind': best.get('kind') or (pin_kind(best['signal']) if best['signal'] else 'unread'),
                        'conf': best['conf'], 'how': best['how'], 'pair': best.get('pair'), 'pol': best.get('pol'),
                        'src': best['src'], 'quote': best['quote'],
                        'also': [{'signal': e['signal'], 'how': e['how'], 'conf': e['conf'], 'file': e['src']['file'], 'page': e['src']['page']}
                                 for e in es if e is not best][:4]})
        if any(x['signal'] for x in out):
            own[code] = sorted(out, key=lambda x: (x['conn'], x['row'], x['side']))
    # nothing of its own: the variant with the most pins read (same model number), its pins drawn as a variant's
    fam = lambda c: (re.match(r'[A-Za-z]*\d+', c).group() if re.match(r'[A-Za-z]*\d+', c) else None)
    variant = {}
    for code in mods:
        if code in own or not fam(code):
            continue
        sib = [s for s in own if s != code and fam(s) == fam(code) and sum(CONF[x['conf']] >= 2 and bool(x['signal']) for x in own[s]) >= 3]
        if sib:
            variant[code] = max(sib, key=lambda s: (sum(CONF[x['conf']] for x in own[s] if x['signal']), s))
    for f in os.listdir(OUT):
        if f.endswith('.pins.json'):
            os.remove(os.path.join(OUT, f))
    rows = []
    for code in sorted(set(own) | set(variant)):
        pins = own.get(code) or [dict(x, conf='variant', from_conf=x['conf'], also=[]) for x in own[variant[code]]]
        conns = []
        for c in sorted({x['conn'] for x in pins}):
            ps = [x for x in pins if x['conn'] == c]
            sz = size.get(code) if (c == '' or len({x['conn'] for x in pins}) == 1) and code in own else None
            conns.append({'name': c, 'rows': max([x['row'] for x in ps] + [sz[0] if sz and sz[0] <= 60 else 0]),
                          'letters': any(x['side'] == 'letter' for x in ps),
                          'size': {'count': sz[0], 'file': sz[1]['file'], 'page': sz[1]['page'], 'quote': sz[2]} if sz else None})
        data = {'code': code, 'name': names.get(code), 'derived': True, 'variant_of': variant.get(code) if code not in own else None,
                'connectors': conns, 'pins': pins,
                'note': 'Each pin as a page of its own documents gives it (conf high: RTO-144 sheet or a connector-layout page; '
                        'medium: rows of a rear-view drawing or a sentence of the manual; low: a schematic call-out; '
                        'variant: none of its own, read from the variant named). Pins no page names are not listed.'}
        _write_json(os.path.join(OUT, f'{re.sub(r"[^A-Za-z0-9.-]+", "_", code)}.pins.json'), data)
        rows += [(code, x['conn'], x['pin'], x['signal'], x['kind'], x['conf'], x['how'], x['src'].get('sha'), x['src'].get('page'),
                  variant.get(code) if code not in own else None) for x in pins]
    con.executemany('INSERT INTO io_pins VALUES (?,?,?,?,?,?,?,?,?,?)', rows)
    con.commit()
    good = {c for c, ps in own.items() if sum(bool(x['signal']) and CONF[x['conf']] >= 2 for x in ps) >= 3}
    print(f'pins: {len(own)} devices with pins of their own ({len(good)} with 3+ named at medium / high confidence), '
          f'{len(variant)} more from a variant; {len(rows)} pins -> Engineering/IO/*.pins.json')


if __name__ == '__main__':
    main()
