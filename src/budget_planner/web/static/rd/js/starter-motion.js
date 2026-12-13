/* Levi motion, the part JavaScript sequences (T-GS18d; MOTION-SPEC.md, handoff static/js/starter-motion.js). Idle loops
   are CSS alone (starter.css, starter-motion.css). After an HTMX swap this adds the one-shot classes:
   .rd-starter--fed on [data-fed], .rd-starter--waking on dormant -> awake, and a 300 ms opacity crossfade (WAAPI) on a state
   swap. Before a wake-up swap (htmx:beforeSwap) the outgoing dormant art plays .rd-starter--lid-out (lid cells blink out, 500 ms) and
   the swap waits for it (swapOverride "swap:500ms"; the card art and badge are separate responses). A class leaves on animationend. No polling, no inline style; reduced motion adds nothing (final state at once).
   Loaded from base.html: the header badge is on every page, so the fed flash needs it everywhere (kept small). */
const FADE_MS = 300;
const LID_MS = 500;
const seen = new Map();
const flashed = new WeakSet();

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
  if (!waking.length) return;
  waking.forEach((el) => {
    el.classList.add('rd-starter--lid-out');
    setTimeout(() => el.classList.remove('rd-starter--lid-out'), LID_MS * 3); // swap failed: the lid returns
  });
  if (evt.detail.swapOverride) return; // an explicit server swap keeps its own timing
  const source = evt.detail.requestConfig.elt;
  const style = source.closest('[hx-swap]')?.getAttribute('hx-swap') || htmx.config.defaultSwapStyle;
  evt.detail.swapOverride = `${style} swap:${LID_MS}ms`;
}

function sequence() {
  document.querySelectorAll('.rd-starter[data-state]').forEach((el) => {
    const key = artKey(el);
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
  seen.set(artKey(el), el.dataset.state);
  if (el.hasAttribute('data-fed')) flashed.add(el);
});
document.addEventListener('htmx:beforeSwap', lidOut);
document.addEventListener('htmx:afterSwap', sequence);
