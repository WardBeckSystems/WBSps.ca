#!/usr/bin/env python3
# Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
"""Screenshot every plugin's panel and number its controls for the plugin manuals (MANUAL.md beside each README).

The plugins are the ones tools/build_plugins.py builds (the module crates, Ward-Beck-Watermark, SONIC, the MXL
bridge). For each, the standalone (<crate>-standalone, --backend dummy, no audio device needed) opens on a private
headless X display with WBS_PANEL_MAP set: wbs-panel's Face then writes where every knob, push-button, lever,
lamp, meter and legend sits (Ward-Beck-Plugin-Core/panel/src/map.rs). The window is captured, and:
  manual/panel.png           the panel with a numbered badge and leader line on every control, numbered from the
                             top (WBS badge) down, left before right; the numbers of MANUAL.md's control table
  manual/panel-pressed.png   the same panel after every push-button and lever that was out has been clicked in
                             (real clicks through XTest), to show the pressed-in caps and what they switch
The numbered list is printed (number, kind, parameter, value shown, nearest legend) for checking the manual's table.

Reads:   the plugin crates (via build_plugins.crates()), their target/release/<crate>-standalone
Writes:  <crate>/manual/panel.png and panel-pressed.png (replaced); with --build the crate's target/ (cargo); a
         Cargo.lock that cargo only reshuffled ([[patch.unused]] order) is put back as it was. The MXL flow the
         bridge's SEND opens under /dev/shm/mxl while it runs is removed after
Status:  active
Rerun:   yes; replaces the two pictures. The numbers stay the same while a panel's layout does
Needs:   Xvfb, xwininfo, xwd, ImageMagick convert, libX11 + libXtst (ctypes), Python Pillow, cargo for --build;
         a wbs-panel with the panel map (panel/src/map.rs; the local Plugin-Core through the checkout's .cargo/config.toml)

Usage:
    python3 tools/plugin_manuals.py --help
    python3 tools/plugin_manuals.py                 # every plugin whose standalone is built
    python3 tools/plugin_manuals.py --build         # build each standalone first (cargo build --release)
    python3 tools/plugin_manuals.py M466 SONIC      # some plugins (codes as build_plugins.py takes them)
    python3 tools/plugin_manuals.py --dry-run       # list the plugins, binaries and pictures; touch nothing

Tutorial:
    1. After a panel change (editor.rs or Plugin-Core's panel), run with --build for that plugin's code.
    2. Look at manual/panel.png: every badge's line must end on its control. Read the printed list against the
       MANUAL.md control table; a new control means a new row (the numbers below it move on by one).
    3. A plugin that prints "no map" was built against a wbs-panel without the map: rebuild it (--build).

Related: tools/build_plugins.py, Ward-Beck-Plugin-Core/panel/src/map.rs, Ward-Beck-Plugin-Core/README.md (Manuals)
"""
import argparse
import ctypes
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SCREEN = '1400x1000x24'
CONTROLS = ('knob', 'push', 'lever', 'vu', 'led')
# Callouts that are not wbs-panel controls: an egui widget on the face (under its legend, dy px down) or a live
# readout (a legend that changes): (code, the legend's text as a regex, kind, name, dy px)
EXTRA = [('MXLBRIDGE', r'^FROM$', 'list', 'FROM (MXL flow)', 24),
         ('MXLBRIDGE', r'^(no flow|WBS MXL Bridge\b.*)$', 'readout', 'SEND flow name', 0),
         ('M466', r'^(GR|OUT) [-+0-9]', 'readout', 'GR / OUT readout', 0),
         ('M406B', r'^(GR|VU) [-+0-9]', 'readout', 'GR / VU readout', 0),
         ('WATERMARK', r'^NO DECODER$', 'readout', 'decoder status', 0),
         ('WATERMARK', r' FOUND$', 'readout', 'FOUND count', 0)]
YELLOW, INK = (255, 212, 0), (17, 19, 21)


