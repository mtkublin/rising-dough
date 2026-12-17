/*
 * Shared modules, loaded after first paint (#749, Lighthouse LCP budget on /today).
 * Lighthouse models LCP from every request made before the page settles; the ~25 module scripts are ~55 KB
 * of them. This one module starts after the first frame and imports every shared module (htmx and the
 * csrf glue stay deferred tags). It then replays the initial `htmx:load` for the modules' listeners, sets
 * html[data-rd-ready] (the test harness waits for it) and fires `rd:ready` on document.
 * Each file keeps the ?v= query of this file. lazy.js and starter-motion.js are in the list.
 */
const VERSION = new URL(import.meta.url).search;
const MODULES = [
  'js/reveal.js', 'js/expand.js', 'js/filters.js', 'js/dialog.js', 'js/row-menu.js', 'js/help-menu.js',
  'js/palette.js', 'js/shortcuts.js', 'js/amount-input.js', 'js/bulk-select.js', 'js/segmented.js',
  'js/toast.js', 'js/app-toast.js', 'js/app-account-dialog.js', 'js/theme-switch.js', 'js/offline.js',
  'js/category-preview.js', 'js/recurring-day.js', 'js/copy-secret.js', 'js/skeleton.js',
  'app/color-rules.js', 'js/lazy.js', 'js/starter-motion.js',
];
async function boot() {
  await Promise.allSettled(MODULES.map((name) => import(new URL(`../${name}`, import.meta.url).pathname + VERSION)));
  window.RD = window.RD || {};
  window.RD.ready = true;
  document.documentElement.dataset.rdReady = '1';
  document.body.dispatchEvent(new CustomEvent('htmx:load', { bubbles: true })); // htmx's first one came before the modules
  document.dispatchEvent(new CustomEvent('rd:ready'));
}

// Start right after the first frame (the hero is painted, so the modules are no part of the first-paint graph).
// The imports are requested before `load`, so `load` still waits for them (the harness and the guide rely on that).
let started = false;
function start() {
  if (started) return;
  started = true;
  boot();
}
requestAnimationFrame(() => setTimeout(start, 0));
setTimeout(start, 1000); // a hidden tab never paints: do not wait for a frame
