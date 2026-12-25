/*
 * Guide spotlight (ADR-0192, docs/design/guide; #776 spec guide-rework D1/D2): the page dims, the slots the card's numbered
 * lines name stay lit through one aria-hidden svg mask (no inline style: CSP); points whose holes would overlap show one at a time (#783). Hover or focus on a line rings its slot; a click
 * elsewhere clears the dim. The card takes the first corner (br, bl, tr, tl) clear of the holes and the ringed control and the
 * page scrolls the least that puts the active hole --guide-clear from the card; it re-places at scroll end only. Phone: a peek;
 * short screens: a rail. Overlay tours scroll the slot into view (scroll-margin in guide.css). Reduced motion: no smooth scroll.
 */
const NS = 'http://www.w3.org/2000/svg';
const PAD = 12;
const RADIUS = 18;
const LINES = '[data-guide-card] .rd-guide-pins li';
const SLOTS = '[data-guide-pin]';

let svg = null;
let hovered = null;
let step = null;
let off = false;
let frame = 0;
let active = null;
let settleNext = false;
let scrolling = false;
let points = [];
const CORNERS = ['br', 'bl', 'tr', 'tl'];
const clear = () => parseFloat(getComputedStyle(document.body).getPropertyValue('--guide-clear')) || 0;

const make = (tag, attrs) => {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};
const number = (el) => Number(el.querySelector('.rd-guide-pin')?.textContent);
const lines = () => [...document.querySelectorAll(LINES)].filter(number);
const overlay = () => document.querySelector('[data-guide-card] [data-guide-step^="overlay_"]') !== null;
const inScope = (el) => (overlay() ? el.closest('dialog[open]') !== null : el.closest('dialog') === null);
const slotsOf = (n) => [...document.querySelectorAll(`[data-guide-pin="${n}"]`)].filter(inScope);

function box(n) {
  const rects = slotsOf(n)
    .map((el) => el.getBoundingClientRect())
    .filter((r) => r.width > 0 && r.height > 0);
  if (!rects.length) return null;
  const left = Math.min(...rects.map((r) => r.left));
  const top = Math.min(...rects.map((r) => r.top));
  const right = Math.max(...rects.map((r) => r.right));
  const bottom = Math.max(...rects.map((r) => r.bottom));
  return {
    x: Math.round(left - PAD),
    y: Math.round(top - PAD),
    width: Math.round(right - left + 2 * PAD),
    height: Math.round(bottom - top + 2 * PAD),
    rx: RADIUS,
  };
}

function mark(lit) {
  const listed = new Set(lit);
  for (const el of document.querySelectorAll(SLOTS)) el.toggleAttribute('data-guide-pin-on', listed.has(Number(el.dataset.guidePin)));
  for (const li of lines()) li.classList.toggle('rd-guide-pins__on', number(li) === hovered);
  for (const el of [...document.querySelectorAll(SLOTS)].filter(inScope)) {
    el.querySelector(':scope > .rd-guide-pin')?.classList.toggle('rd-guide-pin--on', Number(el.dataset.guidePin) === hovered);
  }
}

const asideOf = () => document.querySelector('[data-guide-card] .rd-guide-card:not([popover], .rd-guide-card--static)');
const phone = () => matchMedia('(width < 48rem)').matches;
const short = () => matchMedia('(height < 31.25rem)').matches;
const behavior = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth');
const rectOf = (b) => ({ left: b.x, top: b.y, right: b.x + b.width, bottom: b.y + b.height });
const hits = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const activeN = (nums) => (nums.includes(active) ? active : Math.min(...nums));
// points whose holes would overlap show one at a time: the active one, then each that clears those already shown (D3)
function lit(rects) {
  const first = activeN(rects.map((s) => s.n));
  const shown = [];
  for (const s of [...rects].sort((a, b) => (b.n === first) - (a.n === first))) {
    if (!shown.some((o) => hits(rectOf(o.rect), rectOf(s.rect)))) shown.push(s);
  }
  return rects.filter((s) => shown.includes(s));
}

