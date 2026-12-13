/*
 * Lazy modules (T-MT86, requirements 10.2): the modules a page needs only on first use load here,
 * once, with this file's ?v= query so a release never reuses a cached copy.
 *
 * - feedback.js    when #feedback is opened (the help menu, the settings link or any showModal());
 *                  until it has wired the form, Enter must not post the dialog natively.
 * - combobox.js    when a category picker ([data-js="combobox"]) is on the page or arrives by a swap.
 * - formula.js     when a formula amount ([data-js="formula"]) is on the page or arrives by a swap.
 */
const VERSION = new URL(import.meta.url).search;
const loaded = new Set();

function load(name) {
  if (loaded.has(name)) return;
  loaded.add(name);
  import(`./${name}${VERSION}`).catch(() => loaded.delete(name));
}

const ON_PAGE = [
  ['[data-js="combobox"]', 'combobox.js'],
  ['[data-js="formula"]', 'formula.js'],
];

function scan(root) {
  for (const [selector, name] of ON_PAGE) {
    if (!loaded.has(name) && (root.matches?.(selector) || root.querySelector?.(selector))) load(name);
  }
}

scan(document);
document.addEventListener('htmx:load', (event) => scan(event.target));

const dialog = document.getElementById('feedback');
if (dialog) {
  const form = dialog.querySelector('form');
  const hold = (e) => e.preventDefault(); // no native post while feedback.js is not wired
  const watch = new MutationObserver(() => {
    if (!dialog.open) return;
    watch.disconnect();
    form?.addEventListener('submit', hold);
    import(`./feedback.js${VERSION}`).catch(() => {
      // the module failed to load: the form posts natively (it has a real action) and the next open retries
      form?.removeEventListener('submit', hold);
      watch.observe(dialog, { attributes: true, attributeFilter: ['open'] });
    });
  });
  watch.observe(dialog, { attributes: true, attributeFilter: ['open'] });
}
