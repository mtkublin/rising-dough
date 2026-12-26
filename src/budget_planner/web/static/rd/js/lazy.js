/*
 * Lazy modules (T-MT86, requirements 10.2): the modules a page needs only on first use stay out of the
 * first-paint scripts. They are fetched when the browser is idle after `load` (so a dialog works at its
 * first tap) and, as the fallback, on first use. Each loads once, with this file's ?v= query so a release
 * never reuses a cached copy; a failed import is retried on the next use.
 *
 * - feedback.js    on idle, or when #feedback opens (help menu, settings link, any showModal()). Until it
 *                  has wired the form, send shows its pending state and Enter does not post natively.
 * - combobox.js    on idle, or when a category picker ([data-js="combobox"]) is on the page or arrives by a swap.
 * - formula.js     on idle, or when a formula amount ([data-js="formula"]) is on the page or arrives by a swap.
 * - guide.js       only while a guide card ([data-guide-card]) is on the page or arrives by a swap (T-UG13);
 *                  never on idle, and no tap waits for it (card actions are plain forms).
 * - guide-spotlight.js  only while a card with numbered lines (a tour step) shows (T-UG14); same rules as guide.js.
 */
const VERSION = new URL(import.meta.url).search;
const LAZY = ['combobox.js', 'formula.js', 'feedback.js'];
const loaded = new Map(); // name -> the import promise (in flight or done); dropped when it fails

function load(name) {
  if (!loaded.has(name)) {
    loaded.set(
      name,
      import(`./${name}${VERSION}`).catch((error) => {
        loaded.delete(name);
        throw error;
      }),
    );
  }
  return loaded.get(name);
}

const ON_PAGE = [
  ['[data-js="combobox"]', 'combobox.js'],
  ['[data-js="formula"]', 'formula.js'],
];

const ON_SIGHT = [
  ['[data-guide-card]', 'guide.js'],
  ['[data-guide-card] .rd-guide-pins .rd-guide-pin', 'guide-spotlight.js'], // a tour step: numbered lines (T-UG14)
]; // loaded when seen; not prefetched, no tap held

function scan(root) {
  for (const [selector, name] of [...ON_PAGE, ...ON_SIGHT]) {
    if (!loaded.has(name) && (root.matches?.(selector) || root.querySelector?.(selector))) {
      load(name).catch(() => {});
    }
  }
}

scan(document);
document.addEventListener('htmx:load', (event) => scan(event.target));
// The pill's resume asks for the card's focus (#777): guide.js, which may load after the card swaps, honours the key.
document.addEventListener('submit', (event) => {
  if (event.target.closest?.('[data-guide-pill]')) sessionStorage.setItem('guide-focus-card', '1');
});

/*
 * A first tap on a picker or formula amount that arrives before its module has wired it would be lost.
 * It is held (capture phase), the module is ensured, and the same activation is replayed once, after
 * the module marked the control data-ready. A failed import drops the held tap (the next one retries).
 */
const done = new Set(); // names whose import has resolved
const held = new WeakSet(); // targets with a replay already queued
const KEYS = ['Enter', ' '];
const spaceDown = new WeakSet(); // targets whose Space keydown was held: its keyup must not click natively

// one busy mark for every control waiting on a lazy module (held tap, feedback send)
function setBusy(el, on) {
  if (on) el?.setAttribute('aria-busy', 'true');
  else el?.removeAttribute('aria-busy');
}

function holdTap(event, key) {
  const target = event.target;
  if (!(target instanceof Element)) return;
  for (const [selector, name] of ON_PAGE) {
    const control = target.closest(selector);
    if (!control || control.hasAttribute('data-ready') || done.has(name)) continue;
    if (key && !(KEYS.includes(event.key) && target.closest('button, [role="button"]'))) return;
    event.preventDefault();
    event.stopPropagation();
    if (key && event.key === ' ') spaceDown.add(target);
    if (held.has(target)) return;
    held.add(target);
    setBusy(control, true);
    load(name).then(
      () => {
        done.add(name);
        held.delete(target);
        setBusy(control, false);
        if (target.isConnected) target.click();
      },
      () => {
        held.delete(target);
        setBusy(control, false);
      },
    );
    return;
  }
}
document.addEventListener('click', (event) => holdTap(event, false), true);
document.addEventListener('keydown', (event) => holdTap(event, true), true);
// Firefox clicks a button on the Space keyup: swallow it, the replay is the only activation.
document.addEventListener(
  'keyup',
  (event) => {
    if (event.key !== ' ' || !spaceDown.has(event.target)) return;
    spaceDown.delete(event.target);
    event.preventDefault();
    event.stopPropagation();
  },
  true,
);

const dialog = document.getElementById('feedback');
const form = dialog?.querySelector('form') ?? null;
const sendBtn = form?.querySelector('[data-js="fb-send"]') ?? null;
const hold = (e) => e.preventDefault(); // no native post while feedback.js is not wired

function pending(on) {
  if (on) {
    form?.addEventListener('submit', hold);
    sendBtn?.setAttribute('aria-disabled', 'true');
    setBusy(sendBtn, true);
  } else {
    form?.removeEventListener('submit', hold);
    sendBtn?.removeAttribute('aria-disabled');
    setBusy(sendBtn, false);
  }
}

let feedbackReady = false;

function openFeedbackModule() {
  if (feedbackReady) return;
  pending(true);
  // on failure the form posts natively (it has a real action) and the next open retries
  load('feedback.js').then(
    () => {
      feedbackReady = true;
      pending(false);
    },
    () => pending(false),
  );
}

if (dialog) {
  new MutationObserver(() => {
    if (dialog.open) openFeedbackModule();
  }).observe(dialog, { attributes: true, attributeFilter: ['open'] });
}

// after first paint: the dialogs' modules are ready before anyone opens one
function prefetch() {
  for (const name of LAZY) load(name).catch(() => {});
}
function whenIdle() {
  if ('requestIdleCallback' in window) window.requestIdleCallback(prefetch, { timeout: 3000 });
  else setTimeout(prefetch, 1000);
}
if (document.readyState === 'complete') whenIdle();
else window.addEventListener('load', whenIdle, { once: true });
