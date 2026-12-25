/*
 * Guide spotlight (T-UG14, ADR-0192, docs/design/guide): on a tour step the page fades to --ground at --guide-dim and the slots the
 * card's numbered lines name ([data-guide-pin="n"]) stay lit. Loaded through lazy.js while a card with numbered lines shows.
 * - One fixed, aria-hidden svg (pointer-events none, never takes focus): a mask cuts one rounded hole per slot (12 px pad, 18 px
 *   radius, whole pixels), redrawn on resize, scroll and after a swap. Geometry is svg attributes; no inline style anywhere (CSP).
 * - Hover or focus on card line n rings slot n (and its pin) and veils the others; hover on slot n lights line n.
 * - A click outside the slots and the card clears the fade for the step (data-state="off"; the pins stay); the next step restores it.
 * - Focus or a tap on a line scrolls its slot into the area the card leaves clear (scroll-margin in guide.css); hover never scrolls.
 * - Placement (#776, D1/D2): the card takes the first corner (br, bl, tr, tl) clear of the holes and the ringed control; with none
 *   clear it stays in br and the page scrolls the active hole --guide-clear (16 px) above it. Phone: a peek bar (collapsed to the
 *   active point; ⌃ expands); short screens: a rail. The active point is the pressed line or the ‹ › stepper's (default the
 *   first). The card re-places on open, resize, point change and scroll end; during a scroll its corner holds.
 * - The 160 ms fade (opacity only) is CSS and absent under prefers-reduced-motion. One listener per event, delegated on document.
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
let scrolling = false; // a scroll is under way: placement waits for its end
let points = []; // the numbers of the points drawn, in order (the stepper walks them)
const CORNERS = ['br', 'bl', 'tr', 'tl'];
const CLEAR = 16; // --guide-clear

const make = (tag, attrs) => {
  const node = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};
const number = (el) => Number(el.querySelector('.rd-guide-pin')?.textContent);
const lines = () => [...document.querySelectorAll(LINES)].filter(number);
// an overlay tour lights the slots of the open dialog; a page tour the page's own, never a dialog's (#599)
const overlay = () => document.querySelector('[data-guide-card] [data-guide-step^="overlay_"]') !== null;
const inScope = (el) => (overlay() ? el.closest('dialog[open]') !== null : el.closest('dialog') === null);
const slotsOf = (n) => [...document.querySelectorAll(`[data-guide-pin="${n}"]`)].filter(inScope);

// the box of the slot's element(s), padded and rounded to whole pixels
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

function mark() {
  const listed = new Set(lines().map(number));
  for (const el of document.querySelectorAll(SLOTS)) el.toggleAttribute('data-guide-pin-on', listed.has(Number(el.dataset.guidePin)));
  for (const li of lines()) li.classList.toggle('rd-guide-pins__on', number(li) === hovered);
  for (const el of [...document.querySelectorAll(SLOTS)].filter(inScope)) {
    el.querySelector(':scope > .rd-guide-pin')?.classList.toggle('rd-guide-pin--on', Number(el.dataset.guidePin) === hovered);
  }
}

const asideOf = () => document.querySelector('[data-guide-card] .rd-guide-card:not([popover], .rd-guide-card--static)');
const phone = () => matchMedia('(width < 48rem)').matches;
const short = () => matchMedia('(height < 31.25rem)').matches;
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches;
const rectOf = (b) => ({ left: b.x, top: b.y, right: b.x + b.width, bottom: b.y + b.height });
const hits = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const activeN = (nums) => (nums.includes(active) ? active : Math.min(...nums));

// the peek: collapsed to the active point on a phone; ⌃ (card.html, data-guide-peek-toggle) opens it (D2)
function peek(aside) {
  if (!aside.dataset.guidePeek) aside.dataset.guidePeek = 'closed';
}

// the page scrolls the active hole into the band the card leaves free, --guide-clear (16 px) from the card and the viewport
// edge: above a bottom card (phone peek, br, bl), below a top one (tr, tl), anywhere on screen beside the rail; the least
// scroll that gets it there, so the page header stays in view whenever the hole allows. A rail over a hole in a table that
// scrolls sideways scrolls that table instead.
function settle(aside, hole, el) {
  const { left, top, right, bottom } = aside.getBoundingClientRect();
  const card = { left, top, right, bottom };
  const beside = short() || !hits({ ...card, top: -Infinity, bottom: Infinity }, hole);
  const above = !beside && !(aside.dataset.guideAt ?? '').startsWith('t');
  const lo = CLEAR + (!beside && !above ? card.bottom : 0);
  const bar = document.querySelector('.rd-tabbar');
  const floor = bar?.getClientRects().length ? bar.getBoundingClientRect().top : innerHeight; // the phone tab bar
  const hi = Math.min(above ? card.top : innerHeight, floor) - CLEAR;
  let dy = 0;
  if (hole.top < lo) dy = hole.top - lo;
  else if (hole.bottom > hi) dy = Math.min(hole.bottom - hi, hole.top - lo);
  const by = (dy < 0 ? Math.ceil : Math.floor)(dy);
  if (by) scrollBy({ top: by, behavior: reduced() ? 'auto' : 'smooth' });
  const strip = short() && hits(card, { ...hole, top: -Infinity, bottom: Infinity }) ? scroller(el) : null;
  if (strip) strip.scrollBy({ left: Math.ceil(hole.right - (card.left - CLEAR)), behavior: reduced() ? 'auto' : 'smooth' });
}

const scroller = (el) => {
  for (let e = el?.parentElement; e && e !== document.body; e = e.parentElement) {
    if (e.scrollWidth > e.clientWidth && /auto|scroll/.test(getComputedStyle(e).overflowX)) return e;
  }
  return null;
};

function place(rects) {
  const aside = asideOf();
  if (!aside || !rects.length) return;
  const nums = rects.map((s) => s.n);
  const act = activeN(nums);
  for (const li of lines()) li.setAttribute('aria-current', String(number(li) === act));
  points = nums;
  const count = aside.querySelector('[data-guide-point-count]');
  const label = `${nums.indexOf(act) + 1} of ${nums.length}`;
  if (count && count.textContent !== label) count.textContent = label;
  const at = nums.indexOf(act);
  for (const btn of aside.querySelectorAll('[data-guide-point-by]')) {
    btn.disabled = Number(btn.dataset.guidePointBy) < 0 ? at <= 0 : at >= nums.length - 1; // no step past the ends
  }
  const rail = short();
  if (phone() && !rail) peek(aside);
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
    const all = rects.map((s) => rectOf(s.rect));
    aside.dataset.guideAt = clearOf([...all, ...asked]) ?? clearOf([hole, ...asked]) ?? 'br';
  }
  if (settleNext) settle(aside, hole, slotsOf(act)[0]);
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
  const mask = make('mask', { id: 'guide-spotlight-mask' });
  mask.append(make('rect', { width, height, fill: 'white' }));
  for (const { rect } of rects) mask.append(make('rect', { ...rect, fill: 'black' }));
  const defs = make('defs', {});
  defs.append(mask);
  const parts = [defs, make('rect', { class: 'rd-guide-spotlight__dim', width, height, mask: 'url(#guide-spotlight-mask)' })];
  for (const { n, rect } of rects) {
    if (hovered !== null && n !== hovered) parts.push(make('rect', { class: 'rd-guide-spotlight__veil', 'data-testid': `guide-veil-${n}`, ...rect }));
    parts.push(make('rect', { class: `rd-guide-spotlight__hole${n === hovered ? ' rd-guide-spotlight__hole--on' : ''}`, 'data-testid': `guide-hole-${n}`, 'data-ring': n === hovered ? 'on' : 'off', ...rect }));
  }
  svg.replaceChildren(...parts);
  mark();
  if (!scrolling) place(rects); // the holes follow every frame; the card re-places at scroll end only (D1)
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
// a line focused or tapped brings its slot into the area the card leaves clear (scroll-margin in guide.css);
// hover never scrolls
// WebKit runs its own focus scroll after the focusin handlers, which undid a reveal made inside the event (#357):
// the scroll waits one frame, so ours is the last
function reveal(n) {
  active = n;
  settleNext = true;
  redraw();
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
// while the page scrolls the corner holds; `scrollend` (or 150 ms without a scroll, where it is missing) re-places it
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
// every card swap lands in #guide-root or, for an overlay tour, in its dialog (the card moved there; its swap replaces the
// card itself, so htmx's own event may fire on a node already gone): watch the whole body and ignore our own svg
const own = (m) => svg && (svg === m.target || svg.contains(m.target) || [...m.addedNodes, ...m.removedNodes].every((n) => n === svg));
new MutationObserver((records) => {
  if (records.some((m) => !own(m))) sync();
}).observe(document.body, { childList: true, subtree: true });
document.addEventListener('htmx:afterSwap', () => queueMicrotask(sync));
document.fonts?.ready.then(redraw);
sync();
