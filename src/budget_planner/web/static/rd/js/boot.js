/*
 * Shared scripts, loaded after first paint (#749, Lighthouse LCP budget on /today).
 * Lighthouse models LCP from every request made before the page settles; ~28 module scripts plus htmx are
 * ~75 KB of them. This one module starts after `load` (on idle), imports every shared module, then adds
 * htmx, csrf.js and htmx-csrf.js in that order, so htmx's first `htmx:load` still reaches the modules'
 * listeners, as when they were separate tags. Each file keeps the ?v= query of this file.
 * When all is wired, `rd:ready` fires on document (pages that need a module at once wait for it).
 * lazy.js and starter-motion.js are in the list: they ran at load before as well.
 */
const VERSION = new URL(import.meta.url).search;
const MODULES = [
  'js/reveal.js', 'js/expand.js', 'js/filters.js', 'js/dialog.js', 'js/row-menu.js', 'js/help-menu.js',
  'js/palette.js', 'js/shortcuts.js', 'js/amount-input.js', 'js/bulk-select.js', 'js/segmented.js',
  'js/toast.js', 'js/app-toast.js', 'js/app-account-dialog.js', 'js/theme-switch.js', 'js/offline.js',
  'js/category-preview.js', 'js/recurring-day.js', 'js/copy-secret.js', 'js/skeleton.js',
  'app/color-rules.js', 'js/lazy.js', 'js/starter-motion.js',
];
const CLASSIC = ['../../vendor/htmx-2.0.11.min.js', 'csrf.js', 'htmx-csrf.js']; // in this order

function addScript(path) {
  return new Promise((resolve) => {
    const script = document.createElement('script');
    script.src = new URL(path, import.meta.url).pathname + VERSION;
    script.async = false; // keep document order
    script.onload = script.onerror = resolve;
    document.head.append(script);
  });
}

async function boot() {
  await Promise.allSettled(MODULES.map((name) => import(new URL(`../${name}`, import.meta.url).pathname + VERSION)));
  for (const path of CLASSIC) await addScript(path);
  window.RD = window.RD || {};
  window.RD.ready = true;
  document.dispatchEvent(new CustomEvent('rd:ready'));
}

function start() {
  if ('requestIdleCallback' in window) window.requestIdleCallback(boot, { timeout: 300 });
  else setTimeout(boot, 0);
}

if (document.readyState === 'complete') start();
else window.addEventListener('load', start, { once: true });
