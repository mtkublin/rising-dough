/*
 * Guide card client (T-UG13, ADR-0192, docs/design/guide). Loaded through lazy.js while a card shows.
 * - Ring: the control marked data-guide-target="<key>" that the card names (data-guide-ring) gets
 *   rd-guide-target + rd-guide-ring (--filled on a filled button) and is scrolled to the middle of
 *   the view (smooth unless reduced motion). Redrawn after every card swap; never travels.
 * - Dialog: while a <dialog> is open the body carries data-guide-dialog="open" (CSS moves the card left
 *   from 1200 px, the overlay tour card from 1440 px; a pill takes its place below 1200 px); the card slides 250 ms, a jump under reduced motion.
 * - A dialog closed with no save in between shows the card's "nothing was saved" line (no server write).
 * Card actions are plain HTMX forms in fragments/guide/card.html; no inline script, no hx-on.
 */
const RING = ['rd-guide-target', 'rd-guide-ring'];
const FILLED = 'rd-guide-ring--filled';
const SAVED = [
  'guide-changed',
  'balance-stale',
  'budget-stale',
  'forecast-stale',
  'ledger-stale',
  'settings-categories-stale',
  'today-stale',
];
const SLIDE_MS = 250;

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const card = () => document.querySelector('[data-guide-card]');

let swapped = false; // set once a card swap happened: the first ring is drawn without motion

function clearRing() {
  for (const el of document.querySelectorAll('.rd-guide-target')) {
    el.classList.remove(...RING, FILLED);
  }
}

// An overlay tour card moves into the open dialog (a modal makes everything outside it inert) and is a
// manual popover: the top layer puts it above the dialog's own content. It goes with the dialog.
function showOverlayCard() {
  // not the adopted step card (also a popover while its dialog is open, #780)
  const aside = document.querySelector('.rd-guide-card[popover]:not([data-guide-adopted])');
  const wrap = aside?.closest('[data-guide-card]');
  const dialog = document.querySelector('dialog[open]');
  if (!aside) return;
  // its dialog closed before the card arrived or settled: the tour ended with it, the step card comes back (#766)
  if (!dialog) return dropDialogCards();
  for (const old of document.querySelectorAll('[data-guide-card]')) if (old !== wrap) old.remove();
  stepWrap = null; // the overlay tour takes the step card's place; closing it refetches the step card (#766)
  if (wrap.parentNode !== dialog) dialog.append(wrap);
  if (!aside.matches(':popover-open')) aside.showPopover();
}

// The step card while its step's dialog is open (#780, spec guide-rework D4): a modal makes everything outside it inert
// and its backdrop dims the page, so the card moves into the dialog. From 1200 px it is a manual popover (top layer,
// left of the dialog); below, it is the in-flow strip at the top of the dialog, the pill is not used. It goes home
// when the dialog closes (the wrap is kept: a dialog removed from the DOM takes its children with it).
const WIDE = window.matchMedia('(min-width: 75rem)');
let stepWrap = null;

function adoptStepCard() {
  const dialog = document.querySelector('dialog[open]');
  const wraps = [...document.querySelectorAll('[data-guide-card]')];
  // an overlay tour card is already a popover of its own: it is not adopted, and it replaces the step card
  if (!dialog || wraps.some((w) => w.querySelector('.rd-guide-card[popover]:not([data-guide-adopted])'))) return;
  // the newest card (not yet adopted) wins; a stale adopted one goes
  const wrap = wraps.find((w) => !w.querySelector('[data-guide-adopted]')) ?? wraps[0];
  const aside = wrap?.querySelector('.rd-guide-card');
  if (!aside) return;
  for (const old of wraps) if (old !== wrap) old.remove();
  stepWrap = wrap;
  if (wrap.parentNode !== dialog) dialog.prepend(wrap);
  aside.dataset.guideAdopted = '';
  if (WIDE.matches) {
    aside.classList.remove('rd-guide-card--static');
    aside.setAttribute('popover', 'manual');
    if (!aside.matches(':popover-open')) aside.showPopover();
  } else {
    if (aside.matches(':popover-open')) aside.hidePopover();
    aside.removeAttribute('popover');
    aside.classList.add('rd-guide-card--static');
  }
}