// the least page scroll that puts the active hole in the band the card leaves free (above a bottom card, below a top one,
// anywhere beside it), --guide-clear from the card, the viewport edge and the phone tab bar
function settle(aside, hole) {
  const card = aside.getBoundingClientRect();
  const gap = clear();
  const beside = short() || hole.right <= card.left || card.right <= hole.left;
  const above = !beside && !(aside.dataset.guideAt ?? '').startsWith('t');
  const lo = gap + (beside || above ? 0 : card.bottom);
  const bar = document.querySelector('.rd-tabbar');
  const hi = Math.min(above ? card.top : innerHeight, bar?.getClientRects().length ? bar.getBoundingClientRect().top : innerHeight) - gap;
  let dy = 0;
  if (hole.top < lo) dy = hole.top - lo;
  else if (hole.bottom > hi) dy = Math.min(hole.bottom - hi, hole.top - lo);
  dy = (dy < 0 ? Math.ceil : Math.floor)(dy);
  if (dy) scrollBy({ top: dy, behavior: behavior() });
}

function place(rects, shown) {
  const aside = asideOf();
  if (!aside || !rects.length) return;
  const nums = rects.map((s) => s.n);
  const act = activeN(nums);
  for (const li of lines()) li.setAttribute('aria-current', String(number(li) === act));
  points = nums;
  const at = nums.indexOf(act);
  const count = aside.querySelector('[data-guide-point-count]');
  if (count && count.textContent !== `${at + 1} of ${nums.length}`) count.textContent = `${at + 1} of ${nums.length}`;
  for (const btn of aside.querySelectorAll('[data-guide-point-by]')) {
    btn.disabled = btn.dataset.guidePointBy < 0 ? at <= 0 : at >= nums.length - 1;
  }
  const rail = short();
  if (phone() && !rail) aside.dataset.guidePeek ||= 'closed';
  delete aside.dataset.guideAt;
  const hole = rectOf(rects.find((s) => s.n === act).rect);
  const target = document.querySelector('.rd-guide-target')?.getBoundingClientRect();
  const asked = target ? [{ left: target.left - 8, top: target.top - 8, right: target.right + 8, bottom: target.bottom + 8 }] : [];
  if (!phone() && !rail) {
    const clearOf = (list) => CORNERS.find((c) => {
      aside.dataset.guideAt = c;
      const r = aside.getBoundingClientRect();
      return !list.some((h) => hits(r, h));
    });
    const all = shown.map((s) => rectOf(s.rect));
    aside.dataset.guideAt = clearOf([...all, ...asked]) ?? clearOf([hole, ...asked]) ?? 'br';
  }
  if (settleNext) settle(aside, hole);
  settleNext = false;
}

function remove() {
  for (const el of document.querySelectorAll(SLOTS)) el.removeAttribute('data-guide-pin-on'); // no lines, no badges
  svg?.remove();
  svg = null;
}

function draw() {
  frame = 0;
  if (!document.querySelector('[data-guide-card]')) return remove(); // no card on screen: nothing to measure
  const numbered = lines();
  const rects = numbered.map((li) => ({ n: number(li), rect: box(number(li)) })).filter((s) => s.rect);
  if (!rects.length) return remove();
  for (const li of numbered) li.tabIndex = 0; // reachable by keyboard; focus rings the slot
  const width = document.documentElement.clientWidth;
  const height = document.documentElement.clientHeight;
  if (svg && !svg.isConnected) svg = null; // its dialog closed
  if (!svg) {
    svg = make('svg', { class: 'rd-guide-spotlight', 'aria-hidden': 'true', focusable: 'false', 'data-testid': 'guide-spotlight' });
  }
  const host = (overlay() && document.querySelector('dialog[open]')) || document.body;
  if (svg.parentNode !== host) host.append(svg); // an overlay tour draws inside its dialog: the top layer
  svg.dataset.state = off ? 'off' : 'on';
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  const shown = lit(rects);
  const mask = make('mask', { id: 'guide-spotlight-mask' });
  mask.append(make('rect', { width, height, fill: 'white' }));
  for (const { rect } of shown) mask.append(make('rect', { ...rect, fill: 'black' }));
  const defs = make('defs', {});
  defs.append(mask);
  const parts = [defs, make('rect', { class: 'rd-guide-spotlight__dim', width, height, mask: 'url(#guide-spotlight-mask)' })];
  for (const { n, rect } of shown) {
    if (hovered !== null && n !== hovered) parts.push(make('rect', { class: 'rd-guide-spotlight__veil', 'data-testid': `guide-veil-${n}`, ...rect }));
    parts.push(make('rect', { class: `rd-guide-spotlight__hole${n === hovered ? ' rd-guide-spotlight__hole--on' : ''}`, 'data-testid': `guide-hole-${n}`, 'data-ring': n === hovered ? 'on' : 'off', ...rect }));
  }
  svg.replaceChildren(...parts);
  mark(shown.map((s) => s.n));
  if (!scrolling) place(rects, shown); // the card re-places at scroll end only (D1)
}

