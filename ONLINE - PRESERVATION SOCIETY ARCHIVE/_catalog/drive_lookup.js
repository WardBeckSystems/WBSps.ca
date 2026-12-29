// Copyright (c) 2016 Tony Kuzub, contributor and maintainer (i@like.audio). Licensed under the Apache License, Version 2.0 (http://www.apache.org/licenses/LICENSE-2.0). Ward-Beck Systems is a trademark (Ward-Beck.com - Ward-Beck.ca).
/**
 * drive_lookup.js: find a file's copy on the archive's Google Drive lazily, so pages can show scans the site does not carry.
 *
 * Only the 1-in-256 slice of the Drive map that holds a path is fetched (_catalog/drive/<slice>.json, made by
 * make_drive_links.py; the slice is FNV-1a (Fowler–Noll–Vo, variant 1a) over the path's UTF-8 bytes, low byte), and
 * only when it is needed.
 *   driveLookup(path) -> Promise<[id, resourceKey, public?] | null>      path: a 2026 path, or ../WBSps.env/<archive path>
 *   driveThumb(lookupResult, size)   a Drive thumbnail URL (Uniform Resource Locator) for a lookup result
 *   wbsRepoRaw(clonePath)   the raw GitHub URL of a file in a WardBeckSystems repository clone path, or null
 *   wbsOff(imageElement)    an image element that did not load (the scan is not on the website): its Drive copy, else
 *                           its repository on GitHub, else a card
 *   wbsTurn(imageElement)   an image element with data-rot 90, 180 or 270 that loaded: redrawn upright
 *                           (counter-clockwise) so it fits its box
 *
 * Reads:   _catalog/drive/<slice>.json beside this script (fetched), Google Drive thumbnails
 * Writes:  nothing; changes the image elements it is given
 * Status:  runtime (served on the site as _catalog/drive_lookup.js; make_drive_links.py copies it to 2026/_catalog)
 * Rerun:   not applicable
 * Needs:   a browser
 *
 * Usage (on a page, in words):
 *     a script element whose source is _catalog/drive_lookup.js;
 *     an image element with data-f="<2026 path>", data-size="320" and onerror="wbsOff(this)";
 *     an image element with data-rot="90" and onload="wbsTurn(this)".
 *
 * Tutorial:
 *     1. Edit it here, then copy it to the site's _catalog/drive_lookup.js (make_drive_links.py copies it into 2026/_catalog).
 *     2. If shard_of() in make_drive_links.py changes, change shardOf here the same way, or every lookup misses.
 *     3. Check a page with a scan that is not published: it should show the Drive thumbnail or the GitHub link.
 *
 * Related: tools/pipeline/make_drive_links.py, tools/engineering/make_catalog.py, tools/pipeline/wbs_drawings.js
 */
