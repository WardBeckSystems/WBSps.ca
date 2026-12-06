"""Build 2026/PARTS.md (and copy the inventory sources to 2026/PARTS/) from the WBS-INVENTORY download.

usage: python3 make_parts.py INVENTORY_DIR OUT_ROOT
"""
import datetime, os, re, shutil, sys
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_read

INV, ROOT = sys.argv[1], sys.argv[2]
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
