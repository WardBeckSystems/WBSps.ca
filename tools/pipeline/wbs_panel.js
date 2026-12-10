/**
 * Copyright (c) 2016 Tony Kuzub, contributor and maintainer (1@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
 *
 * wbs_panel.js: a Ward-Beck module's front panel drawn as a CAD line drawing, live in the page, from the simulator's layouts.
 *
 * The layouts are the simulator's own (TPL and tplFor): make_html.py fills them in at the TPL marker comment below, from
 * simulator_template.html when it copies this file into _catalog/, so the panel here, on the index and in the
 * simulator always agree: faceplate, screws, badge, then each control in order down the strip (knobs, switches,
 * buttons, fader, meter). It also exposes the layouts as window.WBS_TPL / window.wbsTplFor for wbs_live_panel.js.
 * This source file is not loadable as it is: TPL is only defined once the marker is filled in.
 *
 * Reads:   the svg's data-m / data-n / data-cat
 * Writes:  nothing on the server; draws into the <svg>
 * Status:  runtime (served on the site as _catalog/wbs_panel.js, written by make_html.py with TPL filled in)
 * Rerun:   n/a (a browser script); edit here, then make_html.py writes the _catalog/ copy
 * Needs:   a browser
 *
 * Usage:
 *     <svg class="wbs-panel" data-m="M450B" data-n="Program Summing Amplifier" data-cat="SUMMING"></svg>   drawn on load
 *     wbsPanel(svg, {m: code, n: name, cat: category})                                                     draws into an <svg>
 *
 * Tutorial:
 *     1. Edit this file, never _catalog/wbs_panel.js (make_html.py rewrites it). Keep the TPL marker comment.
 *     2. node --check tools/pipeline/wbs_panel.js, then run make_html.py.
 *     3. Check a module page and the index margin panels (tools/engineering/make_index.py loads it too).
 *
 * Related: tools/pipeline/wbs_live_panel.js, tools/pipeline/make_html.py, tools/pipeline/simulator_template.html,
 *          tools/engineering/make_index.py
 */
(() => {
  /*TPL*/
  window.WBS_TPL = TPL; window.wbsTplFor = tplFor;   // the layouts, for the live panel too (wbs_live_panel.js)
  const NS = 'http://www.w3.org/2000/svg';
  const el = (t, a, p) => { const x = document.createElementNS(NS, t); for (const k in a) x.setAttribute(k, a[k]); p.appendChild(x); return x; };
  const rowH = { knob: 84, sw: 50, btn: 52, fader: 190, rot: 92, meter: 96 };
  const draw = (svg, m) => {
    const tpl = TPL[tplFor({ code: m.m || m.code, name: m.n || m.name, category: m.cat || m.category })] || TPL.amp, W = 120;
    const H = 90 + tpl.controls.reduce((a, c) => a + rowH[c[0]], 0) + 30;
    svg.innerHTML = '';
    svg.setAttribute('viewBox', `-2 -2 ${W + 4} ${H + 4}`);
    const lab = (t, x, y, size) => { const e = el('text', { x, y, 'font-size': size }, svg); e.textContent = t; };
    el('rect', { x: 0, y: 0, width: W, height: H, rx: 3, class: 'ln' }, svg);
    el('rect', { x: 4, y: 4, width: W - 8, height: H - 8, rx: 2, class: 'ln', 'stroke-dasharray': '3 2' }, svg);
    [10, H - 10].forEach(y => { el('circle', { cx: W / 2, cy: y, r: 3, class: 'ln' }, svg); el('line', { x1: W / 2 - 2, y1: y, x2: W / 2 + 2, y2: y, class: 'ln' }, svg); });
    el('rect', { x: 14, y: 20, width: W - 28, height: 18, rx: 6, class: 'ln' }, svg);
    lab('WBS', W / 2, 33, 11); lab(m.m, W / 2, 56, 12);
    let y = 86;
    tpl.controls.forEach(c => {
      const [type, , label] = c, cx = W / 2;
      lab(label, cx, y + 8, 7);
      if (type === 'knob' || type === 'rot') {
        const cy = y + 38;
        el('circle', { cx, cy, r: 17, class: 'ln' }, svg); el('circle', { cx, cy, r: 11, class: 'ln' }, svg);
        el('line', { x1: cx, y1: cy - 11, x2: cx, y2: cy - 3, class: 'ln' }, svg);
        for (let i = 0; i <= 10; i++) { const a = (-135 + i * 27) * Math.PI / 180;
          el('line', { x1: cx + Math.sin(a) * 20, y1: cy - Math.cos(a) * 20, x2: cx + Math.sin(a) * 24, y2: cy - Math.cos(a) * 24, class: 'ln' }, svg); }
      } else if (type === 'sw') {
        el('rect', { x: cx - 9, y: y + 16, width: 18, height: 26, rx: 2, class: 'ln' }, svg); el('circle', { cx, cy: y + 23, r: 3.5, class: 'fi' }, svg);
      } else if (type === 'btn') {
        el('rect', { x: cx - 16, y: y + 16, width: 32, height: 24, rx: 3, class: 'ln' }, svg); el('rect', { x: cx - 11, y: y + 20, width: 22, height: 16, rx: 2, class: 'ln' }, svg);
      } else if (type === 'fader') {
        const top = y + 22, len = 150;
        el('rect', { x: cx - 2, y: top, width: 4, height: len, class: 'ln' }, svg);
        for (let k = 0; k <= 7; k++) el('line', { x1: cx + 8, y1: top + k * len / 7, x2: cx + 14, y2: top + k * len / 7, class: 'ln' }, svg);
        el('rect', { x: cx - 13, y: top + len * .3, width: 26, height: 14, rx: 2, class: 'ln' }, svg);
        el('line', { x1: cx - 10, y1: top + len * .3 + 7, x2: cx + 10, y2: top + len * .3 + 7, class: 'ln' }, svg);
      } else if (type === 'meter') {
        el('rect', { x: 12, y: y + 13, width: W - 24, height: 72, rx: 3, class: 'ln' }, svg);
        el('path', { d: `M${cx - 40},${y + 50} Q${cx},${y + 28} ${cx + 40},${y + 50}`, class: 'ln' }, svg);
        el('line', { x1: cx, y1: y + 80, x2: cx + 14, y2: y + 36, class: 'ln' }, svg);
      }
      y += rowH[type];
    });
  };
  window.wbsPanel = draw;
  const css = document.createElement('style');
  css.textContent = '.wbs-panel .ln,.fp .ln{fill:none;stroke:var(--type,#1f1e1c);stroke-width:1.1}.wbs-panel .fi,.fp .fi{fill:var(--type,#1f1e1c)}' +
    '.wbs-panel text,.fp text{fill:var(--type,#1f1e1c);font-family:Arial,sans-serif;font-weight:700;text-anchor:middle}';
  document.head.appendChild(css);
  const all = () => document.querySelectorAll('svg.wbs-panel[data-m]').forEach(svg => draw(svg, svg.dataset));
  document.readyState === 'loading' ? addEventListener('DOMContentLoaded', all) : all();
})();
