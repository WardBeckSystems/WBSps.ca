/**
 * wbs_scan.js — the photocopier's scanner bar, passing down the paper as the reader scrolls down to it.
 *
 * Binder pages (.page, the index): each sheet is scanned once, when it first comes into view.
 * One long sheet (.sheet, the wiki and status pages): each time the reader has scrolled down most of a screen, the bar
 * sweeps the part of the sheet that has just come into view.
 * Off when the reader asks for reduced motion.
 *
 * Also on every page: the LIKE.AUDIO link, always in the bottom right corner, and in the top right a coffee cup that
 * gives a little shake when the reader stops moving the pointer. A click on the cup opens "Make a donation to the WBSps
 * preservation society": the ways to give as plain link buttons (user, 2026-12-19: "the wbsps should have buttons for
 * donations of the sorts as normal links"), as the XTM (Ward-Beck XTM console)'s cup does (its
 * src/views/donate-cup.ts).
 * HARDWARE, SOFTWARE, DOCUMENTATION: a new issue on WardBeckSystems/preservation-society; BUY A MUG, PAYPAL, REQUEST A
 * FEATURE: paypal.me/APKaudio; REPORT A BUG: a new issue on WardBeckSystems/WBSps.ca, the page filled in.
 * And the letterhead (the index's): the Ward-Beck mark, "WBSps.ca Archive", where the records come from, at the top of
 * every sheet of paper that does not already carry it.
 */
