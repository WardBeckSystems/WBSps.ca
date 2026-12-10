#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Turn an Eagle XML board (.brd) into a KiCad board (.kicad_pcb) with KiCad's own importer, headless.

KiCad has no fixed target for some Eagle layers (Pads, Vias, Origins, Test, Restrict, Drills, Holes, Milling,
Measures, and every user layer 53 and up). For those it opens a layer-mapping dialog; headless there is none, and the
importer dies with std::bad_alloc or IO_ERROR. So the board is first rewritten into a temporary copy: Milling items go
to Dimension (Edge.Cuts), other items on those layers go to tDocu inside packages and Document elsewhere, and the
unmappable layer definitions are removed. The copy is loaded with pcbnew's Eagle plug-in, a project is loaded beside
the output (SaveBoard asserts and aborts without one) and the board is saved.

Reads:   one Eagle XML .brd file (any path; e.g. a board in a CONSOLE.* or MODULES.* repo clone)
Writes:  the .kicad_pcb named on the command line (its folder is made if needed); KiCad may write the .kicad_pro
         beside it when the project is loaded
Status:  active
Rerun:   safe: rewrites the output board from the .brd each time; the .brd itself is never changed
Needs:   KiCad 9 with its Python module (pcbnew), run with the python that KiCad's pcbnew is installed for

Usage:
    python3 tools/eagle2kicad_pcb.py --help
    python3 tools/eagle2kicad_pcb.py IN.brd OUT.kicad_pcb    # convert one board, print footprints / tracks / layers

Tutorial:
    1. Find the Eagle board (an XML .brd: it starts with <?xml and has <eagle>). Old binary Eagle files will not load.
    2. Choose the output beside it, in the same repo clone (wbs_home.repo_dir(name) finds the clone).
    3. Run the conversion. If you are experimenting with the layer table, cap memory first (ulimit -v) so a crash in
       the importer cannot take the machine with it.
    4. Read the printed line: footprints, tracks, copper layers and which Eagle layers were moved where.
    5. Open the board in KiCad, check Edge.Cuts and the moved drawings, then run the DRC with tools/kicad_checks.py.

Related: tools/kicad_checks.py, tools/wbs_home.py
"""
import argparse
import os
import tempfile
import xml.etree.ElementTree as E

# Eagle layer numbers KiCad maps on its own (copper 1-16, the t/b silk, names, values, stop, cream, glue, docu ...)
OK = set(range(1, 17)) | {19, 20, 21, 22, *range(25, 37), 39, 40, *range(48, 53)}


def prep(src, dst):
    """Write src to dst with every item on an unmappable layer moved (46 Milling -> 20 Dimension; else 51 tDocu in
    packages, 48 Document elsewhere) and those layers' definitions removed. Returns {old layer: new layer}."""
    t = E.parse(src)
    r = t.getroot()
    moved = {}

    def walk(node, in_pkg):
        for ch in node:
            layer = ch.get('layer')
            if layer and int(layer) not in OK:
                new = '20' if layer == '46' else ('51' if in_pkg else '48')
                ch.set('layer', new)
                moved[layer] = new
            walk(ch, in_pkg or ch.tag == 'package')
    walk(r, False)
    ls = r.find('drawing/layers')
    for lay in list(ls):
        if int(lay.get('number')) not in OK:
            ls.remove(lay)
    t.write(dst, encoding='utf-8', xml_declaration=True)
    return moved


def convert(src, out):
    """Convert src (.brd) to out (.kicad_pcb) and print what came across."""
    import pcbnew   # KiCad's module: imported here so --help works without KiCad
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with tempfile.TemporaryDirectory() as d:
        tmp = os.path.join(d, 'board.brd')
        moved = prep(src, tmp)
        b = pcbnew.PCB_IO_MGR.Load(pcbnew.PCB_IO_MGR.EAGLE, tmp)
    # SaveBoard needs a loaded project (else it asserts and aborts after writing)
    sm = pcbnew.GetSettingsManager()
    sm.LoadProject(os.path.splitext(os.path.abspath(out))[0] + '.kicad_pro')
    b.SetProject(sm.Prj())
    pcbnew.SaveBoard(out, b)
    print(f'{os.path.basename(out)}: {len(b.GetFootprints())} footprints, '
          f'{len(b.GetTracks())} tracks, {b.GetCopperLayerCount()} Cu; layers moved {moved}')


def main():
    ap = argparse.ArgumentParser(description='Eagle XML .brd -> .kicad_pcb with KiCad\'s importer, headless.')
    ap.add_argument('src', help='the Eagle XML board (.brd)')
    ap.add_argument('out', help='the KiCad board to write (.kicad_pcb)')
    a = ap.parse_args()
    convert(a.src, a.out)


if __name__ == '__main__':
    main()
