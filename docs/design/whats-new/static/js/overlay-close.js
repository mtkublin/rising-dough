/*
 * The release-notes dialog and the phone sheet are drawn open on their own page. STATIC STAND-IN: in the app the dialog is a
 * modal <dialog> in #modal-root, closed in place (focus returns to the control that opened it). Here Esc and a click on the
 * scrim follow the dialog's close link ([data-wn-close], the band ✕ or [ got it ]) to the page with the dialog gone.
 */
(() => {
  const root = document.querySelector('[data-wn-overlay]');
  if (!root) return;
  const closer = root.querySelector('a[data-wn-close]');
  if (!closer) return;
  const close = () => window.location.assign(closer.href);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && !document.querySelector('dialog[open]')) close();
  });
  const scrim = root.querySelector('.wn-scrim');
  if (scrim) scrim.addEventListener('click', close);
})();
