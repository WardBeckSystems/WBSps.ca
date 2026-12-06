---
name: page-screenshot
description: Look at a web page or web app you built, in headless Chrome, before calling UI work done. Use to verify layout, alignment, colours, overlaps or a visual change; to screenshot a local build, a static folder or a live URL; or when another session may share the dev server / debug port.
---

# Page screenshot

Render it and look at it. Code that type-checks can still be misaligned, clipped or the wrong colour.

```sh
T=/home/anthony/Documents/GitProjects/WBSps.ca/tools
node $T/screenshot.mjs https://wbsps.ca/ --out /tmp/home.png
node $T/screenshot.mjs index.html#p51 --serve . --size 1500x1000 --out /tmp/p51.png
node $T/screenshot.mjs '#filters' --serve /tmp/build --scale 2 --clip 800,780,1220,1300 --wait 6000 --out /tmp/zoom.png
```

Then open the PNG with the Read tool and actually look.

## Rules that save hours

- **Own everything.** The script starts its own Chrome on a random debug port with a fresh profile and serves the
  folder on a random port. Never reuse a shared port (9333, 8791…): other sessions serve other builds there and
  drive each other's pages.
- **Fresh profile every shot.** A PWA service worker caches the old bundle: a rebuilt page that "didn't change"
  is usually cache.
- **Build to a scratch folder** (`vite build --outDir /tmp/…`), not the project's `dist/` another session uses.
- **Zoom to read:** `--scale 2|3` with `--clip x,y,w,h` (CSS pixels of the window).
- **`--wait` is a fixed delay.** Pages that poll or animate never go idle.
- **Live hardware:** apps that talk to a local daemon (the XTM → Audio Tap on :8467) do so from headless Chrome
  too. Don't script clicks that switch real things on (ENGAGE, POWER, START).
- **Never `pkill -f` a pattern that also appears in your own command** (it kills your shell). Find pids with
  `ps -eo pid,args | grep "[u]ser-data-dir=/tmp/shot"` and kill those.

Details: `node $T/screenshot.mjs --help`.
