/*
 * Guide card client (T-UG13, ADR-0192, docs/design/guide). Loaded through lazy.js while a card shows.
 * - Ring: the control marked data-guide-target="<key>" that the card names (data-guide-ring) gets
 *   rd-guide-target + rd-guide-ring (--filled on a filled button) and is scrolled to the middle of
 *   the view (smooth unless reduced motion). Redrawn after every card swap; never travels.
 * - Dialog: while a <dialog> is open the body carries data-guide-dialog="open" (CSS moves the card left
 *   from 1200 px, a pill takes its place below); the card slides 250 ms, a jump under reduced motion.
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

function clearRing() {
  for (const el of document.querySelectorAll('.rd-guide-target')) {
    el.classList.remove(...RING, FILLED);
  }
}

function drawRing() {
  clearRing();
  const key = card()?.dataset.guideRing;
  if (!key) return;
  const target = document.querySelector(`[data-guide-target="${CSS.escape(key)}"]`);
  if (!target) return;
  target.classList.add(...RING);
  if (target.classList.contains('rd-btn--primary')) target.classList.add(FILLED);
  target.scrollIntoView({ block: 'center', behavior: reduced() ? 'auto' : 'smooth' });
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

function syncDialog() {
  const open = document.querySelector('dialog[open]') !== null;
  if (open === dialogOpen) return;
  dialogOpen = open;
  const aside = card()?.querySelector('.rd-guide-card');
  const before = aside?.getBoundingClientRect();
  if (open) {
    saved = false;
    document.body.dataset.guideDialog = 'open';
  } else {
    delete document.body.dataset.guideDialog;
    if (!saved) {
      const note = card()?.querySelector('[data-guide-cancelled]');
      if (note) note.hidden = false;
    }
  }
  slide(aside, before);
}

for (const name of SAVED) document.addEventListener(name, () => (saved = true));

new MutationObserver(syncDialog).observe(document.body, {
  subtree: true,
  childList: true,
  attributes: true,
  attributeFilter: ['open'],
});

const RESERVE = '--guide-card-reserve';
const sizes = new ResizeObserver(() => measure());
let watched = null;

// body gets the card's measured height (CSSOM, CSP-safe) so the page ends above the fixed card
function measure() {
  const aside = card()?.querySelector('.rd-guide-card');
  if (aside !== watched) {
    if (watched) sizes.unobserve(watched);
    watched = aside ?? null;
    if (watched) sizes.observe(watched);
  }
  if (aside) document.body.style.setProperty(RESERVE, `${aside.offsetHeight}px`);
  else document.body.style.removeProperty(RESERVE);
}

document.addEventListener('htmx:load', (event) => {
  if (event.target.matches?.('[data-guide-card]') || event.target.querySelector?.('[data-guide-card]')) {
    drawRing();
  }
  measure();
});
// a card removed by an empty swap fires no htmx:load of its own
document.addEventListener('htmx:afterSwap', () => queueMicrotask(measure));
drawRing();
measure();
syncDialog();