function releaseStepCard() {
  const wrap = stepWrap;
  stepWrap = null;
  const aside = wrap?.querySelector('.rd-guide-card');
  if (!wrap || !aside || !('guideAdopted' in aside.dataset)) return;
  if (aside.matches(':popover-open')) aside.hidePopover();
  aside.removeAttribute('popover');
  aside.classList.remove('rd-guide-card--static');
  delete aside.dataset.guideAdopted;
  const root = document.getElementById('guide-root');
  if (root && !root.querySelector('[data-guide-card]')) root.append(wrap);
  else wrap.remove();
}

WIDE.addEventListener('change', adoptStepCard);

function drawRing() {
  clearRing();
  // while a dialog is open the card may name another control to ring (the kind tab to pick)
  const open = document.querySelector('dialog[open]') !== null;
  const key = (open && card()?.dataset.guideDialogRing) || card()?.dataset.guideRing;
  if (!key) return;
  // the first match that is drawn: the header button is hidden on a phone, where the tab bar's + stands in
  const target = [...document.querySelectorAll(`[data-guide-target="${CSS.escape(key)}"]`)].find(
    (el) => el.getClientRects().length > 0,
  );
  if (!target) return;
  target.classList.add(...RING);
  if (target.classList.contains('rd-btn--primary')) target.classList.add(FILLED);
  // nearest, never centred: the CSS scroll-margin keeps the control above the fixed card; instant on load
  target.scrollIntoView({ block: 'nearest', behavior: swapped && !reduced() ? 'smooth' : 'auto' });
  keepClear(key, target);
}

// A region the card must not cover (the Starter controls under the theme switch) stops above the card when the ringed
// control stays on screen with it; where both cannot fit (the phone sheet) the ringed control wins.
function keepClear(key, target) {
  const region = document.querySelector(`[data-guide-keep-clear="${CSS.escape(key)}"]`);
  if (!region || region.closest('dialog')) return;
  region.scrollIntoView({ block: 'nearest', behavior: 'auto' });
  // the ringed control wins: it stays at or below its scroll-margin (the ring is drawn outside the box); whole pixels,
  // as WebKit rounds the scroll offset
  const margin = Math.ceil(Number.parseFloat(getComputedStyle(target).scrollMarginTop) || 0);
  if (target.getBoundingClientRect().top < margin) target.scrollIntoView({ block: 'nearest', behavior: 'auto' });
  const top = target.getBoundingClientRect().top;
  if (top < margin) window.scrollBy(0, Math.floor(top - margin));
}

let dialogOpen = false;
let saved = false;

function slide(aside, before) {
  if (!aside || !before || reduced() || !aside.animate) return;
  const dx = before.left - aside.getBoundingClientRect().left;
  if (Math.abs(dx) < 1) return;
  aside.animate(
    [{ transform: `translateX(${dx}px)` }, { transform: 'translateX(0)' }],
    { duration: SLIDE_MS, easing: 'ease-in-out' },
  );
}

// An overlay tour had replaced the step card in #guide-root: dropping it brings the step card back (#766).
// Its card may not be in the dialog yet: htmx swaps it into #guide-root and fires htmx:load (which moves it) only after
// the 20 ms settle, so a dialog closed in between (Esc) leaves it there; it is dropped wherever it is.
function dropDialogCards() {
  const gone = document.querySelectorAll('dialog [data-guide-card], [data-guide-card]:has(.rd-guide-card[popover])');
  for (const overlay of gone) overlay.remove();
  if (gone.length) refetch();
}

