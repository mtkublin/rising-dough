/*
 * Guide entry pages · Settings › Preferences › theme option.
 * Applies the choice like the base theme-switch.js does (data-theme on the root, saved as "rd-theme"), without that
 * script's start-up pass, which would re-press the saved option over the one the board draws as pressed.
 * Making the option the pressed one in its group is board.js.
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