(() => {
  const scriptAddress = document.currentScript ? document.currentScript.src : '';
  const catalogBase = scriptAddress ? scriptAddress.replace(/drive_lookup\.js(\?.*)?$/, '') : '_catalog/';   // …/_catalog/
  const shards = {};
  const shardOf = key => {   // FNV-1a (Fowler–Noll–Vo, variant 1a) over UTF-8, low byte, as in make_drive_links.py
    let hash = 0x811c9dc5;
    for (const byteValue of new TextEncoder().encode(key)) { hash ^= byteValue; hash = Math.imul(hash, 0x01000193) >>> 0; }
    return (hash & 0xff).toString(16).padStart(2, '0');
  };
  window.driveLookup = path => {
    const shardName = shardOf(path);
    shards[shardName] = shards[shardName]
      || fetch(catalogBase + 'drive/' + shardName + '.json').then(response => (response.ok ? response.json() : {})).catch(() => ({}));
    return shards[shardName].then(shardMap => shardMap[path] || null);
  };
  window.driveThumb = (lookupResult, size) =>
    `https://drive.google.com/thumbnail?sz=w${size || 640}&id=${lookupResult[0]}${lookupResult[1] ? '&resourcekey=' + encodeURIComponent(lookupResult[1]) : ''}`;
  window.wbsTurn = imageElement => {
    const rotationDegrees = +imageElement.dataset.rot;
    if (!rotationDegrees || imageElement.dataset.turned || !imageElement.naturalWidth) return;
    imageElement.dataset.turned = '1';
    const sideways = rotationDegrees === 90 || rotationDegrees === 270;
    const naturalWidth = imageElement.naturalWidth, naturalHeight = imageElement.naturalHeight;
    const scale = Math.min(1, 1600 / Math.max(naturalWidth, naturalHeight));
    const canvas = document.createElement('canvas');
    canvas.width = (sideways ? naturalHeight : naturalWidth) * scale; canvas.height = (sideways ? naturalWidth : naturalHeight) * scale;
    const drawingContext = canvas.getContext('2d');
    drawingContext.translate(canvas.width / 2, canvas.height / 2);
    drawingContext.rotate(-rotationDegrees * Math.PI / 180);
    drawingContext.drawImage(imageElement, -naturalWidth * scale / 2, -naturalHeight * scale / 2, naturalWidth * scale, naturalHeight * scale);
    canvas.className = imageElement.className;
    canvas.title = `shown turned ${rotationDegrees}\u00b0 (rotation audit)`;
    canvas.setAttribute('role', 'img');
    canvas.dataset.f = imageElement.dataset.f || '';
    imageElement.replaceWith(canvas);
  };
  // a repository's files: Github.WardBeckSystems/[family/[group/]]<repository>/<path> (tools/wbs_home.py path_re); every
  // repository holds its original scans, so a scan the website does not carry is read from its repository on GitHub
  const REPOSITORY_PATH_PATTERN = /Github\.WardBeckSystems\/(?:(?:MODULES|CONSOLE|SUBASSEMBLY|INTERCOM|PRODUCTS)\/(?:[A-Z][A-Z0-9-]*\/)?)?([^\/]+)\/(.+)$/;
  // a module's clone path is on the Drive map as Modules/<category>/<module>/<file> (as in viewer.html)
  const MODULE_PATH_PATTERN = /Github\.WardBeckSystems\/(?:(?:MODULES|CONSOLE|SUBASSEMBLY|INTERCOM|PRODUCTS)\/(?:[A-Z][A-Z0-9-]*\/)?)?MODULES\.([A-Z0-9-]+)\.(R?[A-Z]*\d+[A-Z0-9]*?)(?:-[^\/]+)?\/(.+)$/;
  window.wbsRepoRaw = clonePath => {
    const pathMatch = decodeURIComponent(clonePath || '').match(REPOSITORY_PATH_PATTERN);
    return pathMatch ? `https://github.com/WardBeckSystems/${pathMatch[1]}/raw/main/${pathMatch[2].split('/').map(encodeURIComponent).join('/')}` : null;
  };
  // an image element that did not load (the scan is not on the website): its Google Drive copy first, then its
  // repository on GitHub, and only when neither has it a card
  window.wbsOff = imageElement => {
    const card = () => imageElement.replaceWith(Object.assign(document.createElement('span'), { className: 'offline', textContent: 'scan kept in the archive' }));
    if (imageElement.dataset.tried) return card();
    imageElement.dataset.tried = '1';
    // data-repo: its clone path, when the source attribute is not
    const clonePath = decodeURIComponent(imageElement.dataset.repo || imageElement.getAttribute('src') || '');
    const rawAddress = window.wbsRepoRaw(clonePath);
    const moduleMatch = clonePath.match(MODULE_PATH_PATTERN);
    const keys = [imageElement.dataset.f, clonePath.replace(/^(\.\.\/)+/, ''), moduleMatch && `Modules/${moduleMatch[1]}/${moduleMatch[2]}/${moduleMatch[3]}`].filter(Boolean);
    const fromRepository = () => {
      if (!rawAddress) return card();
      imageElement.onerror = card;
      imageElement.src = rawAddress;
      imageElement.title = 'From its repository on GitHub';
    };
    const lookupFrom = keyIndex => keyIndex >= keys.length ? Promise.resolve(null)
      : window.driveLookup(keys[keyIndex]).then(lookupResult => lookupResult || lookupFrom(keyIndex + 1));
    lookupFrom(0).then(lookupResult => {
      if (!lookupResult || (!lookupResult[2] && rawAddress)) return fromRepository();   // a Drive copy only signed-in staff can see loses to the public repository
      imageElement.onerror = fromRepository;
      imageElement.src = window.driveThumb(lookupResult, imageElement.dataset.size || 640);
      if (!lookupResult[2]) imageElement.title = 'From the archive’s Google Drive: sign in with access to see it';
    });
  };
})();
