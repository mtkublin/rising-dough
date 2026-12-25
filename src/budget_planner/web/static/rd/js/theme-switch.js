/*
 * Settings › Preferences › theme: system · light · dark. Saved per browser (localStorage "rd-theme").
 * theme.js applies the saved value before first paint on every page.
 */
(() => {
  const KEY = 'rd-theme';

  function current() {
    try {
      return window.localStorage.getItem(KEY) || 'system';
    } catch {
      return 'system';
    }
  }

  function apply(value) {
    if (value === 'light' || value === 'dark') document.documentElement.dataset.theme = value;
    else delete document.documentElement.dataset.theme;
    try {
      window.localStorage.setItem(KEY, value);
    } catch {
      /* storage unavailable: theme still applies for this page */
    }
  }

  // guide step 1: once the theme task is ticked, its aside names the theme in use (replaces "system now")
  function paintGuide(root) {
    root.querySelectorAll('[data-done] [data-guide-task-aside="theme"]').forEach((aside) => {
      aside.textContent = current();
    });
  }

  function init(root = document) {
    paintGuide(root);
    root.querySelectorAll('[data-js="theme-switch"]').forEach((group) => {
      const value = current();
      group.querySelectorAll('[data-theme-value]').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.themeValue === value)));
    });
  }

  document.addEventListener('click', (event) => {
    const option = event.target.closest('[data-js="theme-switch"] [data-theme-value]');
    if (!option) return;
    apply(option.dataset.themeValue);
    // guide step 1 (ADR-0192): picking a theme ticks its task, a record-only POST; the card swaps in place
    if (document.querySelector('[data-guide-card][data-guide-ring="theme"]')) {
      window.htmx?.ajax('POST', '/guide/task', {
        target: '#guide-card',
        swap: 'outerHTML',
        // guide v2 (#775) removed this step: the POST is a recorded no-op until the welcome
        // item (GU1.3) gives the theme tick its new home
        values: { step: 'make_it_yours', task: 'theme' },
      });
    }
  });

  init();
  document.addEventListener('htmx:load', (e) => init(e.target));
})();