def plugins(codes):
    sys.path.insert(0, HERE)
    import build_plugins  # the same list of plugins it builds
    build_plugins.ARGS[:] = codes
    out = build_plugins.crates()
    for c in out:
        toml = open(os.path.join(c['dir'], 'Cargo.toml')).read()
        c['bin'] = re.search(r'name = "([^"]+-standalone)"', toml).group(1)
        c['exe'] = os.path.join(c.get('target') or os.path.join(c['dir'], 'target'), 'release', c['bin'])
        c['out'] = os.path.join(c['dir'], 'manual')
    return out, build_plugins


def build(c, bp):
    """cargo build the standalone; put back a Cargo.lock cargo only reshuffled."""
    cwd = os.path.dirname(c['target']) if c.get('target') else c['dir']
    lock = os.path.join(cwd, 'Cargo.lock')
    before = open(lock).read() if os.path.exists(lock) else None
    r = subprocess.run(['cargo', 'build', '--release', '-p', c['crate'], '--features', 'standalone', '--bin', c['bin']],
                       cwd=cwd, env=bp.env(), capture_output=True, text=True)
    if before is not None and open(lock).read() != before:
        strip = lambda s: re.sub(r'\[\[patch\.unused\]\][^\[]*', '', s)  # noqa: E731
        if strip(open(lock).read()) == strip(before):
            open(lock, 'w').write(before)
    return r.returncode == 0, '\n'.join((r.stdout + r.stderr).strip().splitlines()[-15:])


