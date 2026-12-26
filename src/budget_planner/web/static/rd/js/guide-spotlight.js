/* Guide spotlight (ADR-0192, guide-rework D1-D3): dim, holes and badges. */
const RADIUS = 18;
const LINES = '[data-guide-card] .rd-guide-pins li';
const SLOTS = '[data-guide-pin]';

let svg = null;
let layer = null;
const spots = new Map();
let hovered = null;
let step = null;
let off = false;
let frame = 0;
let active = null;
let settleNext = false;
let undone = 0;
let scrolling = false;
let points = [];
const CORNERS = ['br', 'bl', 'tr', 'tl'];
const token = (name, or) => parseFloat(getComputedStyle(document.body).getPropertyValue(name)) || or;

const make = (tag, attrs) => {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  for (const [k, v] of Object.entries(attrs)) node.setAttribute(k, v);
  return node;
};
const number = (el) => Number(el.dataset.guideSlot);
const label = (n) => lines().find((li) => number(li) === n)?.querySelector('.rd-guide-pin')?.textContent ?? n;
const lines = () => [...document.querySelectorAll(LINES)].filter(number);
const overlay = () => !!document.querySelector('[data-guide-card] [data-guide-step^="overlay_"]');
const inScope = (el) => (overlay() ? !!el.closest('dialog[open]') : !el.closest('dialog'));
const slotsOf = (n) => [...document.querySelectorAll(`[data-guide-pin="${n}"]`)].filter(inScope);

function box(n) {
  const rects = slotsOf(n).map((el) => el.getBoundingClientRect()).filter((r) => r.width && r.height);
  return rects.length ? grow(rects.reduce(union), token('--guide-hole-pad', 6)) : null;
}

function mark(groups) {
  const on = new Set(groups.map((g) => g.n));
  for (const li of lines()) li.classList.toggle('rd-guide-pins__on', number(li) === hovered);
  for (const el of document.querySelectorAll(SLOTS)) {
    const n = Number(el.dataset.guidePin);
    el.toggleAttribute('data-guide-pin-on', on.has(n));
    if (inScope(el)) el.querySelector(':scope > .rd-guide-pin')?.classList.toggle('rd-guide-pin--on', n === hovered);
  }
}

