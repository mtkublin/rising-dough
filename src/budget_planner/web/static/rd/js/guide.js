/* Guide card client (ADR-0192). */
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

const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const card = () => document.querySelector('[data-guide-card]');

let swapped = false;

function clearRing() {
  for (const el of document.querySelectorAll('.rd-guide-target')) el.classList.remove(...RING, FILLED);
}

function showOverlayCard() {
  const aside = document.querySelector('.rd-guide-card[popover]:not([data-guide-adopted])');
  const wrap = aside?.closest('[data-guide-card]');
  const dialog = document.querySelector('dialog[open]');
  if (!aside) return;
  if (!dialog) return dropDialogCards();
  if (wrap.parentNode !== dialog) dialog.append(wrap);
  if (!aside.matches(':popover-open')) aside.showPopover();
}

let stepWrap = null, peek = null;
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
  if (matchMedia('(width < 75rem)').matches) {
    peek = aside.dataset.guidePeek ?? '';
    aside.dataset.guidePeek = 'closed';
  }
  aside.showPopover();
  for (const a of aside.getAnimations()) a.finish();
}

document.addEventListener('click', (event) => {
  const aside = event.target.closest?.('[data-guide-adopted]');
  const btn = event.target.closest?.('[data-guide-peek-toggle]');
  if (!aside?.dataset.guidePeek || (!btn && event.target.closest('a, button, form, input'))) return;
  if (btn) event.stopPropagation();
  const open = aside.dataset.guidePeek !== 'open';
  aside.dataset.guidePeek = open ? 'open' : 'closed';
  aside.querySelector('[data-guide-peek-toggle]').setAttribute('aria-expanded', String(open));
}, true);

function releaseStepCard() {
  const wrap = stepWrap;
  stepWrap = null;
  const aside = wrap?.querySelector('[data-guide-adopted]');
  if (!aside) return;
  if (aside.matches(':popover-open')) aside.hidePopover();
  aside.removeAttribute('popover');
  delete aside.dataset.guideAdopted;
  if (peek) aside.dataset.guidePeek = peek;
  else if (peek !== null) delete aside.dataset.guidePeek;
  peek = null;
  const root = document.getElementById('guide-root');
  if (root && !root.querySelector('[data-guide-card]')) root.append(wrap);
  else wrap.remove();
}

function drawRing() {
  clearRing();
  const open = !!document.querySelector('dialog[open]');
  const keys = (open && card()?.dataset.guideDialogRing) || card()?.dataset.guideRing;
  for (const key of (keys || '').split(' ').filter(Boolean)) ringOne(key);
}

function ringOne(key) {
  const target = [...document.querySelectorAll(`[data-guide-target="${CSS.escape(key)}"]`)].find(
    (el) => el.getClientRects().length > 0,
  );
  if (!target) return;
  target.classList.add(...RING);
  if (target.classList.contains('rd-btn--primary')) target.classList.add(FILLED);
  target.scrollIntoView({ block: 'nearest', behavior: swapped && !reduced() ? 'smooth' : 'auto' });
  keepClear(key, target);
}

function keepClear(key, target) {
  const region = document.querySelector(`[data-guide-keep-clear="${CSS.escape(key)}"]`);
  if (!region || region.closest('dialog')) return;
  region.scrollIntoView({ block: 'nearest', behavior: 'auto' });
  const margin = Math.ceil(Number.parseFloat(getComputedStyle(target).scrollMarginTop) || 0);
  if (target.getBoundingClientRect().top < margin) target.scrollIntoView({ block: 'nearest', behavior: 'auto' });
  const top = target.getBoundingClientRect().top;
  if (top < margin) window.scrollBy(0, Math.floor(top - margin));
}

let dialogOpen = false, saved = false;

function slide(aside, before) {
  if (!aside || !before || reduced() || !aside.animate) return;
  const dx = before.left - aside.getBoundingClientRect().left;
  if (Math.abs(dx) < 1) return;
  aside.animate(
    [{ transform: `translateX(${dx}px)` }, { transform: 'translateX(0)' }],
    { duration: 250, easing: 'ease-in-out' },
  );
}