class X:
    """A private Xvfb display, clicks through XTest."""

    def __enter__(self):
        r, w = os.pipe()
        self.proc = subprocess.Popen(['Xvfb', '-displayfd', str(w), '-screen', '0', SCREEN, '-nolisten', 'tcp'],
                                     pass_fds=(w,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        os.close(w)
        self.display = ':' + os.read(r, 16).decode().strip()
        os.close(r)
        self.env = dict(os.environ, DISPLAY=self.display, LIBGL_ALWAYS_SOFTWARE='1')
        self.x11 = ctypes.cdll.LoadLibrary('libX11.so.6')
        self.xt = ctypes.cdll.LoadLibrary('libXtst.so.6')
        self.x11.XOpenDisplay.restype = ctypes.c_void_p
        self.dpy = ctypes.c_void_p(self.x11.XOpenDisplay(self.display.encode()))
        return self

    def click(self, x, y):
        self.xt.XTestFakeMotionEvent(self.dpy, -1, int(x), int(y), 0)
        self.x11.XFlush(self.dpy)
        time.sleep(0.15)
        for down in (1, 0):
            self.xt.XTestFakeButtonEvent(self.dpy, 1, down, 0)
            self.x11.XFlush(self.dpy)
            time.sleep(0.08)
        time.sleep(0.25)

    def park(self):
        self.xt.XTestFakeMotionEvent(self.dpy, -1, 1390, 990, 0)  # off the window: no hover glow or tooltip
        self.x11.XFlush(self.dpy)

    def window(self, title):
        tree = subprocess.run(['xwininfo', '-root', '-tree'], env=self.env, capture_output=True, text=True).stdout
        for line in tree.splitlines():
            m = re.search(r'"(.*)": \(.*\)\s+(\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)', line)
            if m and (m.group(1) == title or title in m.group(1)):
                w, h, x, y = map(int, m.groups()[1:])
                return x, y, w, h
        return None

    def grab(self, geo, path):
        x, y, w, h = geo
        xwd = subprocess.run(['xwd', '-root', '-silent'], env=self.env, capture_output=True).stdout
        subprocess.run(['convert', 'xwd:-', '-crop', f'{w}x{h}+{x}+{y}', '+repage', f'png:{path}'], input=xwd, check=True)

    def __exit__(self, *a):
        self.x11.XCloseDisplay(self.dpy)
        self.proc.terminate()
        self.proc.wait()


def legend(items, it):
    """The nearest legend to a control (lamps have no name of their own)."""
    cx, cy = it['x'] + it['w'] / 2, it['y'] + it['h'] / 2
    texts = [t for t in items if t['kind'] == 'text' and t['name'] not in ('WBS',)]
    if not texts:
        return ''
    t = min(texts, key=lambda t: (t['x'] + t['w'] / 2 - cx) ** 2 + (t['y'] + t['h'] / 2 - cy) ** 2)
    return t['name']


def numbered(code, items):
    """The controls in reading order (top down, left before right in a row), plus EXTRA widgets."""
    ctl = [dict(i) for i in items if i['kind'] in CONTROLS]
    for c, pat, kind, name, dy in EXTRA:
        t = next((i for i in items if c == code and i['kind'] == 'text' and re.search(pat, i['name'])), None)
        if t and dy:
            ctl.append({'kind': kind, 'name': name, 'value': '', 'x': t['x'] - 20, 'y': t['y'] + dy, 'w': t['w'] + 40, 'h': 20})
        elif t:
            ctl.append(dict(t, kind=kind, name=name, value=t['name']))
    rows = sorted(ctl, key=lambda i: i['y'] + i['h'] / 2)
    out, row = [], []
    for i in rows:  # a row: centres within 12 px of the row's first
        if row and abs((i['y'] + i['h'] / 2) - (row[0]['y'] + row[0]['h'] / 2)) > 12:
            out += sorted(row, key=lambda j: j['x'])
            row = []
        row.append(i)
    out += sorted(row, key=lambda j: j['x'])
    for n, i in enumerate(out, 1):
        i['n'] = n
        i['legend'] = legend(items, i)
    return out


def callouts(shot, ctl, path):
    """The panel with a numbered badge in the margin and a leader line to each control."""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.open(shot).convert('RGB')
    W, H = im.size
    M, R = 46, 10  # margin each side, badge radius
    can = Image.new('RGB', (W + 2 * M, H), INK)
    can.paste(im, (M, 0))
    d = ImageDraw.Draw(can)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 12)
    except OSError:
        font = ImageFont.load_default()
    for side in ('L', 'R'):
        mine = [i for i in ctl if (i['x'] + i['w'] / 2 < W / 2) == (side == 'L')]
        mine.sort(key=lambda i: i['n'])  # badges in number order: their lines do not cross
        ys, gap = [], 2 * R + 4
        for i in mine:  # spread the badges so none overlap, then pull them back inside the picture
            ys.append(max(i['y'] + i['h'] / 2, ys[-1] + gap if ys else R + 2))
        for k in range(len(ys) - 1, -1, -1):
            ys[k] = min(ys[k], (ys[k + 1] - gap) if k + 1 < len(ys) else H - R - 2)
        bx = M / 2 if side == 'L' else W + M + M / 2
        for i, by in zip(mine, ys):
            cx, cy = M + i['x'] + i['w'] / 2, i['y'] + i['h'] / 2
            rad = min(i['w'], i['h']) / 2
            # the line ends on the control's rim, on the side facing the badge
            dx, dy = bx - cx, by - cy
            L = max((dx * dx + dy * dy) ** 0.5, 1)
            if i['kind'] in ('list', 'readout'):  # a box: the end facing the badge
                ex, ey = M + i['x'] + (0 if side == 'L' else i['w']), cy
            else:
                ex, ey = cx + dx / L * rad * 0.9, cy + dy / L * rad * 0.9
            sx = bx + (R if side == 'L' else -R)
            d.line([(sx, by), (ex, ey)], fill=INK, width=4)
            d.line([(sx, by), (ex, ey)], fill=YELLOW, width=2)
            d.ellipse([ex - 3, ey - 3, ex + 3, ey + 3], fill=YELLOW, outline=INK)
            d.ellipse([bx - R, by - R, bx + R, by + R], fill=YELLOW, outline=INK, width=2)
            d.text((bx, by), str(i['n']), fill=INK, font=font, anchor='mm')
    can.save(path, optimize=True)


def flows():
    """The MXL flows on this machine (the bridge's SEND makes one; the run removes the ones it made)."""
    return set(glob.glob('/dev/shm/mxl/*/*.mxl-flow'))


def shoot(c, x, out):
    """Open the standalone, take the map and both pictures. Returns the numbered controls or an error."""
    before = flows()
    try:
        return _shoot(c, x, out)
    finally:
        for f in flows() - before:
            try:
                if json.load(open(os.path.join(f, 'flow_def.json'))).get('label', '').startswith('WBS MXL Bridge'):
                    shutil.rmtree(f, ignore_errors=True)
            except (OSError, ValueError):
                pass


def _shoot(c, x, out):
    mp = os.path.join(out, 'map.json')
    env = dict(x.env, WBS_PANEL_MAP=mp)
    p = subprocess.Popen([c['exe'], '--backend', 'dummy'], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        geo = None
        for _ in range(100):
            time.sleep(0.2)
            geo = geo or x.window(c['title'])
            if geo and os.path.exists(mp) or p.poll() is not None:
                break
        if p.poll() is not None:
            return f'the standalone quit (exit {p.returncode})'
        if not geo:
            return 'no window'
        if not os.path.exists(mp):
            return 'no map (built against a wbs-panel without WBS_PANEL_MAP? rebuild with --build)'
        x.park()
        time.sleep(1.0)
        items = json.load(open(mp))['items']
        ctl = numbered(c['code'], items)
        shot = os.path.join(out, 'shot.png')
        x.grab(geo, shot)
        os.makedirs(c['out'], exist_ok=True)
        callouts(shot, ctl, os.path.join(c['out'], 'panel.png'))
        pressed = [i for i in ctl if i['kind'] in ('push', 'lever') and i['value'] in ('out', 'off')]
        for i in pressed:
            x.click(geo[0] + i['x'] + i['w'] / 2, geo[1] + i['y'] + i['h'] / 2)
        x.park()
        time.sleep(1.0)
        if pressed:
            x.grab(geo, os.path.join(c['out'], 'panel-pressed.png'))
            subprocess.run(['convert', os.path.join(c['out'], 'panel-pressed.png'), '-strip', os.path.join(c['out'], 'panel-pressed.png')])
        return ctl
    finally:
        p.terminate()
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('codes', nargs='*', help='plugin codes (M466, SONIC, WATERMARK, MXLBRIDGE …); none = all')
    ap.add_argument('--build', action='store_true', help='cargo build each standalone first')
    ap.add_argument('--dry-run', action='store_true', help='list the plugins and what would be written; change nothing')
    a = ap.parse_args()
    cs, bp = plugins(a.codes)
    if a.dry_run:
        for c in cs:
            print(f"{c['code']:10} {c['title']:36} {'built' if os.path.exists(c['exe']) else 'NOT BUILT'}  -> "
                  f"{os.path.relpath(c['out'], ROOT)}/panel.png, panel-pressed.png")
        return 0
    bad = 0
    with tempfile.TemporaryDirectory() as tmp, X() as x:
        for c in cs:
            print(f"== {c['code']}  {c['title']}")
            if a.build:
                ok, log = build(c, bp)
                if not ok:
                    print('   build failed\n' + log)
                    bad += 1
                    continue
            if not os.path.exists(c['exe']):
                print(f"   not built: {c['exe']} (run with --build)")
                bad += 1
                continue
            out = os.path.join(tmp, c['code'])
            os.makedirs(out)
            ctl = shoot(c, x, out)
            if isinstance(ctl, str):
                print('   ' + ctl)
                bad += 1
                continue
            for i in ctl:
                print(f"   {i['n']:2} {i['kind']:5} {i['name']:22} {i['value']:12} [{i['legend']}]")
            for f in ('panel.png', 'panel-pressed.png'):
                f = os.path.join(c['out'], f)
                if os.path.exists(f):
                    print(f"   {os.path.relpath(f, ROOT)}  {os.path.getsize(f) // 1024} KB")
    print('ALL DONE' if not bad else f'{bad} FAILED')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
