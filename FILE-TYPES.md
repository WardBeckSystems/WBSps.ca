# File types and how to open them

Every file can be opened in the browser with `viewer.html?f=<path>` (links in the wiki, index and search do this). Formats a browser cannot show get a converted copy in `_previews/` (built by `tools/pipeline/make_previews.py`). The originals are never changed.

| Type | Files | What it is | Desktop application | Browser preview |
|---|---|---|---|---|
| `.md` | 13,099 | Markdown note / wiki page | Obsidian; VS Code; any text editor | shown as text |
| `.jpg` | 11,347 | photo / scan | any browser; Image Viewer; GIMP | native |
| `.dxf` | 10,389 | AutoCAD DXF drawing (footprints, panels) | LibreOffice Draw; Inkscape; KiCad (import) | SVG via ezdxf |
| `.svg` | 9,564 | vector drawing (renders, previews) | any browser; Inkscape | native |
| `.html` | 3,417 | — | — | none |
| `.kicad_sch` | 1,712 | KiCad schematic | KiCad | none |
| `.kicad_sym` | 1,039 | KiCad symbol library | KiCad; KiCad Library Generator here | browser preview & generator (`kicad.html`), master & category export |
| `.pdf` | 553 | PDF document | any browser; Document Viewer | native |
| `.png` | 492 | image | any browser; Image Viewer; GIMP | native |
| `.dwg` | 252 | AutoCAD DWG drawing (R11/R12 mechanical) | needs a DWG viewer — ODA File Converter or DraftSight (not installed) | none yet |
| `.yaml` | 218 | — | — | none |
| `.stl` | 190 | — | — | none |
| `.pptx` | 170 | — | — | none |
| `.vsdx` | 170 | — | — | none |
| `.hpp` | 154 | — | — | none |
| `.bak` | 133 | — | — | none |
| `.jpeg` | 91 | photo / scan | any browser; Image Viewer; GIMP | native |
| `.kicad_pro` | 82 | — | — | none |
| `.sch` | 82 | OrCAD SDT schematic (DOS) | OrCAD SDT (not installed) | none yet |
| `.plt` | 80 | — | — | none |
| `.wp` | 76 | WordPerfect 5 document (original manuals) | LibreOffice Writer (rename to .wpd if it refuses) | PDF via LibreOffice |
| `.kicad_pcb` | 76 | KiCad board | KiCad | SVG renders in Engineering/PCB/ |
| `.kicad_prl` | 76 | — | — | none |
| `.asm` | 66 | — | — | none |
| `.pcb` | 62 | Tango-PCB PLUS board layout (1980s DOS) | browser viewer here; KiCad after conversion (each board in its sub-assembly repo, KICAD/) | interactive PCB viewer |
| `.cpp` | 60 | — | — | none |
| `.rs` | 40 | — | — | none |
| `.lst` | 40 | — | — | none |
| `.docx` | 39 | Word document (modern manuals) | LibreOffice Writer | PDF via LibreOffice |
| `.pic` | 37 | — | — | none |
| `.wpg` | 37 | — | — | none |
| `.gif` | 36 | image | any browser; Image Viewer | native |
| `.inc` | 29 | — | — | none |
| `.tif` | 26 | TIFF scan | GIMP; Image Viewer | PNG via ImageMagick |
| `.dbk` | 24 | — | — | none |
| `.txt` | 21 | text | any browser; Text Editor | native |
| `.cfg` | 21 | — | — | none |
| `.inf` | 21 | — | — | none |
| `.bom` | 20 | — | — | none |
| `.net` | 20 | — | — | none |
| `.dsn` | 18 | OrCAD Capture schematic (binary) | OrCAD Capture (not installed) | recovered text |
| `.$$$` | 18 | — | — | none |
| `.dat` | 17 | — | — | none |
| `.bcf` | 16 | — | — | none |
| `.res` | 15 | — | — | none |
| `.ins` | 15 | — | — | none |
| `.toml` | 14 | — | — | none |
| `.lib` | 13 | — | — | none |
| `.inx` | 13 | — | — | none |
| `.zip` | 13 | — | — | none |
| `.err` | 13 | — | — | none |
| `.log` | 12 | — | — | none |
| `.cod` | 12 | — | — | none |
| `.hex` | 12 | — | — | none |
| `.pjt` | 11 | — | — | none |
| `.src` | 10 | — | — | none |
| `.exe` | 10 | — | — | none |
| `.end` | 8 | — | — | none |
| `.xlsx` | 8 | Excel spreadsheet | LibreOffice Calc | PDF via LibreOffice |
| `.l` | 8 | — | — | none |
| `.obj` | 8 | — | — | none |
| `.bkx` | 8 | — | — | none |
| `.lock` | 7 | — | — | none |
| `.pip` | 7 | — | — | none |
| `.rep` | 6 | — | — | none |
| `.bat` | 6 | — | — | none |
| `.blk` | 6 | — | — | none |
| `.xrf` | 5 | — | — | none |
| `.wav` | 5 | — | — | none |
| `.man` | 5 | — | — | none |
| `.eps` | 4 | EPS artwork / logo | Inkscape; GIMP | PNG via ImageMagick |
| `.d~n` | 4 | — | — | none |
| `.smk` | 4 | — | — | none |
| `.ms` | 4 | — | — | none |
| `.js` | 3 | — | — | none |
| `.mac` | 3 | — | — | none |
| `.drc` | 3 | — | — | none |
| `.olb` | 3 | — | — | none |
| `.was` | 3 | — | — | none |
| `.bot` | 3 | — | — | none |
| `.slk` | 3 | — | — | none |
| `.top` | 3 | — | — | none |
| `.drl` | 3 | — | — | none |
| `.apt` | 3 | — | — | none |
| `.sta` | 3 | — | — | none |
| `.r` | 3 | — | — | none |
| `.sym` | 3 | — | — | none |
| `.ini` | 3 | — | — | none |
| `.doc` | 2 | Word 97 document | LibreOffice Writer | PDF via LibreOffice |
| `.mp3` | 2 | — | — | none |
| `.wpd` | 2 | WordPerfect document (original manuals) | LibreOffice Writer | PDF via LibreOffice |
| `.tmp` | 2 | — | — | none |
| `.obk` | 2 | — | — | none |
| `.out` | 2 | — | — | none |
| `.cdr` | 2 | CorelDRAW artwork (labels, front panels) | LibreOffice Draw; Inkscape | PDF via LibreOffice |
| `.ncd` | 2 | — | — | none |
| `.hlp` | 2 | — | — | none |
| `.erc` | 2 | — | — | none |
| `.lpt` | 2 | — | — | none |
| `.is2` | 2 | — | — | none |
| `.dmp` | 2 | — | — | none |
| `.brd` | 1 | Eagle board layout | KiCad (File → Import → Eagle); browser viewer here | interactive PCB viewer |
| `.exl` | 1 | — | — | none |
| `.scr` | 1 | — | — | none |
| `.me` | 1 | — | — | none |
| `.tap` | 1 | — | — | none |
| `.cmk` | 1 | — | — | none |
| `.sld` | 1 | — | — | none |
| `.gap` | 1 | — | — | none |
| `.cmp` | 1 | — | — | none |
| `.usr` | 1 | — | — | none |
| `.bu` | 1 | — | — | none |
| `.now` | 1 | — | — | none |
| `.key` | 1 | — | — | none |
| `.prm` | 1 | — | — | none |
| `.dir` | 1 | — | — | none |
| `.xlt` | 1 | — | — | none |
| `.jrn` | 1 | — | — | none |
| `.ovl` | 1 | — | — | none |
| `.bug` | 1 | — | — | none |
| `.com` | 1 | — | — | none |
| `.ps` | 1 | — | — | none |
| `.dwk` | 1 | — | — | none |
| `.tma` | 1 | — | — | none |
| `.epc` | 1 | — | — | none |
| `.ova` | 1 | — | — | none |
| `.mtx` | 1 | — | — | none |
| `.is1` | 1 | — | — | none |
| `.igs` | 1 | — | — | none |

## Not viewable yet

- **DWG** (AutoCAD R11/R12, 108 files): needs the ODA File Converter or LibreDWG to turn them into DXF, after which the DXF path above applies.
- **OrCAD .DSN / .SCH**: only text is recovered; drawings need OrCAD.