const redraw = () => {
  if (!frame) frame = requestAnimationFrame(draw);
};

// a new step brings the fade back; a swap of the same step keeps a cleared fade
function sync() {
  const next = document.querySelector('[data-guide-card] [data-guide-step]')?.dataset.guideStep ?? null;
  if (next !== step) {
    step = next;
    off = false;
    hovered = null;
    active = null;
    settleNext = true;
  }
  redraw();
}

function light(n) {
  if (hovered === n) return;
  hovered = n;
  off = false;
  draw();
}

const lineOf = (event) => event.target.closest?.(LINES);
const slotOf = (event) => event.target.closest?.(SLOTS);

document.addEventListener('mouseover', (event) => {
  const li = lineOf(event);
  const slot = slotOf(event);
  if (li && number(li)) light(number(li));
  else if (slot && !event.target.closest('[data-guide-card]')) light(Number(slot.dataset.guidePin));
});
document.addEventListener('mouseout', (event) => {
  if ((lineOf(event) || slotOf(event)) && !(event.relatedTarget?.closest?.(`${LINES}, ${SLOTS}`))) light(null);
});
// a focused or tapped line makes its point active and re-places; an overlay tour's card is in the top layer, so its slot
// scrolls into the area the card leaves clear (scroll-margin), a frame late so WebKit's own focus scroll comes first (#357)
function reveal(n) {
  active = n;
  settleNext = true;
  redraw();
  if (overlay()) requestAnimationFrame(() => slotsOf(n).find((el) => el.getBoundingClientRect().width)?.scrollIntoView({ block: 'nearest', behavior: behavior() }));
}
document.addEventListener('focusin', (event) => {
  const li = lineOf(event);
  if (li && number(li)) {
    light(number(li));
    reveal(number(li));
  }
});
document.addEventListener('focusout', (event) => {
  if (lineOf(event)) light(null);
});
document.addEventListener('click', (event) => {
  const li = lineOf(event);
  if (li && number(li)) {
    reveal(number(li));
    return;
  }
  if (event.target.closest?.(`[data-guide-card], ${SLOTS}`) || off || !svg) return;
  off = true;
  svg.dataset.state = 'off';
});

document.addEventListener('click', (event) => {
  const by = event.target.closest?.('[data-guide-point-by]');
  if (by && points.length) {
    const at = points.indexOf(activeN(points));
    const next = points[Math.min(points.length - 1, Math.max(0, at + Number(by.dataset.guidePointBy)))];
    reveal(next);
    return;
  }
  const btn = event.target.closest?.('[data-guide-peek-toggle]');
  if (!btn) return;
  const aside = btn.closest('.rd-guide-card');
  const open = aside.dataset.guidePeek !== 'open';
  aside.dataset.guidePeek = open ? 'open' : 'closed';
  btn.setAttribute('aria-expanded', String(open));
  btn.setAttribute('aria-label', open ? 'Show one point' : 'Show all points');
  settleNext = true;
  redraw();
});
window.addEventListener('resize', () => {
  settleNext = true;
  redraw();
});
// the corner holds while the page scrolls; scrollend (or 150 ms of quiet where it is missing) re-places it
let scrollTimer = 0;
function scrollEnd() {
  clearTimeout(scrollTimer);
  if (!scrolling) return;
  scrolling = false;
  redraw();
}
window.addEventListener('scroll', () => {
  scrolling = true;
  clearTimeout(scrollTimer);
  scrollTimer = setTimeout(scrollEnd, 150);
  redraw();
}, { capture: true, passive: true });
window.addEventListener('scrollend', scrollEnd, { capture: true, passive: true });
// card swaps land in #guide-root or an overlay's dialog: watch the body, ignore our own svg
const own = (m) => svg && (svg === m.target || svg.contains(m.target) || [...m.addedNodes, ...m.removedNodes].every((n) => n === svg));
new MutationObserver((records) => {
  if (records.some((m) => !own(m))) sync();
}).observe(document.body, { childList: true, subtree: true });
document.addEventListener('htmx:afterSwap', () => queueMicrotask(sync));
document.fonts?.ready.then(redraw);
sync();