(() => {
  const badge = Object.assign(document.createElement('a'), { href: 'https://like.audio', target: '_blank', rel: 'noopener', textContent: 'LIKE.AUDIO',
    title: 'like.audio', className: 'wbs-like' });
  badge.style.cssText = 'position:fixed;right:10px;bottom:10px;z-index:30;font:700 11px/1 "Courier Prime","Courier New",monospace;letter-spacing:.12em;' +
    'color:#e8e4d8;background:#1f1e1cdd;border:1px solid #4a4843;border-radius:3px;padding:5px 8px;text-decoration:none';
  const TITLE = 'Make a donation to the WBSps preservation society';
  const cup = Object.assign(document.createElement('button'), { type: 'button', title: TITLE, className: 'wbs-coffee', ariaLabel: TITLE });
  cup.setAttribute('aria-expanded', 'false');
  const PAYPAL = 'https://paypal.me/APKaudio';
  const offer = (kind) => 'https://github.com/WardBeckSystems/preservation-society/issues/new?title=' + encodeURIComponent('Donation: ' + kind) +
    '&body=' + encodeURIComponent('I would like to donate ' + kind + ' to the WBSps preservation society.\n\nWhat it is:\n\nWhere it is:\n');
  const bug = () => 'https://github.com/WardBeckSystems/WBSps.ca/issues/new?labels=bug&title=' + encodeURIComponent('Bug: ') +
    '&body=' + encodeURIComponent('What happened:\n\nWhat I expected:\n\nPage: ' + location.href + '\nBrowser: ' + navigator.userAgent + '\n');
  const escapeAttribute = (value) => value.replace(/&/g, '&amp;').replace(/"/g, '&quot;');
  const card = Object.assign(document.createElement('div'), { className: 'wbs-coffee-card', hidden: true });
  card.setAttribute('role', 'dialog');
  card.setAttribute('aria-label', TITLE);
  const ways = () => [['HARDWARE', offer('hardware')], ['SOFTWARE', offer('software')], ['DOCUMENTATION', offer('documentation')],
    ['BUY A MUG', PAYPAL], ['PAYPAL', PAYPAL], ['REQUEST A FEATURE', PAYPAL], ['REPORT A BUG', bug()]]
    .map(([label, link]) => `<a href="${escapeAttribute(link)}" target="_blank" rel="noopener noreferrer">${label}</a>`).join('');
  const shut = () => { card.hidden = true; cup.setAttribute('aria-expanded', 'false'); };
  cup.addEventListener('click', (event) => {
    event.stopPropagation();
    if (!card.hidden) return shut();
    card.innerHTML = `<p>${TITLE}</p>` + ways();
    card.hidden = false;
    cup.setAttribute('aria-expanded', 'true');
  });
  addEventListener('pointerdown', (event) => { if (!card.hidden && !card.contains(event.target) && !cup.contains(event.target)) shut(); }, true);
  addEventListener('keydown', (event) => { if (event.key === 'Escape') shut(); });
  card.addEventListener('click', (event) => { if (event.target.closest('a')) shut(); });
  cup.innerHTML = '<svg viewBox="0 0 40 40" width="34" height="34" aria-hidden="true"><g fill="none" stroke="#1f1e1c" stroke-width="2.2" stroke-linecap="round">' +
    '<path d="M9 16h19v9a8 8 0 0 1-8 8h-3a8 8 0 0 1-8-8z" fill="#fbfaf4"/><path d="M28 18h3a4 4 0 0 1 0 8h-3"/><path d="M6 35h25"/>' +
    '<path class="st" d="M14 12c-2-2 2-3 0-6M19 12c-2-2 2-3 0-6M24 12c-2-2 2-3 0-6" stroke-width="1.6"/></g></svg>';
  cup.style.cssText = 'position:fixed;right:10px;top:10px;z-index:30;display:block;line-height:0;background:#fbfaf4ee;border:1px solid #cfcabc;' +
    'border-radius:50%;padding:4px;box-shadow:0 2px 8px #0004;cursor:pointer';
  const css = document.createElement('style');
  css.textContent = '@keyframes wbs-shake{0%,100%{transform:rotate(0)}15%{transform:rotate(-14deg)}30%{transform:rotate(12deg)}45%{transform:rotate(-9deg)}' +
    '60%{transform:rotate(6deg)}75%{transform:rotate(-3deg)}}.wbs-coffee.shake{animation:wbs-shake .8s ease-in-out}.wbs-coffee:hover{transform:scale(1.08)}' +
    '.wbs-coffee-card{position:fixed;right:10px;top:58px;z-index:31;width:230px;box-sizing:border-box;padding:12px;background:#fbfaf4;' +
    'border:1px solid #cfcabc;border-radius:4px;box-shadow:0 4px 16px #0005;font:700 12px/1.3 "Courier Prime","Courier New",monospace;color:#1f1e1c}' +
    '.wbs-coffee-card[hidden]{display:none}.wbs-coffee-card p{margin:0 0 10px;font-size:13px}' +
    '.wbs-coffee-card a{display:block;margin:6px 0 0;padding:7px 10px;border:1px solid #1f1e1c;border-radius:3px;color:#1f1e1c;' +
    'text-decoration:none;letter-spacing:.08em;background:#fff}.wbs-coffee-card a:hover,.wbs-coffee-card a:focus-visible{background:#1f1e1c;color:#fbfaf4}' +
    '@media print{.wbs-coffee,.wbs-like,.wbs-coffee-card{display:none}}';
  let idle = null, moved = false;
  const shake = () => { cup.classList.remove('shake'); void cup.offsetWidth; cup.classList.add('shake'); idle = setTimeout(shake, 7000); };
  addEventListener('pointermove', () => {   // still for a moment after moving: the cup asks, then again now and then
    moved = true; clearTimeout(idle);
    if (!matchMedia('(prefers-reduced-motion: reduce)').matches) idle = setTimeout(shake, 2500);
  }, { passive: true });
  const thisScript = [...document.scripts].find(script => /_catalog\/wbs_scan\.js/.test(script.src));
  const root = thisScript ? thisScript.src.replace(/_catalog\/wbs_scan\.js.*$/, '') : '';
  const letterhead = () => {
    const paper = document.querySelector('article.sheet, article.page');
    if (!paper || paper.querySelector('.letterhead') || document.querySelector('.letterhead')) return;
    const what = (document.title || '').split(' · ')[0].trim();
    const link = document.createElement('a');   // the letterhead takes you back to the archive's index
    link.className = 'letterhead wbs-lh';
    link.href = root + 'index.html';
    link.title = 'Back to the archive index';
    link.innerHTML = `<img src="${root}WBS_Logo.svg" alt="Ward-Beck Systems"><p>WBSps.ca Archive${what && !/^WBSps/i.test(what) ? ' · ' + what.replace(/[<&]/g, '') : ''}` +
      '<br><small>The records of Ward-Beck Systems Limited, Scarborough, Ontario</small></p>';
    paper.prepend(link);
  };
  css.textContent += '.wbs-lh{display:flex;gap:14px;align-items:center;margin:0 0 1.4em;font:14px/1.35 "Courier Prime","Courier New",monospace;color:#1f1e1c;text-decoration:none}' +
    '.wbs-lh:hover{background:transparent}.wbs-lh:hover p{text-decoration:underline}' +
    '.wbs-lh img{width:70px;flex:none;opacity:.85}.wbs-lh p{margin:0}.wbs-lh small{color:#6d6a63}';
  (document.body ? Promise.resolve() : new Promise(resolve => addEventListener('DOMContentLoaded', resolve))).then(() => {
    document.head.appendChild(css);
    document.body.append(badge, cup, card);
    letterhead();
  });
})();
(() => {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  document.head.insertAdjacentHTML('beforeend', `<style>
.wbs-scan { position:absolute; left:0; right:0; height:120px; pointer-events:none; z-index:4;
  background:linear-gradient(to bottom, transparent, rgba(150,210,255,.18) 75%, rgba(225,245,255,.6) 94%, transparent) }
</style>`);
  const sweep = (host, from, to, duration) => {   // a bar from y=from to y=to inside host (pixels, host coordinates)
    const bar = document.createElement('div');
    bar.className = 'wbs-scan';
    host.appendChild(bar);
    bar.animate([{ top: from - 120 + 'px' }, { top: to + 'px' }], { duration, easing: 'ease-in' }).finished.then(() => bar.remove());
  };
  const pages = [...document.querySelectorAll('.page')];
  if (pages.length) {
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (!entry.isIntersecting || entry.target.dataset.scanned) return;
      entry.target.dataset.scanned = '1';
      observer.unobserve(entry.target);
      if (entry.target.querySelector('.scan')) return entry.target.classList.add('scanned');   // the index's own toner and bar
      if (getComputedStyle(entry.target).position === 'static') entry.target.style.position = 'relative';
      sweep(entry.target, 0, entry.target.offsetHeight, 1600);
    }), { threshold: .2 });
    pages.forEach(page => observer.observe(page));
    return;
  }
  const sheet = document.querySelector('.sheet');
  if (!sheet) return;
  let done = 0;   // how far down the sheet has been scanned (pixels, sheet coordinates)
  const check = () => {
    const top = sheet.getBoundingClientRect().top, seen = Math.min(sheet.offsetHeight, innerHeight - top);
    if (seen - done < innerHeight * .6) return;
    const from = Math.max(0, done - 40);
    done = seen;
    sweep(sheet, from, seen, Math.min(1600, 500 + (seen - from) * .9));
  };
  sweep(sheet, 0, Math.min(sheet.offsetHeight, innerHeight - sheet.getBoundingClientRect().top), 1400);
  done = innerHeight - sheet.getBoundingClientRect().top;
  addEventListener('scroll', () => requestAnimationFrame(check), { passive: true });
})();

// a table's first column keeps a short code whole (user, 2026-12-06: part numbers wrapped as "10-" / "001"): a cell
// with no spaces, up to 20 characters (10-001, AMS4-BOTTOM, EB-FP-8P-5.08), does not break at its hyphens.
(function () {
  const keep = () => document.querySelectorAll('tr > td:first-child').forEach(cell => {
    const text = cell.textContent.trim();
    if (text && text.length <= 20 && !/\s/.test(text)) cell.style.whiteSpace = 'nowrap';
  });
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', keep); else keep();
})();
