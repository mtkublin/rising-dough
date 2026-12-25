/* Guide spotlight (ADR-0192, guide-rework D1-D3): dim mask with holes for the slots the card names; close holes merge, badges flip off text. */
const NS = 'http://www.w3.org/2000/svg';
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
let undone = 0;
let scrolling = false;
let points = [];
const CORNERS = ['br', 'bl', 'tr', 'tl'];
const token = (name, or) => parseFloat(getComputedStyle(document.body).getPropertyValue(name)) || or;
const clear = () => token('--guide-clear', 0);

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
  const PAD = token('--guide-hole-pad', 6);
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

function mark(groups) {
  const names = new Map(groups.map((g) => [g.n, g.ns.join('·')]));
  for (const el of document.querySelectorAll(SLOTS)) {
    const label = names.get(Number(el.dataset.guidePin));
    el.toggleAttribute('data-guide-pin-on', label !== undefined);
    if (label) el.dataset.guideBadge = label;
  }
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
const grow = (r, d) => ({ left: r.left - d, top: r.top - d, right: r.right + d, bottom: r.bottom + d });
const union = (a, b) => ({ left: Math.min(a.left, b.left), top: Math.min(a.top, b.top), right: Math.max(a.right, b.right), bottom: Math.max(a.bottom, b.bottom) });
function lit(rects) {
  const groups = [];
  for (const s of [...rects].sort((a, b) => a.n - b.n)) {
    const g = { ns: [s.n], r: rectOf(s.rect) };
    for (const o of groups.filter((o) => hits(o.r, g.r))) {
      groups.splice(groups.indexOf(o), 1);
      g.ns.push(...o.ns);
      g.r = union(g.r, o.r);
    }
    groups.push(g);
  }
  return groups.map(({ ns, r }) => ({ n: Math.min(...ns), ns: ns.sort((a, b) => a - b), rect: { x: r.left, y: r.top, width: r.right - r.left, height: r.bottom - r.top, rx: RADIUS } }));
}

const SPOTS = ['', 'tr', 'bl', 'br'].flatMap((c) => [0, 1, 2].map((k) => [c, k]));
const corner = (r, c) => [c.endsWith('l') ? r.left : r.right, c.startsWith('t') ? r.top : r.bottom];
function cost(el, walls, c) {
  const cs = getComputedStyle(el, '::after');
  const cb = (getComputedStyle(el).position === 'static' ? el.offsetParent : el).getBoundingClientRect();
  const [tx, ty] = cs.translate === 'none' ? [0, 0] : cs.translate.split(' ').map(parseFloat);
  const b = { left: cb.left + parseFloat(cs.left) + tx, top: cb.top + parseFloat(cs.top) + (ty || 0) };
  b.right = b.left + parseFloat(cs.width);
  b.bottom = b.top + parseFloat(cs.height);
  const pts = [[b.left, b.top], [b.right, b.top], [b.left, b.bottom], [b.right, b.bottom]];
  let n = 0;
  if (b.left < 0 || b.right > innerWidth || (c[0] === 'b' && b.bottom > innerHeight) || walls.some((w) => hits(b, w))) n += 50;
  for (let p = el; p; p = p.parentElement) {
    const o = getComputedStyle(p);
    const r = p.getBoundingClientRect();
    const rho = parseFloat(o.borderTopLeftRadius) || 0;
    const out = ([x, y]) => Math.hypot(x - Math.min(Math.max(x, r.left + rho), r.right - rho), y - Math.min(Math.max(y, r.top + rho), r.bottom - rho)) > rho;
    if (/auto|scroll|hidden|clip/.test(o.overflowX + o.overflowY) && pts.some(out)) n += 50;
  }
  const mx = (b.left + b.right) / 2;
  const my = (b.top + b.bottom) / 2;
  for (const [x, y] of [...pts, [mx, my], [mx, b.top], [mx, b.bottom], [b.left, my], [b.right, my]]) {
    for (const e of document.elementsFromPoint(x + (x === b.left ? 1 : -1), y + (y === b.top ? 1 : -1))) {
      if (e.contains(el) || el.contains(e) || e.closest('[data-guide-card]')) continue;
      if (e.matches('button, a, input, svg, img')) n += 20;
      if ([...e.childNodes].some((t) => {
        if (t.nodeType !== 3 || !t.textContent.trim()) return false;
        const range = document.createRange();
        range.selectNodeContents(t);
        return [...range.getClientRects()].some((q) => hits(grow(q, -0.5), b));
      })) n++;
    }
  }
  return n;
}
function flip(groups) {
  const walls = ['[data-guide-card] .rd-guide-card:not([popover])', '.rd-tabbar'].map((q) => document.querySelector(q)?.getBoundingClientRect() ?? {});
  const pad = token('--guide-hole-pad', 6);
  for (const { n, ns, rect } of groups) {
    const hole = { left: rect.x + pad, top: rect.y + pad, right: rect.x + rect.width - pad, bottom: rect.y + rect.height - pad };
    for (const el of slotsOf(n)) {
      const own = el.getBoundingClientRect();
      const best = SPOTS.map(([c, k]) => {
        const [hx, hy] = corner(hole, c);
        const [sx, sy] = corner(own, c);
        const dx = (ns.length > 1 ? hx - sx : 0) + (c.endsWith('l') ? 1 : -1) * k * 28;
        el.dataset.guideFlip = c;
        el.style.setProperty('--guide-shift', `${dx}px ${ns.length > 1 ? hy - sy : 0}px`);
        return { c, dx, dy: ns.length > 1 ? hy - sy : 0, n: cost(el, walls, c) };
      }).reduce((m, o) => (o.n < m.n ? o : m));
      el.dataset.guideFlip = best.c;
      el.style.setProperty('--guide-shift', `${best.dx}px ${best.dy}px`);
    }
  }
}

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
  if (count && count.textContent !== `${at + 1} of ${nums.length}`) count.textContent = `${at + 1} of ${nums.length}`;
  for (const btn of aside.querySelectorAll('[data-guide-point-by]')) {
    btn.disabled = btn.dataset.guidePointBy < 0 ? at <= 0 : at >= nums.length - 1;
  }
  const rail = short();
  if (phone() && !rail) aside.dataset.guidePeek ||= 'closed';
  delete aside.dataset.guideAt;
  const hole = rectOf(shown.find((s) => s.ns.includes(act)).rect);
  for (const g of shown) for (const el of slotsOf(g.n)) el.toggleAttribute('data-guide-active', g.ns.includes(act));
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
  if (settleNext) {
    const dy = settle(aside, hole);
    settleNext = dy !== 0 && dy !== undone;
    undone = dy;
  }
}

