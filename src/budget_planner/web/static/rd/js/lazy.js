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

function scan(root) {
  for (const [selector, name] of ON_PAGE) {
    if (!loaded.has(name) && (root.matches?.(selector) || root.querySelector?.(selector))) {
      load(name).catch(() => {});
    }
  }
}

scan(document);
document.addEventListener('htmx:load', (event) => scan(event.target));

const dialog = document.getElementById('feedback');
const form = dialog?.querySelector('form') ?? null;
const sendBtn = form?.querySelector('[data-js="fb-send"]') ?? null;
const hold = (e) => e.preventDefault(); // no native post while feedback.js is not wired

function pending(on) {
  if (on) {
    form?.addEventListener('submit', hold);
    sendBtn?.setAttribute('aria-disabled', 'true');
    sendBtn?.setAttribute('aria-busy', 'true');
  } else {
    form?.removeEventListener('submit', hold);
    sendBtn?.removeAttribute('aria-disabled');
    sendBtn?.removeAttribute('aria-busy');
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
