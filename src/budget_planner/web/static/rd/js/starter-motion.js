/* Levi motion, the part JavaScript sequences (T-GS18d; MOTION-SPEC.md, handoff static/js/starter-motion.js). Idle loops
   are CSS alone (starter.css, starter-motion.css). After an HTMX swap this adds the one-shot classes:
   .rd-starter--fed on [data-fed], .rd-starter--waking on dormant -> awake, and a 300 ms opacity crossfade (WAAPI) on a state
   swap. A class leaves on animationend. No polling, no inline style; reduced motion adds nothing (final state at once).
   Loaded from base.html: the header badge is on every page, so the fed flash needs it everywhere (kept small). */
const FADE_MS = 300;
const seen = new Map();
const flashed = new WeakSet();

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const variant = (el) => (el.classList.contains('rd-starter--badge') ? 'badge' : 'card');

function play(el, cls) {
  el.classList.add(cls);
  const done = () => {
    // an idle loop never ends: the class goes once no finite animation is left running
    const running = el
      .getAnimations({ subtree: true })
      .some((a) => a.effect.getComputedTiming().iterations !== Infinity && a.playState === 'running');
    if (running) return;
    el.classList.remove(cls);
    el.removeEventListener('animationend', done);
  };
  el.addEventListener('animationend', done);
}

function sequence() {
  document.querySelectorAll('.rd-starter[data-state]').forEach((el) => {
    const key = variant(el);
    const before = seen.get(key);
    const now = el.dataset.state;
    seen.set(key, now);
    if (reduced()) return;
    let waking = false;
    if (before && before !== now) {
      waking = before === 'dormant';
      if (waking) play(el, 'rd-starter--waking');
      el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: FADE_MS, easing: 'ease' });
    }
    if (el.hasAttribute('data-fed') && !flashed.has(el)) {
      flashed.add(el);
      if (!waking) play(el, 'rd-starter--fed'); // the waking flash already is the flash
    }
  });
}

document.querySelectorAll('.rd-starter[data-state]').forEach((el) => {
  seen.set(variant(el), el.dataset.state);
  if (el.hasAttribute('data-fed')) flashed.add(el);
});
document.addEventListener('htmx:afterSwap', sequence);
