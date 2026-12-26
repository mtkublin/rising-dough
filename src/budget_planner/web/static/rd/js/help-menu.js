/*
 * Header ⋮ menu (T-FB20, T-MT82, requirements 17). The ? key still opens the shortcut sheet (shortcuts.js).
 * >= 768 px: menu button pattern. Click opens the menu under the ⋮, focus goes to the first row, arrows wrap,
 * Home/End jump, Esc or an outside click closes and returns focus to the ⋮.
 * < 768 px: the ⋮ opens the menu sheet (a bottom dialog, caption MENU, same rows).
 * "send feedback" [data-js="feedback-open"] closes the menu or sheet and opens #feedback; "keyboard shortcuts"
 * is opened by shortcuts.js. The f key reaches the same row through aria-keyshortcuts (shortcuts.js).
 */
(() => {
  const phone = window.matchMedia('(max-width: 47.99rem)');
  const button = () => document.querySelector('[data-js="help-menu"]');
  const menu = () => document.getElementById('help-menu');
  const sheet = () => document.getElementById('help-sheet');
  const rows = () => [...menu().querySelectorAll('[role="menuitem"]')];

  function anchor() {
    const pop = menu();
    pop.classList.remove('rd-help__menu--start');
    const edge = document.querySelector('.rd-topbar').getBoundingClientRect().left;
    if (pop.getBoundingClientRect().left < edge) pop.classList.add('rd-help__menu--start');
  }

  window.addEventListener('resize', () => {
    const pop = menu();
    if (pop && !pop.hidden) anchor();
  });

  function setMenu(open, focus = true) {
    const btn = button();
    const pop = menu();
    if (!btn || !pop) return;
    pop.hidden = !open;
    // right-aligned under the ⋮; when the header wraps (768-1023) the ⋮ sits near the left edge and the menu
    // would leave the viewport, so it aligns to the ⋮ left edge instead (T-FB30)
    if (open) anchor();
    btn.setAttribute('aria-expanded', String(open));
    btn.classList.toggle('is-open', open);
    if (open && focus && rows()[0]) rows()[0].focus();
    if (!open && focus) btn.focus();
  }

  document.addEventListener('click', (event) => {
    const btn = button();
    const pop = menu();
    if (btn && btn.contains(event.target)) {
      if (phone.matches && sheet()) {
        sheet().showModal();
        btn.classList.add('is-open');
        btn.setAttribute('aria-expanded', 'true');
      } else if (pop) {
        setMenu(pop.hidden);
      }
      return;
    }
    if (event.target.closest('[data-guide-tour]')) { // "tour this page": htmx swaps the card; the menu or sheet closes (T-UG17)
      sessionStorage.setItem('guide-focus-card', '1'); // guide.js focuses the card title once it arrives (#763)
      if (pop && !pop.hidden) setMenu(false, false);
      if (sheet() && sheet().open) sheet().close();
      return;
    }
    if (event.target.closest('[data-js="shortcuts-open"], [data-js="feedback-open"]')) {
      if (pop && !pop.hidden) setMenu(false, false);
      if (sheet() && sheet().open) sheet().close();
      if (event.target.closest('[data-js="feedback-open"]')) {
        event.preventDefault(); // the settings link is href="#feedback": focus goes to the title, not the dialog
        // feedback.js opens it with the focus on the title; a bare showModal() is the fallback
        const feedback = document.getElementById('feedback');
        if (window.RD && window.RD.feedback) window.RD.feedback.open();
        else if (feedback && !feedback.open) feedback.showModal();
      }
      return;
    }
    if (pop && !pop.hidden && !event.target.closest('.rd-help')) setMenu(false, false);
  });

  document.addEventListener('close', (event) => {
    if (event.target.id !== 'help-sheet') return;
    const btn = button();
    if (!btn) return;
    btn.classList.remove('is-open');
    btn.setAttribute('aria-expanded', 'false');
    if (!sessionStorage.getItem('guide-focus-card')) btn.focus(); // the tour card takes the focus (#763)
  }, true);

  document.addEventListener('keydown', (event) => {
    const pop = [menu(), sheet()].find((el) => el && !el.hidden && el.contains(event.target));
    if (!pop) return;
    const list = [...pop.querySelectorAll('[role="menuitem"]')];
    const i = list.indexOf(document.activeElement);
    let next = null;
    if (event.key === 'ArrowDown') next = list[(i + 1) % list.length];
    if (event.key === 'ArrowUp') next = list[(i - 1 + list.length) % list.length];
    if (event.key === 'Home') next = list[0];
    if (event.key === 'End') next = list[list.length - 1];
    if (next) {
      event.preventDefault();
      next.focus();
    }
    if (event.key === 'Escape' && pop === menu()) {
      event.preventDefault();
      setMenu(false);
    }
  });
})();