function syncDialog() {
  const open = document.querySelector('dialog[open]') !== null;
  if (open === dialogOpen) return;
  dialogOpen = open;
  const aside = card()?.querySelector('.rd-guide-card');
  const before = aside?.getBoundingClientRect();
  if (open) {
    saved = false;
    for (const line of card()?.querySelectorAll('[data-guide-cancelled], [data-guide-failed]') ?? []) {
      line.hidden = true; // a reopened dialog starts clean
    }
    document.body.dataset.guideDialog = 'open';
    adoptStepCard();
    drawRing();
  } else {
    delete document.body.dataset.guideDialog;
    releaseStepCard();
    dropDialogCards(); // an overlay tour ends with its dialog
    drawRing();
    if (!saved) {
      const note = card()?.querySelector('[data-guide-cancelled]');
      if (note) note.hidden = false;
      // the dialog reset the scroll and the cancelled line moved the card: bring the ringed control back above it
      // (two frames: the reserve is re-measured after the layout change)
      requestAnimationFrame(() =>
        requestAnimationFrame(() =>
          document.querySelector('.rd-guide-target')?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' }),
        ),
      );
    }
  }
  slide(aside, before);
}

// A write may tick the step: the host refetches on guide-changed and starter-changed (base.html); the
// page's stale events are heard here, so the shell has no second listener per event (ADR-0143).
let refetching = 0;
function refetch() {
  clearTimeout(refetching);
  refetching = setTimeout(
    () => window.htmx?.ajax('GET', '/guide/card', { target: '#guide-root', swap: 'innerHTML' }),
    0,
  );
}

for (const name of SAVED) {
  document.addEventListener(name, () => {
    saved = true;
    if (name !== 'guide-changed') refetch();
  });
}

// `got it` on an overlay tour answers with the step card (or nothing): it lands in the dialog, so move it home
document.addEventListener('htmx:afterRequest', (event) => {
  if (event.detail.pathInfo?.requestPath?.startsWith('/guide/tour/seen')) {
    queueMicrotask(dropDialogCards);
    measure();
  }
});

// a save the server failed (5xx) leaves the step open: say so on the card while the dialog is up
// (app-toast.js clears isError for HTTP errors, so htmx:responseError never fires: read afterRequest)
document.addEventListener('htmx:afterRequest', (event) => {
  const { xhr, elt } = event.detail;
  if (!xhr || xhr.status < 500 || !elt.closest?.('dialog[open]')) return;
  const line = card()?.querySelector('[data-guide-failed]');
  if (line) line.hidden = false;
});

new MutationObserver(syncDialog).observe(document.body, {
  subtree: true,
  childList: true,
  attributes: true,
  attributeFilter: ['open'],
});

const RESERVE = '--guide-card-reserve';
const reserve = new CSSStyleSheet(); // constructed sheet: CSP-safe, no inline style attribute
const sizes = new ResizeObserver(() => measure());
let watched = null;

// :root gets the card's measured height (a constructed stylesheet) so the page ends above the fixed card
function measure() {
  const aside = card()?.querySelector('.rd-guide-card');
  if (aside !== watched) {
    if (watched) sizes.unobserve(watched);
    watched = aside ?? null;
    if (watched) sizes.observe(watched);
  }
  const others = document.adoptedStyleSheets.filter((s) => s !== reserve);
  if (aside) {
    reserve.replaceSync(`:root { ${RESERVE}: ${aside.offsetHeight}px; }`);
    document.adoptedStyleSheets = [...others, reserve];
  } else {
    document.adoptedStyleSheets = others;
  }
}

document.addEventListener('htmx:load', (event) => {
  if (event.target.matches?.('[data-guide-card]') || event.target.querySelector?.('[data-guide-card]')) {
    drawRing();
    showOverlayCard();
    adoptStepCard();
  }
  measure();
});
// a card removed by an empty swap fires no htmx:load of its own
document.addEventListener('htmx:afterSwap', () => {
  swapped = true;
  queueMicrotask(measure);
});
showOverlayCard(); // this module loads on the first card seen: its htmx:load has already fired
measure();
drawRing();
syncDialog();
// the overlay tour card's `close`: hides the card, remembers nothing (board: data-guide-dismiss)
document.addEventListener('click', (event) => {
  const close = event.target.closest?.('[data-guide-close]');
  if (!close) return;
  const wrap = close.closest('[data-guide-card]');
  const overlay = Boolean(wrap?.querySelector('.rd-guide-card[popover]'));
  wrap?.remove();
  if (overlay) refetch(); // the overlay tour had replaced the step card: restore it, empty when no guide runs (#766)
  measure();
});