function remove() {
  for (const el of document.querySelectorAll(SLOTS)) el.removeAttribute('data-guide-pin-on');
  svg?.remove();
  svg = null;
}

function draw() {
  frame = 0;
  if (!document.querySelector('[data-guide-card]')) return remove();
  const numbered = lines();
  const rects = numbered.map((li) => ({ n: number(li), rect: box(number(li)) })).filter((s) => s.rect);
  if (!rects.length) return remove();
  for (const li of numbered) li.tabIndex = 0;
  const width = document.documentElement.clientWidth;
  const height = document.documentElement.clientHeight;
  if (svg && !svg.isConnected) svg = null;
  if (!svg) {
    svg = make('svg', { class: 'rd-guide-spotlight', 'aria-hidden': 'true', focusable: 'false', 'data-testid': 'guide-spotlight' });
  }
  const host = (overlay() && document.querySelector('dialog[open]')) || document.body;
  if (svg.parentNode !== host) host.append(svg);
  svg.dataset.state = off ? 'off' : 'on';
  svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
  const shown = lit(rects);
  const mask = make('mask', { id: 'guide-spotlight-mask' });
  mask.append(make('rect', { width, height, fill: 'white' }));
  for (const { rect } of shown) mask.append(make('rect', { ...rect, fill: 'black' }));
  const defs = make('defs', {});
  defs.append(mask);
  const parts = [defs, make('rect', { class: 'rd-guide-spotlight__dim', width, height, mask: 'url(#guide-spotlight-mask)' })];
  for (const { n, ns, rect } of shown) {
    const on = ns.includes(hovered);
    if (hovered !== null && !on) parts.push(make('rect', { class: 'rd-guide-spotlight__veil', 'data-testid': `guide-veil-${n}`, ...rect }));
    parts.push(make('rect', { class: `rd-guide-spotlight__hole${on ? ' rd-guide-spotlight__hole--on' : ''}`, 'data-testid': `guide-hole-${n}`, 'data-ns': ns.join(' '), 'data-ring': on ? 'on' : 'off', ...rect }));
  }
  svg.replaceChildren(...parts);
  mark(shown);
  if (!scrolling) {
    place(rects, shown);
    flip(shown);
  }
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
const own = (m) => svg && (svg === m.target || svg.contains(m.target) || [...m.addedNodes, ...m.removedNodes].every((n) => n === svg));
new MutationObserver((records) => {
  if (records.some((m) => !own(m))) sync();
}).observe(document.body, { childList: true, subtree: true });
document.addEventListener('htmx:afterSwap', () => queueMicrotask(sync));
document.fonts?.ready.then(redraw);
sync();
