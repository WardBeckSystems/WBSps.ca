---
name: kicad-headless
description: Work with KiCad files without the GUI — convert legacy boards (Tango-PCB, Eagle, P-CAD) to KiCad, render board/schematic SVGs and PDFs, run ERC/DRC, build symbols and libraries. Use when asked to convert, check, render or catalogue PCBs, schematics or symbols, or when kicad-cli / pcbnew scripting is involved.
---

# KiCad, headless

## Generic recipes (kicad-cli, KiCad 9)

```sh
kicad-cli pcb export svg --layers F.Cu,F.SilkS,Edge.Cuts --mode-single --page-size-mode 2 --exclude-drawing-sheet -o top.svg board.kicad_pcb
kicad-cli pcb export svg --layers B.Cu,B.SilkS,Edge.Cuts --mode-single --page-size-mode 2 --exclude-drawing-sheet --mirror -o bottom.svg board.kicad_pcb
kicad-cli pcb drc --format json -o drc.json board.kicad_pcb        # design rules
kicad-cli sch erc --format json -o erc.json sheet.kicad_sch         # electrical rules
kicad-cli sch export pdf -o sheet.pdf sheet.kicad_sch
kicad-cli sym upgrade lib.kicad_sym                                 # read-back / validate a symbol library
```

- Look at SVG exports in Chrome (see the page-screenshot skill): ImageMagick also draws KiCad's hidden search
  text, so names look doubled.
- A schematic traced from a scan has wires and no parts: its open-wire ERC errors are expected — say so.
- KiCad pin names have no spaces (`MIC-IN+`); keep symbols on the 2.54 mm grid; inputs left, outputs right, power
  top, grounds bottom.

## Conversions that work (from experience)

| From | Route |
|---|---|
| Tango-PCB Plus ASCII `.PCB` (+ `.NET`) | `tools/engineering/tango2kicad.py SRC OUTDIR [--net NET]` |
| Eagle XML `.brd` | `tools/eagle2kicad_pcb.py SRC OUT.kicad_pcb` (KiCad's own importer, headless; unmappable layers moved first) |
| Altium PcbDoc / P-CAD ASCII | `pcbnew.LoadBoard()` in a script (headless) |
| P-CAD 2002 *binary*, Altium SchDoc | no headless route: KiCad GUI import only — list them, don't fake them |

## WBSps.ca tools (`T=/home/anthony/Documents/GitProjects/WBSps.ca/tools`)

- `$T/engineering/convert_boards.py SRC OUT` — every board in a tree → KiCad + top/bottom renders + README +
  board.json + an index page; then links each board to its sub-assembly repo (`link_subassemblies.py`).
- `$T/kicad_checks.py` — ERC on every schematic, DRC on every board of the public repos → `_catalog/kicad_checks/`.
- `$T/symbol_synth.py [--check] [CODE…]` — module symbols synthesized from each repo's `RTO.json`
  (KiCad + PPTX + Visio + SVG + DXF, front/back panels). Never hand-draw a symbol; never invent pins.
- `$T/pinout_build.py` — pinout pictures' readings → RTO.json + symbol; `$T/engineering/build_kicad_libraries.py`.
- Each has `--help` and a tutorial in `$T/README.md`.
