/*
 * STATIC STAND-IN FOR THE SERVER (Settings > Preferences). Delete this file when the templates are wired to FastAPI + HTMX.
 * The Levi switch (shown / hidden) is a setting the server saves; here each option goes to the page that shows it:
 * hidden -> preferences--starter-off (no badge on any page), shown -> preferences. today--starter-hidden is Today with
 * the starter off. The theme switch is the base theme-switch.js.
 */
(() => {
  document.addEventListener('click', (event) => {
    const option = event.target.closest('[data-js="starter-pref"] [data-starter-value]');
    if (!option) return;
    const group = option.parentElement;
    group.querySelectorAll('[data-starter-value]').forEach((b) => b.setAttribute('aria-pressed', String(b === option)));
    const target = option.dataset.starterValue === 'hidden' ? 'preferences--starter-off.html' : 'preferences.html';
    if (!window.location.pathname.endsWith(`/${target}`)) window.location.href = target;
  });
})();
