/*
 * Guide card client (ADR-0192, docs/design/guide), lazy-loaded while a card shows. Rings the control the card names
 * (data-guide-ring); keeps the card above an open dialog (data-guide-dialog) and says "nothing was saved" when a
 * dialog closes with no save. Card actions are plain HTMX forms (fragments/guide/card.html).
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

// An overlay tour card moves into the open dialog as a manual popover (top layer). It goes with the dialog.
function showOverlayCard() {
  const aside = document.querySelector('.rd-guide-card[popover]:not([data-guide-adopted])');
  const wrap = aside?.closest('[data-guide-card]');
  const dialog = document.querySelector('dialog[open]');
  if (!aside) return;
  // its dialog closed before the card arrived or settled: the tour ended with it, the step card comes back (#766)
  if (!dialog) return dropDialogCards();
  if (wrap.parentNode !== dialog) dialog.append(wrap);
  if (!aside.matches(':popover-open')) aside.showPopover();
}

// #780: the open dialog's step card moves into it as a popover (a modal would dim the page); a tour card replaces it.
let stepWrap = null;
let peek = null; // below 1200 px: the one-row peek's replaced state
const OVERLAY = '.rd-guide-card[popover]:not([data-guide-adopted])';

function adoptStepCard() {
  const dialog = document.querySelector('dialog[open]');
  const wraps = [...document.querySelectorAll('[data-guide-card]')];
  if (!dialog || !wraps.length) return;
  const tour = wraps.find((w) => w.querySelector(OVERLAY));
  const wrap = tour ?? wraps.find((w) => !w.querySelector('[data-guide-adopted]')) ?? wraps[0];
  for (const old of wraps) if (old !== wrap) old.remove();
  if (tour) return (stepWrap = null);
  const aside = wrap.querySelector('.rd-guide-card');
  stepWrap = wrap;
  if (wrap.parentNode !== dialog) dialog.prepend(wrap);
  aside.dataset.guideAdopted = '';
  aside.setAttribute('popover', 'manual');
  if (aside.matches(':popover-open')) return;
  if (window.matchMedia('(width < 75rem)').matches) {
    peek = [aside.dataset.guidePeek];
    aside.dataset.guidePeek = 'closed';
  }
  aside.showPopover();
  for (const a of aside.getAnimations()) a.finish(); // no replayed entry fade
}

// a tap on the docked peek opens or collapses it
document.addEventListener('click', (event) => {
  const aside = event.target.closest?.('[data-guide-adopted]');
  if (!aside?.dataset.guidePeek || event.target.closest('a, button, form, input')) return;
  aside.dataset.guidePeek = aside.dataset.guidePeek === 'open' ? 'closed' : 'open';
});

function releaseStepCard() {
  const wrap = stepWrap;
  stepWrap = null;
  const aside = wrap?.querySelector('[data-guide-adopted]');
  if (!aside) return;
  if (aside.matches(':popover-open')) aside.hidePopover();
  aside.removeAttribute('popover');
  delete aside.dataset.guideAdopted;
  if (peek?.[0]) aside.dataset.guidePeek = peek[0];
  else if (peek) delete aside.dataset.guidePeek;
  peek = null;
  const root = document.getElementById('guide-root');
  if (root && !root.querySelector('[data-guide-card]')) root.append(wrap);
  else wrap.remove();
}

function drawRing() {
  clearRing();
  // while a dialog is open the card may name another control to ring (the kind tab to pick)
  const open = document.querySelector('dialog[open]') !== null;
  const key = (open && card()?.dataset.guideDialogRing) || card()?.dataset.guideRing;
  if (!key) return;
  // the first match drawn (the tab bar's + on a phone)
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
function dropDialogCards() {
  const gone = document.querySelectorAll('dialog [data-guide-card], [data-guide-card]:has(.rd-guide-card[popover])');
  for (const overlay of gone) overlay.remove();
  if (gone.length) refetch();
}

function syncDialog() {
  const open = document.querySelector('dialog[open]') !== null;
  if (open) adoptStepCard();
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
          requestAnimationFrame(() =>
        requestAnimationFrame(() =>
          document.querySelector('.rd-guide-target')?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' }),
        ),
      );
    }
  }
  if (!open) slide(aside, before);
}

// A write may tick the step: the page's stale events are heard here (ADR-0143); the host refetches on guide-changed.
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
// (htmx:responseError never fires there: read afterRequest)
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
    reserve.replaceSync(
      `:root { ${RESERVE}: ${aside.offsetHeight}px; } @media (width < 75rem) { dialog:has([data-guide-adopted]) { padding-block-end: calc(var(${RESERVE}) + 3rem); } dialog:has([data-guide-adopted]) button[type=submit] { scroll-margin-block-end: calc(var(${RESERVE}) + 1rem); } }`,
    );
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
