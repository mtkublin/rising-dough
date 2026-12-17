/*
 * App glue for the override dialog opened as a plain page (T-UR84); not part of the vendored handoff.
 * Opens the dialog rendered in the page body as a modal once scripts run.
 */
(() => {
  const open = () => {
    const dialog = document.querySelector('.rd-override-page dialog');
    if (dialog && window.RD && window.RD.dialog) window.RD.dialog.open(dialog);
  };
  // the dialog module is loaded by boot.js after `load`: open once it has signalled rd:ready
  if (window.RD && window.RD.ready) open();
  else document.addEventListener('rd:ready', open, { once: true });
})();
