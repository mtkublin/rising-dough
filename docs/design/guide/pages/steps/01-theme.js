/*
 * Guide step 1 · the theme switch and the Levi toggle of the Preferences page the board draws.
 * The board draws the options with no pressed look on load (the step 1 tours board marks them aria-checked only),
 * so the page keeps that look until a choice is made: a click saves the theme like the base theme-switch.js
 * (localStorage "rd-theme", applied by theme.js on every page) and marks the chosen option pressed.
 */
(() => {
  const KEY = 'rd-theme';
  document.addEventListener('click', (event) => {
    const option = event.target.closest('[data-theme-value]');
    if (!option) return;
    const value = option.dataset.themeValue;
    if (value === 'light' || value === 'dark') document.documentElement.dataset.theme = value;
    else delete document.documentElement.dataset.theme;
    try {
      window.localStorage.setItem(KEY, value);
    } catch {
      /* storage unavailable: the theme still applies for this page */
    }
    const group = option.closest('[data-js="theme-switch"]');
    if (!group) return;
    group.querySelectorAll('[data-theme-value]').forEach((o) => {
      o.setAttribute('aria-pressed', String(o === option));
      o.setAttribute('aria-checked', String(o === option));
    });
  });
})();
