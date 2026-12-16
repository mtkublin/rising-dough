/*
 * Guide steps 7 to 12 · behaviour of the board-drawn controls.
 * A segmented option (kind, amount, horizon, range) becomes the pressed one in its group, like the base segmented.js.
 */
(() => {
  document.addEventListener('click', (event) => {
    const option = event.target.closest('.b-segmented__opt');
    if (!option) return;
    const group = option.closest('.b-segmented');
    if (!group) return;
    group.querySelectorAll('.b-segmented__opt').forEach((o) => {
      o.setAttribute('aria-pressed', o === option ? 'true' : 'false');
    });
  });
})();
/*
 * Theme option (Preferences, Appearance): applies the choice like the base theme-switch.js does (data-theme on the root,
 * saved as "rd-theme"), without that script's start-up pass, which would re-press the saved option over the board's pressed one.
 */
(() => {
  document.addEventListener('click', (event) => {
    const option = event.target.closest('.b-segmented [data-theme-value]');
    if (!option) return;
    const value = option.dataset.themeValue;
    if (value === 'light' || value === 'dark') document.documentElement.dataset.theme = value;
    else delete document.documentElement.dataset.theme;
    try {
      window.localStorage.setItem('rd-theme', value);
    } catch {
      /* storage unavailable: the theme still applies to this page */
    }
  });
})();
