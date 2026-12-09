/* Disclosure buttons ([data-js="expand"]): toggle aria-expanded and the controlled element's hidden. */
(() => {
  const setOpen = (button, open) => {
    const target = document.getElementById(button.getAttribute('aria-controls'));
    button.setAttribute('aria-expanded', String(open));
    button.setAttribute('aria-label', open ? 'Hide formula and overrides' : 'Show formula and overrides');
    if (target) target.hidden = !open;
  };

  document.addEventListener('click', (event) => {
    const button = event.target.closest('[data-js="expand"]');
    if (!button) return;
    setOpen(button, button.getAttribute('aria-expanded') !== 'true');
  });

  // A button that loads its panel (hx-get) fetches on every opening and not on closing (htmx
  // runs before this click handler, so aria-expanded is still the state before the click).
  document.addEventListener('htmx:beforeRequest', (event) => {
    const button = event.detail.elt;
    if (button.matches?.('[data-js="expand"]') && button.getAttribute('aria-expanded') === 'true') {
      event.preventDefault();
    }
  });

  // A failed load collapses the panel again, so the next click retries. app-toast.js clears isError
  // for HTTP errors (htmx:responseError never fires), so the outcome is read on htmx:afterRequest.
  document.addEventListener('htmx:afterRequest', (event) => {
    const { elt, xhr, successful } = event.detail;
    if (!elt.matches?.('[data-js="expand"]')) return;
    const status = xhr ? xhr.status : 0;
    if (!successful || status === 0 || status >= 400) setOpen(elt, false);
  });
  document.addEventListener('htmx:sendError', (event) => {
    const button = event.detail.elt;
    if (button.matches?.('[data-js="expand"]')) setOpen(button, false);
  });
})();
