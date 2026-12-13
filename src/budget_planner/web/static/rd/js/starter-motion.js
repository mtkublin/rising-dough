/* Levi motion, the part JavaScript sequences (T-GS18d; MOTION-SPEC.md, handoff static/js/starter-motion.js). Idle loops
   are CSS alone (starter.css, starter-motion.css). After an HTMX swap this adds the one-shot classes:
   .rd-starter--fed on [data-fed], .rd-starter--waking on dormant -> awake, and on a state swap a 300 ms two-still crossfade
   (T-MT97): the new still is in place at full opacity, a clone of the old one (.rd-starter__swap) lies over it and fades 1 -> 0 (WAAPI),
   so the slot is never empty. Before a wake-up swap (htmx:beforeSwap) the outgoing dormant art plays .rd-starter--lid-out (lid cells blink out, 500 ms) and
   the swap waits for it (swapOverride "swap:500ms"; the card art and badge are separate responses). A class leaves on animationend. No polling, no inline style (the crossfade clone is positioned by its WAAPI keyframes); reduced motion adds nothing (final state at once).
   Loaded from base.html: the header badge is on every page, so the fed flash needs it everywhere (kept small). */
const FADE_MS = 300;
const LID_MS = 500;
const seen = new Map();
const flashed = new WeakSet();
const outgoing = new Map(); // art key -> the still on the page when a swap starts: htmx detaches it, a clone of it is the old half of the crossfade

const reduced = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const variant = (el) => (el.classList.contains('rd-starter--badge') ? 'badge' : 'card');
// one art = one element id (card, drawer, badge each their own); an art without an id falls back to its variant
const artKey = (el) => el.id || variant(el);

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

// the counterpart of an outgoing art inside the response: the card art by id, the badge by variant
function incoming(el, doc) {
  return el.id ? doc.getElementById(el.id) : doc.querySelector(`.rd-starter--${variant(el)}[data-state]`);
}

function lidOut(evt) {
  if (reduced() || !evt.detail.shouldSwap) return;
  const dormant = [...document.querySelectorAll('.rd-starter[data-state="dormant"]')];
  if (!dormant.length) return;
  const doc = new DOMParser().parseFromString(`<body>${evt.detail.serverResponse}</body>`, 'text/html');
  const waking = dormant.filter((el) => {
    const next = incoming(el, doc);
    return next && next.dataset.state !== 'dormant';
  });
  // only an art with a lid layer whose blink-out CSS is loaded (Today, drawer) is worth the 500 ms wait
  const blinking = waking.filter((el) => {
    el.classList.add('rd-starter--lid-out');
    const lid = el.querySelector('.rd-starter__lid path');
    if (lid && getComputedStyle(lid).animationName !== 'none') return true;
    el.classList.remove('rd-starter--lid-out');
    return false;
  });
  if (!blinking.length) return;
  blinking.forEach((el) => setTimeout(() => el.classList.remove('rd-starter--lid-out'), LID_MS * 3)); // swap failed: the lid returns
  if (evt.detail.swapOverride) return; // an explicit server swap keeps its own timing
  const source = evt.detail.requestConfig.elt;
  const style = source.closest('[hx-swap]')?.getAttribute('hx-swap') || htmx.config.defaultSwapStyle;
  evt.detail.swapOverride = `${style} swap:${LID_MS}ms`;
}

function remember(evt) {
  if (!evt.detail.shouldSwap) return;
  document.querySelectorAll('.rd-starter[data-state]:not(.rd-starter__swap)').forEach((el) => outgoing.set(artKey(el), el));
}

// the old still, cloned over the new one in the same slot, fading out; gone when it has faded
function crossfade(el, old) {
  const ghost = old.cloneNode(true);
  ghost.removeAttribute('id');
  ghost.classList.remove('rd-starter--lid-out', 'rd-starter--waking', 'rd-starter--fed');
  ghost.classList.add('rd-starter__swap');
  ghost.setAttribute('aria-hidden', 'true');
  el.after(ghost);
  if (getComputedStyle(ghost).position !== 'absolute') return ghost.remove(); // no swap layer CSS: never two stills side by side
  // the position rides in the animation keyframes (WAAPI), never in a style attribute or el.style
  const box = { left: `${el.offsetLeft}px`, top: `${el.offsetTop}px`, width: `${el.offsetWidth}px` };
  ghost.animate([{ ...box, opacity: 1 }, { ...box, opacity: 0 }], { duration: FADE_MS, easing: 'ease', fill: 'forwards' }).onfinish = () => ghost.remove();
}

function sequence() {
  document.querySelectorAll('.rd-starter[data-state]:not(.rd-starter__swap)').forEach((el) => {
    const key = artKey(el);
    const before = seen.get(key);
    const now = el.dataset.state;
    seen.set(key, now);
    if (reduced()) return;
    let waking = false;
    if (before && before !== now) {
      waking = before === 'dormant';
      if (waking) play(el, 'rd-starter--waking');
      const was = outgoing.get(key);
      outgoing.delete(key);
      if (was && !was.isConnected) crossfade(el, was);
      else el.animate([{ opacity: 0 }, { opacity: 1 }], { duration: FADE_MS, easing: 'ease' });
    }
    if (el.hasAttribute('data-fed') && !flashed.has(el)) {
      flashed.add(el);
      if (!waking) play(el, 'rd-starter--fed'); // the waking flash already is the flash
    }
  });
}

document.querySelectorAll('.rd-starter[data-state]').forEach((el) => {
  seen.set(artKey(el), el.dataset.state);
  if (el.hasAttribute('data-fed')) flashed.add(el);
});
document.addEventListener('htmx:beforeSwap', remember);
document.addEventListener('htmx:beforeSwap', lidOut);
document.addEventListener('htmx:afterSwap', sequence);
