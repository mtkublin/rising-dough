/*
 * Guide spotlight (tour steps): the page dims (opacity only, no blur) and the slots the card's numbered pins name stay lit.
 *
 * <svg class="g-spotlight" data-guide-spotlight data-guide-slots='[{"pin":1,"el":"<css selector>"}, ...]' [data-guide-hover="2"]>
 *   Each slot is the box of the element(s) its selector names (several matches are joined into one box), 12 px larger on every side;
 *   "trim" shortens it from the bottom (the slot the board draws is shorter than the element, the Today hero and period).
 *   The svg is drawn inside the positioned page root (.b-root here, the page in the app) and never takes a pointer event.
 *
 * - At rest every slot has a 1 px outline (--guide-hole) and the rest is dimmed (--guide-dim).
 * - Hover or focus on a card line (.g-pins li) rings its slot (2 px --ring), the other slots get the veil (--guide-veil), the line and the
 *   pin on the page are marked (g-pins__on, g-pin--on). Leaving the line clears it. data-guide-hover starts the page in that state.
 * - A click outside the card clears the fade (data-state="off", opacity 160 ms ease-out); hovering or focusing a card line brings it back.
 * - Reduced motion: the CSS has no animation and no transition under prefers-reduced-motion, so the fade shows and clears at once.
 */
(() => {
  const NS = 'http://www.w3.org/2000/svg';
  const svg = document.querySelector('svg.g-spotlight[data-guide-spotlight]');
  if (!svg) return;
  const root = svg.parentElement;
  const PAD = 12;
  const RADIUS = 18;
  const slots = JSON.parse(svg.dataset.guideSlots || '[]');
  let hovered = svg.dataset.guideHover ? Number(svg.dataset.guideHover) : null;

  const make = (tag, attrs) => {
    const node = document.createElementNS(NS, tag);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    return node;
  };

  const box = (selector, trim = 0) => {
    const base = root.getBoundingClientRect();
    const rects = Array.from(root.querySelectorAll(selector))
      .filter((el) => !svg.contains(el))
      .map((el) => el.getBoundingClientRect())
      .filter((r) => r.width > 0 && r.height > 0);
    if (!rects.length) return null;
    const left = Math.min(...rects.map((r) => r.left));
    const top = Math.min(...rects.map((r) => r.top));
    const right = Math.max(...rects.map((r) => r.right));
    const bottom = Math.max(...rects.map((r) => r.bottom));
    /* whole pixels, so the 1 px hole outline is crisp on a fractional layout */
    return { x: Math.round(left - base.left - PAD), y: Math.round(top - base.top - PAD), w: Math.round(right - left + 2 * PAD), h: Math.round(bottom - top + 2 * PAD - trim) };
  };

  const draw = () => {
    const width = root.clientWidth;
    const height = root.scrollHeight;
    svg.setAttribute('width', width);
    svg.setAttribute('height', height);
    svg.setAttribute('viewBox', `0 0 ${width} ${height}`);
    svg.replaceChildren();
    const rects = slots.map((slot) => ({ pin: slot.pin, rect: box(slot.el, slot.trim || 0) })).filter((s) => s.rect);
    const mask = make('mask', { id: 'guide-spotlight-mask' });
    mask.append(make('rect', { width, height, fill: 'white' }));
    rects.forEach(({ rect }) => mask.append(make('rect', { x: rect.x, y: rect.y, width: rect.w, height: rect.h, rx: RADIUS, fill: 'black' })));
    const defs = make('defs', {});
    defs.append(mask);
    svg.append(defs, make('rect', { class: 'g-spotlight__dim', width, height, mask: 'url(#guide-spotlight-mask)' }));
    rects.forEach(({ pin, rect }) => {
      const geometry = { x: rect.x, y: rect.y, width: rect.w, height: rect.h, rx: RADIUS };
      if (hovered !== null && pin !== hovered) svg.append(make('rect', { class: 'g-spotlight__veil', ...geometry }));
      svg.append(make('rect', { class: `g-spotlight__hole${pin === hovered ? ' g-spotlight__hole--on' : ''}`, ...geometry }));
    });
  };

  const mark = () => {
    document.querySelectorAll('.g-pins li').forEach((li) => {
      const n = Number(li.querySelector('.g-pin')?.textContent);
      li.classList.toggle('g-pins__on', hovered !== null && n === hovered);
    });
    document.querySelectorAll('.g-pin').forEach((pin) => {
      if (pin.closest('.g-pins')) return;
      pin.classList.toggle('g-pin--on', hovered !== null && Number(pin.textContent) === hovered);
    });
  };

  const hover = (n) => {
    hovered = n;
    svg.dataset.state = 'on';
    draw();
    mark();
  };

  document.querySelectorAll('.g-pins li').forEach((li) => {
    const n = Number(li.querySelector('.g-pin')?.textContent);
    if (!n) return;
    li.tabIndex = 0;
    li.addEventListener('mouseenter', () => hover(n));
    li.addEventListener('focus', () => hover(n));
    li.addEventListener('mouseleave', () => hover(null));
    li.addEventListener('blur', () => hover(null));
  });

  document.addEventListener('click', (event) => {
    if (event.target.closest('.g-card, .g-pill')) return;
    svg.dataset.state = 'off';
  });

  window.addEventListener('resize', draw);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(draw);
  draw();
  mark();
})();