const asideOf = () => document.querySelector('[data-guide-card] .rd-guide-card:not([popover], .rd-guide-card--static)');
const phone = () => matchMedia('(width < 48rem)').matches;
const short = () => matchMedia('(height < 31.25rem)').matches;
const behavior = () => (matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth');
const rectOf = (b) => ({ left: b.x, top: b.y, right: b.x + b.width, bottom: b.y + b.height });
const hits = (a, b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
const grow = (r, d) => ({ left: r.left - d, top: r.top - d, right: r.right + d, bottom: r.bottom + d });
const activeN = (nums) => (nums.includes(active) ? active : Math.min(...nums));
const union = (a, b) => ({ left: Math.min(a.left, b.left), top: Math.min(a.top, b.top), right: Math.max(a.right, b.right), bottom: Math.max(a.bottom, b.bottom) });
function lit(rects) {
  const groups = [];
  for (const s of [...rects].sort((a, b) => a.n - b.n)) {
    const g = { ns: [s.n], r: s.rect };
    for (const o of groups.filter((o) => hits(o.r, g.r))) {
      groups.splice(groups.indexOf(o), 1);
      g.ns.push(...o.ns);
      g.r = union(g.r, o.r);
    }
    groups.push(g);
  }
  return groups.map(({ ns, r }) => ({ n: ns.sort((a, b) => a - b)[0], ns, rect: { x: Math.round(r.left), y: Math.round(r.top), width: Math.round(r.right - r.left), height: Math.round(r.bottom - r.top), rx: RADIUS } }));
}

// D3 badge: first clear spot, else least covered; hidden under the card
const SPOTS = ['tl', 'tr', 'bl', 'br', 'l', 'r', 'tL', 'tR', 'bL', 'bR'];
function spot(s, r, w, h) {
  const k = h / 2;
  const [v, u] = s;
  const x = u === 'L' ? r.left + k : u === 'R' ? r.right - k - w : s.endsWith('l') ? r.left - (u ? k : w) : r.right - (u ? w - k : 0);
  const y = !u ? (r.top + r.bottom - h) / 2 : v === 't' ? r.top - (u > 'Z' ? k : h) : r.bottom - (u > 'Z' ? h - k : 0);
  return { left: x, top: y, right: x + w, bottom: y + h };
}
const area = (a, b) => Math.max(0, Math.min(a.right, b.right) - Math.max(a.left, b.left) - 0.5) * Math.max(0, Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) - 0.5);
function ink() {
  const out = [];
  const range = document.createRange();
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let t = walk.nextNode(); t; t = walk.nextNode()) {
    if (!t.textContent.trim() || t.parentElement.closest('[data-guide-card], .rd-guide-badges')) continue;
    range.selectNodeContents(t);
    out.push(...range.getClientRects());
  }
  for (const el of document.querySelectorAll('svg, img, input, select, textarea')) {
    if (!el.closest('[data-guide-card]') && el !== svg) out.push(el.getBoundingClientRect());
  }
  return out;
}
function badges(host, shown) {
  if (!layer?.isConnected) layer = Object.assign(document.createElement('div'), { className: 'rd-guide-badges', ariaHidden: 'true' });
  if (layer.parentNode !== host) host.append(layer);
  const act = activeN(shown.flatMap((g) => g.ns));
  const els = shown.map(({ n, ns }) => {
    const el = Object.assign(document.createElement('span'), { className: 'rd-guide-badge', textContent: ns.map(label).join('·') });
    Object.assign(el.dataset, { testid: `guide-badge-${n}`, ns: ns.join(' ') });
    el.toggleAttribute('data-active', ns.includes(act));
    return el;
  });
  layer.replaceChildren(...els);
  const holes = shown.map((g) => rectOf(g.rect));
  const walls = [asideOf(), document.querySelector('.rd-tabbar')].map((e) => e?.getBoundingClientRect() ?? {});
  const taken = [...walls];
  const d = token('--guide-hole-pad', 6);
  const text = scrolling ? [] : ink();
  els.forEach((el, i) => {
    const r = holes[i];
    const fit = (s) => spot(s, r, el.offsetWidth, el.offsetHeight);
    const cost = (b) => (b.left < 0 || b.top < 0 || b.right > innerWidth || b.bottom > innerHeight ? 1e6 : 0)
      + [...taken, ...holes].filter((o) => o !== r && hits(o, grow(b, d))).length * 1e6
      + text.reduce((sum, q) => sum + area(q, b) * (hits(q, r) ? 1e5 : 1), 0);
    const s = (scrolling && spots.get(el.textContent)) || SPOTS.map((s) => [s, cost(fit(s))]).reduce((m, o) => (o[1] < m[1] ? o : m))[0];
    spots.set(el.textContent, s);
    const b = fit(s);
    el.hidden = walls.some((w) => hits(w, b) || area(w, r) * 2 > area(r, r));
    if (!el.hidden) taken.push(b);
    el.dataset.at = s;
    el.style.left = `${b.left}px`;
    el.style.top = `${b.top}px`;
  });
}

