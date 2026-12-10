// Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
/**
 * drive_lookup.js: find a file's copy on the archive's Google Drive lazily, so pages can show scans the site does not carry.
 *
 * Only the 1-in-256 slice of the Drive map that holds a path is fetched (_catalog/drive/xx.json, made by
 * make_drive_links.py; the slice is FNV-1a over the path's UTF-8 bytes, low byte), and only when it is needed.
 *   driveLookup(path) -> Promise<[id, resourceKey, public?] | null>      path: a 2026 path, or ../WBSps.env/<archive path>
 *   driveThumb(d, size) a Drive thumbnail URL for a lookup result
 *   wbsRepoRaw(src)   the raw GitHub URL of a file in a WardBeckSystems repo clone path, or null
 *   wbsOff(img)       an <img> that did not load (the scan is not on the website): its Drive copy, else its repo on GitHub, else a card
 *   wbsTurn(img)      an <img data-rot="90|180|270"> that loaded: redrawn upright (counter-clockwise) so it fits its box
 *
 * Reads:   _catalog/drive/<xx>.json beside this script (fetched), Google Drive thumbnails
 * Writes:  nothing; changes the <img> elements it is given
 * Status:  runtime (served on the site as _catalog/drive_lookup.js; make_drive_links.py copies it to 2026/_catalog)
 * Rerun:   n/a
 * Needs:   a browser
 *
 * Usage:
 *     <script src="_catalog/drive_lookup.js"></script>
 *     <img src="<path>" data-f="<2026 path>" data-size="320" onerror="wbsOff(this)">
 *     <img src="<path>" data-rot="90" onload="wbsTurn(this)">
 *
 * Tutorial:
 *     1. Edit it here, then copy it to the site's _catalog/drive_lookup.js (make_drive_links.py copies it into 2026/_catalog).
 *     2. If shard_of() in make_drive_links.py changes, change shardOf here the same way, or every lookup misses.
 *     3. Check a page with a scan that is not published: it should show the Drive thumbnail or the GitHub link.
 *
 * Related: tools/pipeline/make_drive_links.py, tools/engineering/make_catalog.py, tools/pipeline/wbs_drawings.js
 */
(() => {
  const here = document.currentScript ? document.currentScript.src : '';
  const base = here ? here.replace(/drive_lookup\.js(\?.*)?$/, '') : '_catalog/';   // …/_catalog/
  const shards = {};
  const shardOf = key => {   // FNV-1a over UTF-8, low byte, as in make_drive_links.py
    let h = 0x811c9dc5;
    for (const b of new TextEncoder().encode(key)) { h ^= b; h = Math.imul(h, 0x01000193) >>> 0; }
    return (h & 0xff).toString(16).padStart(2, '0');
  };
  window.driveLookup = path => {
    const s = shardOf(path);
    shards[s] = shards[s] || fetch(base + 'drive/' + s + '.json').then(r => (r.ok ? r.json() : {})).catch(() => ({}));
    return shards[s].then(m => m[path] || null);
  };
  window.driveThumb = (d, size) =>
    `https://drive.google.com/thumbnail?sz=w${size || 640}&id=${d[0]}${d[1] ? '&resourcekey=' + encodeURIComponent(d[1]) : ''}`;
  window.wbsTurn = img => {
    const deg = +img.dataset.rot;
    if (!deg || img.dataset.turned || !img.naturalWidth) return;
    img.dataset.turned = '1';
    const side = deg === 90 || deg === 270, w = img.naturalWidth, h = img.naturalHeight;
    const k = Math.min(1, 1600 / Math.max(w, h));
    const cv = document.createElement('canvas');
    cv.width = (side ? h : w) * k; cv.height = (side ? w : h) * k;
    const g = cv.getContext('2d');
    g.translate(cv.width / 2, cv.height / 2);
    g.rotate(-deg * Math.PI / 180);
    g.drawImage(img, -w * k / 2, -h * k / 2, w * k, h * k);
    cv.className = img.className;
    cv.title = `shown turned ${deg}\u00b0 (rotation audit)`;
    cv.setAttribute('role', 'img');
    cv.dataset.f = img.dataset.f || '';
    img.replaceWith(cv);
  };
  // a repo's files: Github.WardBeckSystems/[family/[group/]]<repo>/<path> (tools/wbs_home.py path_re); every repo holds its
  // original scans, so a scan the website does not carry is read from its repository on GitHub
  const REPO_RE = /Github\.WardBeckSystems\/(?:(?:MODULES|CONSOLE|SUBASSEMBLY|INTERCOM|PRODUCTS)\/(?:[A-Z][A-Z0-9-]*\/)?)?([^\/]+)\/(.+)$/;
  // a module's clone path is on the Drive map as Modules/<CAT>/<M>/<file> (as in viewer.html)
  const MOD_RE = /Github\.WardBeckSystems\/(?:(?:MODULES|CONSOLE|SUBASSEMBLY|INTERCOM|PRODUCTS)\/(?:[A-Z][A-Z0-9-]*\/)?)?MODULES\.([A-Z0-9-]+)\.(R?[A-Z]*\d+[A-Z0-9]*?)(?:-[^\/]+)?\/(.+)$/;
  window.wbsRepoRaw = src => {
    const g = decodeURIComponent(src || '').match(REPO_RE);
    return g ? `https://github.com/WardBeckSystems/${g[1]}/raw/main/${g[2].split('/').map(encodeURIComponent).join('/')}` : null;
  };
  // an <img> that did not load (the scan is not on the website): its Google Drive copy first, then its repository on
  // GitHub, and only when neither has it a card
  window.wbsOff = img => {
    const card = () => img.replaceWith(Object.assign(document.createElement('span'), { className: 'offline', textContent: 'scan kept in the archive' }));
    if (img.dataset.tried) return card();
    img.dataset.tried = '1';
    const src = decodeURIComponent(img.dataset.repo || img.getAttribute('src') || '');   // data-repo: its clone path, when src is not
    const raw = window.wbsRepoRaw(src);
    const mm = src.match(MOD_RE);
    const keys = [img.dataset.f, src.replace(/^(\.\.\/)+/, ''), mm && `Modules/${mm[1]}/${mm[2]}/${mm[3]}`].filter(Boolean);
    const repo = () => {
      if (!raw) return card();
      img.onerror = card;
      img.src = raw;
      img.title = 'From its repository on GitHub';
    };
    const next = i => i >= keys.length ? Promise.resolve(null) : window.driveLookup(keys[i]).then(d => d || next(i + 1));
    next(0).then(d => {
      if (!d || (!d[2] && raw)) return repo();   // a Drive copy only signed-in staff can see loses to the public repo
      img.onerror = repo;
      img.src = window.driveThumb(d, img.dataset.size || 640);
      if (!d[2]) img.title = 'From the archive’s Google Drive: sign in with access to see it';
    });
  };
})();
