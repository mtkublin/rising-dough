/*
 * Guide page tours, re-offer notice and help rows · behaviour of the controls the tours boards draw.
 * - [role=radio] (settings theme, starter, page tours, feedback type): the clicked option becomes the checked one.
 * - input[type=radio] in a candidate list: marks the picked row (data-picked).
 * - [data-tours-remove="<selector>"]: removes the closest matching row (restore, remove a passkey, sign out a session).
 * - [data-tours-toggle="<selector>"]: shows or hides the menu it names (the ⋮ row menu and the ? menu).
 * - [data-tours-go="<url>"]: a dialog's action button (add, link, send) goes to the page that follows it.
 * - [data-tours-reset]: "reset tours" clears the seen count in the same box.
 * The card's got it and close, and the notice's not now, are guide.js ([data-guide-dismiss]).
 */
(() => {
  document.addEventListener('click', (event) => {
    const radio = event.target.closest('[role="radio"]');
    if (radio) {
      const group = radio.closest('[role="radiogroup"]');
      if (group) {
        group.querySelectorAll('[role="radio"]').forEach((o) => {
          o.setAttribute('aria-checked', o === radio ? 'true' : 'false');
        });
      }
      return;
    }
    const cand = event.target.closest('input[type="radio"]');
    if (cand) {
      const label = cand.closest('label');
      document.querySelectorAll('label[data-picked]').forEach((l) => l.removeAttribute('data-picked'));
      if (label) label.setAttribute('data-picked', '');
      return;
    }
    const go = event.target.closest('[data-tours-go]');
    if (go) {
      window.location.assign(go.dataset.toursGo);
      return;
    }
    const remove = event.target.closest('[data-tours-remove]');
    if (remove) {
      const row = remove.closest(remove.dataset.toursRemove);
      if (row) row.remove();
      return;
    }
    const toggle = event.target.closest('[data-tours-toggle]');
    if (toggle) {
      const menu = document.querySelector(toggle.dataset.toursToggle);
      if (menu) {
        menu.hidden = !menu.hidden;
        toggle.setAttribute('aria-expanded', menu.hidden ? 'false' : 'true');
      }
      return;
    }
    const reset = event.target.closest('[data-tours-reset]');
    if (reset) {
      const box = reset.closest('.b-box') || document;
      const line = Array.from(box.querySelectorAll('span')).find((s) => /^tours seen/.test(s.textContent));
      if (line) line.textContent = line.textContent.replace(/\d+ of/, '0 of');
      reset.setAttribute('aria-disabled', 'true');
    }
  });
})();
