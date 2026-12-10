#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Cut real panel silkscreen out of a Ward-Beck "... SILK (CURVE).pdf" for the device simulator.

The 2016|49 drafting sets (#ARTWORK #DA #2016) print each panel face as a separate ink separation (e.g. POD33-M1
GREEN, POD33-M1 WHITE, POD33-M2 WHITE) between crop marks, in black ink, with purple dashed guide lines over the top.
It renders the PDF at 200 dpi on a transparent background (pdftocairo), keeps the black ink and drops the purple
guides (re-filling ink the guides crossed), crops each separation between the crop marks you give, recolours it to its
real ink colour and saves a transparent PNG. Stack the PNGs for one face over the panel colour in the plugin's SVG;
image pixels are the SVG units, so place controls on the artwork's drill crosshairs.

Reads:   one "... SILK (CURVE).pdf" (in the device's repo, found with tools/wbs_home.py)
Writes:  OUTDIR/<name>.png for each NAME:BOX:COLOUR given (the device repo's SIMULATION/assets/); --marks writes nothing
Status:  active (made the <device>-front-green / -white / -rear-white PNGs now in each repo's SIMULATION/assets/)
Rerun:   safe, overwrites the named PNGs
Needs:   pdftocairo (poppler-utils), numpy, Pillow

Usage:
    python3 tools/simulation/silk_extract.py --help
    python3 tools/simulation/silk_extract.py "POD33-FRONT&REAR-SILK (CURVE).pdf" --marks     # print the crop marks
    python3 tools/simulation/silk_extract.py "POD33-FRONT&REAR-SILK (CURVE).pdf" OUTDIR \
        pod33-front-green.png:268,109,1972,421:52,168,83 \
        pod33-front-white.png:268,641,1972,952:240,240,236 \
        pod33-rear-white.png:268,1146,1972,1457:240,240,236

Tutorial:
    1. Find the PDF in the device's repo (`python3 -c "import sys; sys.path.insert(0,'tools'); import wbs_home;
       print(wbs_home.repo_dir('PRODUCTS.PODS'))"`) under its #ARTWORK #DA #2016 folder.
    2. Run with --marks: it prints the rows and columns of the crop marks (pixels at 200 dpi).
    3. For each separation give name.png:x0,y0,x1,y1:r,g,b (the box between its marks; the ink's colour).
       OUTDIR is the repo's SIMULATION/assets/.
    4. Open the PNGs, then place them in the plugin's SVG and check the controls sit on the drill crosshairs.

Related: tools/simulation/abs1_panel_extract.py, tools/simulation/make_previews.js, tools/sim_home.py
"""
import argparse, subprocess, tempfile, os
import numpy as np
from PIL import Image


def render(pdf):
    d = tempfile.mkdtemp()
    subprocess.run(['pdftocairo', '-png', '-r', '200', '-transp', '-singlefile', pdf, os.path.join(d, 'p')], check=True)
    return np.array(Image.open(os.path.join(d, 'p.png')).convert('RGBA')).astype(int)


def ink_alpha(im):
    R, G, B, A = im[..., 0], im[..., 1], im[..., 2], im[..., 3]
    ink = (A > 0) & (B < 130) & (R < 120)
    guide = (A > 0) & ~ink
    fill = np.zeros_like(ink)
    for d in range(1, 5):
        for e in range(1, 5):
            fill |= guide & ((np.roll(ink, d, 1) & np.roll(ink, -e, 1)) | (np.roll(ink, d, 0) & np.roll(ink, -e, 0)))
    return np.where(fill, 255, np.where(ink, A, 0)).astype(np.uint8), ink


def marks(ink):
    H, W = ink.shape
    def runs(arr):
        best = []
        for i, line in enumerate(arr):
            r = b = 0
            for v in line:
                r = r + 1 if v else 0; b = max(b, r)
            if 60 <= b <= 120: best.append(i)
        return best
    print('vertical mark columns:', runs(ink.T))
    print('horizontal mark rows:', runs(ink))


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument('pdf', help='the "... SILK (CURVE).pdf"')
    ap.add_argument('out', nargs='?', help='the folder for the PNGs (or --marks)')
    ap.add_argument('specs', nargs='*', metavar='NAME:X0,Y0,X1,Y1:R,G,B', help='one separation each')
    ap.add_argument('--marks', action='store_true', help='print the crop-mark positions it finds, write nothing')
    args = ap.parse_args()
    if not args.marks and not (args.out and args.specs):
        ap.error('give OUTDIR and at least one NAME:BOX:COLOUR, or --marks')
    im = render(args.pdf); alpha, ink = ink_alpha(im)
    if args.marks:
        marks(ink); return
    out = args.out; os.makedirs(out, exist_ok=True)
    for spec in args.specs:
        name, box, col = spec.split(':')
        x0, y0, x1, y1 = map(int, box.split(',')); r, g, b = map(int, col.split(','))
        a = alpha[y0:y1, x0:x1]
        img = np.zeros(a.shape + (4,), np.uint8); img[..., 0] = r; img[..., 1] = g; img[..., 2] = b; img[..., 3] = a
        Image.fromarray(img, 'RGBA').save(os.path.join(out, name), optimize=True)
        print(name, a.shape[1], 'x', a.shape[0])


if __name__ == '__main__':
    main()
