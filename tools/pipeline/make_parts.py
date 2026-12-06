#!/usr/bin/env python3
# Copyright (c) 2026 Ward-Beck Systems (Ward-Beck.com - Ward-Beck.ca). All rights reserved.
"""Turn the WBS-INVENTORY spreadsheets into one parts page, PARTS.md, and keep the source files beside it in PARTS/.

Reads the inventory download's workbooks (xlsx_read.py): the MiSys part naming convention, the shelf naming (unit +
shelf + bin), the August 2015 ERP parts clean-up (V3: every part, its category, old and new description; the
EuroBlock cross-reference on its second sheet) and the July 2015 inventory count form. Parts whose number names a
product (M460, POD7, AMS8 …) are also grouped under that device. The whole folder is copied to OUT_ROOT/PARTS/ and
its Footprints/ sub-folders are listed.

Reads:   INVENTORY_DIR (the WBS-INVENTORY folder of the archive, e.g. WBSps.env/Company sort 2026/WBS-INVENTORY-…):
         #Inventory #Part #NamingConventions.xlsx, WBS Shelf Naming.xlsx, Fixing ERP Parts - V3 - 20150828.xlsx,
         Inventory (Responses).xlsx, Footprints/
Writes:  OUT_ROOT/PARTS.md (overwritten) and OUT_ROOT/PARTS/ (the folder copied in, existing files overwritten)
Status:  one-off (done 2026-10-17: wrote 2026/PARTS.md and 2026/PARTS/; the site's PARTS.md has since been split and
         extended by tools/split_parts.py and tools/internal_parts.py)
Rerun:   only into the archive working tree (OUT_ROOT = WBSps.ca/2026). Never with OUT_ROOT = the WBSps.ca root: it
         would overwrite the site's PARTS.md and lose what split_parts.py and internal_parts.py added
Needs:   standard library only (xlsx_read.py here)

Usage:
    python3 tools/pipeline/make_parts.py --help
    python3 tools/pipeline/make_parts.py INVENTORY_DIR OUT_ROOT --dry-run    # parse and count, nothing written
    python3 tools/pipeline/make_parts.py INVENTORY_DIR WBSps.ca/2026         # write 2026/PARTS.md and 2026/PARTS/

Tutorial:
    1. Only when a newer WBS-INVENTORY download arrives. Lay it out (archive_store.py view) and find its folder.
    2. --dry-run: it prints how many parts and devices it read; nothing changes.
    3. Run it into 2026, compare 2026/PARTS.md with the site's PARTS.md, and carry new parts over by hand or through
       split_parts.py; then make_html.py renders it.

Related: tools/pipeline/xlsx_read.py, tools/split_parts.py, tools/internal_parts.py
"""
import argparse, datetime, os, re, shutil, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_read  # noqa: E402

INV = ROOT = None   # set by main() from the command line
DEVICE = re.compile(r'\b(AMS\d+[A-Z]?\d*|POD\d+[A-Z]?|QTP|RTO-?\d*|MLC\d+[A-Z]?|AIP\d+|VMS\d+|XTM\d+|DMS\d+|SLM|'
                    r'D\d{4}[A-Z]?|M\d{3,4}[A-Z]{0,3})(?=[-\s/]|$)', re.I)


def sheets(name):
    return dict(xlsx_read.read(os.path.join(INV, name)))


def esc(s):
    return str(s).replace('|', '\\|').replace('\n', ' ').strip()


def md_table(header, rows):
    out = ['| ' + ' | '.join(header) + ' |', '|' + '---|' * len(header)]
    out += ['| ' + ' | '.join(esc(c) for c in r) + ' |' for r in rows]
    return '\n'.join(out)


def excel_date(v):
    try:
        return (datetime.datetime(1899, 12, 30) + datetime.timedelta(days=float(v))).strftime('%Y-%m-%d %H:%M')
    except ValueError:
        return v