function settle(aside, hole) {
  const card = aside.getBoundingClientRect();
  const gap = token('--guide-clear', 0);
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
  return dy;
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
  const said = `${at + 1} of ${nums.length}`;
  if (count && count.textContent !== said) count.textContent = said;
  for (const btn of aside.querySelectorAll('[data-guide-point-by]')) {
    btn.disabled = btn.dataset.guidePointBy < 0 ? at <= 0 : at >= nums.length - 1;
  }
  const rail = short();
  if (phone() && !rail) aside.dataset.guidePeek ||= 'closed';
  delete aside.dataset.guideAt;
  const hole = rectOf(shown.find((s) => s.ns.includes(act)).rect);
  const target = document.querySelector('.rd-guide-target')?.getBoundingClientRect();
  const asked = target ? [grow(target, 8)] : [];
  if (!phone() && !rail) {
    const clearOf = (list) => CORNERS.find((c) => {
      aside.dataset.guideAt = c;
      const r = aside.getBoundingClientRect();
      return !list.some((h) => hits(r, h));
    });
    aside.dataset.guideAt = clearOf([...shown.map((s) => rectOf(s.rect)), ...asked]) ?? clearOf([hole, ...asked]) ?? 'br';
  }
  if (settleNext) {
    const dy = settle(aside, hole);
    settleNext = dy !== 0 && dy !== undone;
    undone = dy;
  }
}

function remove() {
  mark([]);
  svg?.remove();
  layer?.remove();
  svg = null;
}

function draw() {
  frame = 0;
  if (!document.querySelector('[data-guide-card]')) return remove();
  const numbered = lines();
  const rects = numbered.map((li) => ({ n: number(li), rect: box(number(li)) })).filter((s) => s.rect);
  if (!rects.length) return remove();
  // D12: a line whose slot draws no hole (a control hidden at this width) drops; the rest renumber
  const held = new Set(rects.map((s) => s.n));
  let k = Number((numbered[0].dataset.no ||= numbered[0].firstElementChild.textContent)) - 1;
  for (const li of numbered) {
    li.tabIndex = 0;
    li.hidden = !held.has(number(li));
    if (!li.hidden) li.firstElementChild.textContent = ++k;
  }
  const { clientWidth: width, clientHeight: height } = document.documentElement;
  if (!svg?.isConnected) svg = make('svg', { class: 'rd-guide-spotlight', 'aria-hidden': 'true', 'data-testid': 'guide-spotlight' });
  const host = (overlay() && document.querySelector('dialog[open]')) || document.body;
  if (svg.parentNode !== host) host.append(svg);
  svg.dataset.state = off ? 'off' : 'on';
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  const shown = lit(rects);
  const mask = make('mask', { id: 'guide-spotlight-mask' });
  mask.append(make('rect', { width, height, fill: 'white' }));
  for (const { rect } of shown) mask.append(make('rect', { ...rect, fill: 'black' }));
  const parts = [mask, make('rect', { class: 'rd-guide-spotlight__dim', width, height, mask: 'url(#guide-spotlight-mask)' })];
  for (const { n, ns, rect } of shown) {
    const on = ns.includes(hovered);
    if (hovered !== null && !on) parts.push(make('rect', { class: 'rd-guide-spotlight__veil', 'data-testid': `guide-veil-${n}`, ...rect }));
    parts.push(make('rect', { class: `rd-guide-spotlight__hole${on ? ' rd-guide-spotlight__hole--on' : ''}`, 'data-testid': `guide-hole-${n}`, 'data-ns': ns.join(' '), 'data-ring': on ? 'on' : 'off', ...rect }));
  }
  svg.replaceChildren(...parts);
  mark(shown);
  if (!scrolling) place(rects, shown);
  badges(host, shown);
}

const redraw = () => {
  if (!frame) frame = requestAnimationFrame(draw);
};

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
  if (!event.target.closest?.(`[data-guide-card], ${SLOTS}`) && svg) {
    off = true;
    svg.dataset.state = 'off';
  }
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
const ours = (n) => [svg, layer].some((o) => o?.contains(n));
const own = (m) => ours(m.target) || [...m.addedNodes, ...m.removedNodes].every(ours);
new MutationObserver((records) => {
  if (records.some((m) => !own(m))) sync();
}).observe(document.body, { childList: true, subtree: true });
document.addEventListener('htmx:afterSwap', () => queueMicrotask(sync));
document.fonts?.ready.then(redraw);
// a layout change with no scroll (reduced motion): redraw once the swapped card has settled
document.addEventListener('htmx:afterSettle', () => {
  settleNext = true;
  redraw();
  requestAnimationFrame(redraw);
});
sync();
