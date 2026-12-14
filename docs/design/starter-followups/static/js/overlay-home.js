/*
 * A drawn overlay page goes back to the page it opens from. STATIC STAND-IN: in the app the overlay is a fragment
 * closed in place. [data-sf-home] on a <dialog> is the page to return to when the dialog closes (x, Esc, scrim).
 */
(() => {
  document.querySelectorAll('dialog[data-sf-home]:not(#app-sheet)').forEach((dialog) => {
    dialog.addEventListener('close', () => window.location.assign(dialog.dataset.sfHome));
  });
})();