def main():
    global INV, ROOT
    ap = argparse.ArgumentParser(description=__doc__.split('\n', 1)[0])
    ap.add_argument('inventory_dir', help='the WBS-INVENTORY folder')
    ap.add_argument('out_root', help='where PARTS.md and PARTS/ go (the archive working tree, WBSps.ca/2026)')
    ap.add_argument('--dry-run', action='store_true', help='read the workbooks and count; write nothing')
    args = ap.parse_args()
    INV, ROOT = args.inventory_dir, args.out_root
    if os.path.exists(os.path.join(ROOT, '.git')):
        ap.error(f'{ROOT} is a git repository (the site root?): PARTS.md there is the site\'s own; use WBSps.ca/2026')
    out = ['# Ward-Beck Parts', '',
           'Built from the **WBS-INVENTORY** folder (`WBSps.env/Company sort 2026/WBS-INVENTORY-…`). '
           'Everything in that folder is about parts and stock, not device history, so it lives here. '
           'Parts that belong to a specific product are listed under [Parts by device](#parts-by-device). '
           'The source files are copied into [`PARTS/`](PARTS/).', '',
           '- [Part naming convention](#part-naming-convention)', '- [Shelf locations](#shelf-locations)',
           '- [Parts by device](#parts-by-device)', '- [EuroBlock cross-reference](#euroblock-cross-reference)',
           '- [Inventory count log](#inventory-count-log)', '- [Footprints and datasheets](#footprints-and-datasheets)',
           '- [Full parts list](#full-parts-list)', '']

    # naming convention: keep the sheet as-is, grouped by its section headings
    out += ['## Part naming convention', '', '_MiSys part naming convention (from `#Inventory #Part #NamingConventions.xlsx`)._', '']
    block = []

    def flush():
        if block:
            w = max(len(r) for r in block)
            out.append(md_table([''] * w, [r + [''] * (w - len(r)) for r in block]))
            out.append('')
            block.clear()
    for r in sheets('#Inventory #Part #NamingConventions.xlsx')['Sheet1']:
        if r and r[0] and not any(r[1:]) and r[0] != 'example':
            flush()
            out += [f'### {r[0]}', '']
        elif any(r):
            block.append(r[1:] if r[0] == '' else r)
    flush()

    # shelves
    shelf = sheets('WBS Shelf Naming.xlsx')['Sheet1']
    units = defaultdict(set)
    for r in shelf:
        if len(r) >= 4 and r[3]:
            units[r[0]].add(r[3])
    out += ['## Shelf locations', '',
            'Location codes are **unit letter + shelf letter + bin number** (e.g. `BB4` = unit B, shelf B, bin 4). '
            'From `WBS Shelf Naming.xlsx` / `WBS-WORKFLOW-Shelf Labels.xlsx`.', '',
            md_table(['Unit', 'Locations'], [(u, ', '.join(sorted(v))) for u, v in sorted(units.items())]), '']

    # parts list (V3 is the latest revision of the ERP clean-up)
    rows = sheets('Fixing ERP Parts - V3 - 20150828.xlsx')['Sheet1']
    parts = []
    for r in rows:
        if not r or not r[0].startswith('__export__'):
            continue
        r = r + [''] * 8
        parts.append({'id': r[0].replace('__export__.product_product_', ''), 'rohs': 'yes' if 'RoHS' in r[1] else '',
                      'cat': ' / '.join(x.strip() for x in r[2].split('/') if x.strip()), 'pn': r[3],
                      'old': r[4], 'new': r[5]})
    by_dev = defaultdict(list)
    for p in parts:
        for m in DEVICE.finditer(p['pn']):
            by_dev[m.group(1).upper()].append(p)
            break
    out += ['## Parts by device', '',
            f'{sum(len(v) for v in by_dev.values())} parts whose part number names a product.', '']
    for dev in sorted(by_dev, key=lambda d: (re.sub(r'\d.*', '', d), int(re.search(r'\d+', d).group()) if re.search(r'\d+', d) else 0, d)):
        out += [f'### {dev}', '', md_table(['Part number', 'Description', 'Category'],
                                           [(p['pn'], p['new'] or p['old'], p['cat']) for p in by_dev[dev]]), '']

    euro = sheets('Fixing ERP Parts - V3 - 20150828.xlsx')['Sheet2']
    out += ['## EuroBlock cross-reference', '', md_table(['WBS part number', 'Description', 'Manufacturer part'],
            [(r + ['', '', ''])[:3] for r in euro if r and r[0]]), '']

    resp = sheets('Inventory (Responses).xlsx')['Form Responses 1']
    out += ['## Inventory count log', '', '_From the `Inventory (Responses).xlsx` scan form (July 2015)._', '',
            md_table(resp[0], [[excel_date(r[0])] + r[1:] for r in resp[1:]]), '']

    if args.dry_run:
        print(f'dry run: {len(parts)} parts, {len(by_dev)} devices with their own parts; nothing written')
        return
    # copy sources and list footprints
    dst = os.path.join(ROOT, 'PARTS')
    shutil.copytree(INV, dst, dirs_exist_ok=True)
    out += ['## Footprints and datasheets', '', 'PCB footprints, mechanical drawings and vendor datasheets '
            '(copied into `PARTS/Footprints/`; duplicate sub-folders kept as received).', '']
    fp = os.path.join(dst, 'Footprints')
    for d in sorted(os.listdir(fp)):
        p = os.path.join(fp, d)
        if os.path.isdir(p):
            files = sorted(f for _, _, fs in os.walk(p) for f in fs)
            out.append(f'- **{d.replace(" #footprint", "")}** — {len(files)} files: ' + ', '.join(sorted(set(files))))
        else:
            out.append(f'- {d}')
    out.append('')

    out += ['## Full parts list', '', f'{len(parts)} parts from `Fixing ERP Parts - V3 - 20150828.xlsx` '
            '(the August 2015 ERP clean-up). "Old description" is the name before the clean-up.', '',
            md_table(['Part number', 'Description', 'Category', 'RoHS', 'Old description', 'ERP id'],
                     [(p['pn'], p['new'], p['cat'], p['rohs'], p['old'] if p['old'] != p['new'] else '', p['id'])
                      for p in sorted(parts, key=lambda p: (p['cat'], p['pn']))]), '']
    with open(os.path.join(ROOT, 'PARTS.md'), 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(out))
    print(f'PARTS.md: {len(parts)} parts, {len(by_dev)} devices with their own parts')


if __name__ == '__main__':
    main()
