/*
 * Header ⋮ menu (3.8.1, #682). STATIC STAND-IN for help-menu.js of the app.
 * - [data-js="app-menu"]  the ⋮ button. From md: menu button pattern (click opens the menu and moves focus to the first row,
 *   arrows wrap, Home/End, Esc or a click outside closes and returns focus to the button). Below md it leads to the
 *   phone menu sheet page named in data-wn-sheet (in the app: the help sheet).
 * - The keyboard shortcuts row closes the menu, then the base shortcuts.js opens the shortcuts dialog.
 */
(() => {
  const button = document.querySelector('[data-js="app-menu"]');
  const menu = document.getElementById('app-menu');
  if (!button || !menu) return;
  const phone = window.matchMedia('(max-width: 47.99rem)');
  const items = () => [...menu.querySelectorAll('[role="menuitem"]')];

  function setMenu(open, focus = true) {
    menu.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
    if (open) {
      if (focus && items()[0]) items()[0].focus();
    } else if (focus) {
      button.focus();
    }
  }

  button.addEventListener('click', () => {
    if (phone.matches && button.dataset.wnSheet) {
      window.location.assign(button.dataset.wnSheet);
      return;
    }
    setMenu(menu.hidden);
  });

  document.addEventListener('click', (e) => {
    if (!menu.hidden && !e.target.closest('.rd-help')) setMenu(false, false);
  });
  menu.addEventListener('click', (e) => {
    if (e.target.closest('[data-js="shortcuts-open"]')) setMenu(false, false);
  });
  menu.addEventListener('keydown', (e) => {
    const list = items();
    const i = list.indexOf(document.activeElement);
    let next = null;
    if (e.key === 'ArrowDown') next = list[(i + 1) % list.length];
    if (e.key === 'ArrowUp') next = list[(i - 1 + list.length) % list.length];
    if (e.key === 'Home') next = list[0];
    if (e.key === 'End') next = list[list.length - 1];
    if (next) {
      e.preventDefault();
      next.focus();
    }
    if (e.key === 'Escape') {
      e.preventDefault();
      setMenu(false);
    }
  });
})();