function dropDialogCards() {
  const gone = document.querySelectorAll('dialog [data-guide-card], [data-guide-card]:has(.rd-guide-card[popover])');
  for (const overlay of gone) overlay.remove();
  if (gone.length) refetch();
}

function syncDialog() {
  const open = !!document.querySelector('dialog[open]');
  if (open) adoptStepCard();
  if (open === dialogOpen) return;
  dialogOpen = open;
  const aside = card()?.querySelector('.rd-guide-card');
  const before = aside?.getBoundingClientRect();
  if (open) {
    saved = false;
    for (const line of card()?.querySelectorAll('[data-guide-cancelled], [data-guide-failed]') ?? []) line.hidden = true;
    document.body.dataset.guideDialog = 'open';
    drawRing();
  } else {
    delete document.body.dataset.guideDialog;
    releaseStepCard();
    dropDialogCards();
    drawRing();
    if (!saved) {
      const note = card()?.querySelector('[data-guide-cancelled]');
      if (note) note.hidden = false;
      requestAnimationFrame(() =>
        requestAnimationFrame(() =>
          document.querySelector('.rd-guide-target')?.scrollIntoView({ block: 'nearest', behavior: reduced() ? 'auto' : 'smooth' }),
        ),
      );
    }
  }
  if (!open) slide(aside, before);
}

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

document.addEventListener('htmx:afterRequest', (event) => {
  if (event.detail.pathInfo?.requestPath?.startsWith('/guide/tour/seen')) {
    if (event.detail.xhr?.status > 0 && event.detail.xhr.status < 400) queueMicrotask(dropDialogCards);
    measure();
  }
});

document.addEventListener('htmx:afterRequest', (event) => {
  const { xhr, elt } = event.detail;
  if (!xhr) return;
  const offerFailed = xhr.status >= 400 && elt.closest?.('.rd-guide-card__offer');
  if (!offerFailed && (xhr.status < 500 || !elt.closest?.('dialog[open]'))) return;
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
const reserve = new CSSStyleSheet();
const sizes = new ResizeObserver(() => measure());
let watched = null;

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

// Focus: the title takes it when pending (pill, tour row) or lost; input clears the key.
const PENDING = 'guide-focus-card';
for (const type of ['keydown', 'pointerdown']) {
  document.addEventListener(type, () => sessionStorage.removeItem(PENDING));
}
// #763: Esc pauses, closes or removes.
document.addEventListener('keydown', (e) => {
  const w = e.target.closest?.('[data-guide-card]');
  const r = w?.querySelector('[data-guide-pause], [data-guide-close]');
  if (e.key !== 'Escape' || !w || e.target.closest('dialog')) return;
  r ? r.click() : w.remove();
  if (!r?.matches('[data-guide-pause]')) document.querySelector('[data-js="help-menu"]')?.focus();
});

function focusCard() {
  const c = card();
  if (!c || !(sessionStorage.getItem(PENDING) || (c.querySelector('[data-guide-pause]') && document.activeElement === document.body))) return;
  const a = c.querySelector('.rd-guide-card'), t = c.querySelector('[data-guide-peek-toggle]');
  c.querySelector('#guide-card-title')?.focus();
  if (t && a.querySelector('[data-guide-slot]') && matchMedia('(width < 48rem)').matches) a.dataset.guidePeek ? t.focus() : new MutationObserver((_, o) => (o.disconnect(), t.focus())).observe(a, { attributes: true, attributeFilter: ['data-guide-peek'] });
}

document.addEventListener('htmx:load', (event) => {
  if (event.target.matches?.('[data-guide-card]') || event.target.querySelector?.('[data-guide-card]')) {
    focusCard();
    drawRing();
    showOverlayCard();
    adoptStepCard();
  }
  measure();
});
document.addEventListener('htmx:afterSwap', () => {
  swapped = true;
  queueMicrotask(measure);
});
showOverlayCard();
measure();
drawRing();
syncDialog();
focusCard();
document.addEventListener('click', (event) => {
  const close = event.target.closest?.('[data-guide-close]');
  if (!close) return;
  const wrap = close.closest('[data-guide-card]');
  const overlay = !!wrap?.querySelector('.rd-guide-card[popover]');
  wrap?.remove();
  if (overlay) refetch();
  measure();
});
