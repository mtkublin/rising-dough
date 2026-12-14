/*
 * Header ⋮ menu (#682). STATIC STAND-IN for help-menu.js of the app.
 * - [data-js="app-menu"]  the ⋮ button. From md: menu button pattern (click opens the menu and moves focus to the first row,
 *   arrows wrap, Home/End, Esc or a click outside closes and returns focus to the button). Below md: opens the sheet.
 *   768-1023 px: the menu aligns to the button's left edge (.rd-help__menu--start).
 * - The sheet is a native <dialog id="app-sheet">; its close (x, Esc, scrim) returns focus to the button, and on the
 *   sheet page ([data-sf-home]) goes back to the phone header page.
 * - The ? key (shortcuts.js) still opens keyboard shortcuts, and the shortcuts row closes the menu first.
 */
(() => {
  const button = document.querySelector('[data-js="app-menu"]');
  const menu = document.getElementById('app-menu');
  const sheet = document.getElementById('app-sheet');
  if (!button) return;
  const phone = window.matchMedia('(max-width: 47.99rem)');
  const items = () => (menu ? [...menu.querySelectorAll('[role="menuitem"]')] : []);

  function setMenu(open, focus = true) {
    if (!menu) return;
    menu.hidden = !open;
    button.setAttribute('aria-expanded', String(open));
    if (open) {
      const w = window.innerWidth;
      menu.classList.toggle('rd-help__menu--start', w >= 768 && w < 1024);
      if (focus && items()[0]) items()[0].focus();
    } else if (focus) {
      button.focus();
    }
  }

  button.addEventListener('click', () => {
    if (phone.matches && sheet) {
      sheet.showModal();
      button.setAttribute('aria-expanded', 'true');
      return;
    }
    setMenu(menu.hidden);
  });

  if (sheet) {
    sheet.addEventListener('close', () => {
      button.setAttribute('aria-expanded', 'false');
      const home = sheet.dataset.sfHome;
      if (home) window.location.assign(home);
      else button.focus();
    });
  }

  if (menu) {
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
  }

  document.querySelectorAll('#app-sheet [data-js="shortcuts-open"]').forEach((el) => {
    el.addEventListener('click', () => {
      if (sheet && sheet.open && !sheet.dataset.sfHome) sheet.close();
    });
  });
})();
