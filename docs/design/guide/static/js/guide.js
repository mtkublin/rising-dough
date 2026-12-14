/*
 * Guide behaviour for the entry points (slice a):
 * - [data-guide-dismiss="<selector>"]: removes the element (Today notice "not now").
 * - .g-overlay[data-guide-leave="<url>"]: Esc or a click outside the dialog is the same as its ✕, it
 *   leaves for that page (Meet Levi: starter_welcomed stays unset; welcome: counts as later).
 * - dialog[data-guide-open]: opened on load (the shortcuts sheet board).
 * - [data-guide-pause] collapses the card to the pill, the pill restores it.
 * - [data-guide-dialog] on <body> while a dialog is open drives the card-aside / pill rule in CSS.
 */
(() => {
  document.querySelectorAll('dialog[data-guide-open]').forEach((dialog) => dialog.showModal());

  document.addEventListener('click', (event) => {
    const dismiss = event.target.closest('[data-guide-dismiss]');
    if (dismiss) {
      event.preventDefault();
      const target = document.querySelector(dismiss.dataset.guideDismiss);
      if (target) target.remove();
      return;
    }
    const pause = event.target.closest('[data-guide-pause]');
    if (pause) {
      const card = pause.closest('.g-card');
      const pill = document.querySelector('.g-pill[data-guide-pill]');
      if (card) card.hidden = true;
      if (pill) pill.classList.add('g-pill--shown');
      return;
    }
    const pill = event.target.closest('.g-pill[data-guide-pill]');
    if (pill) {
      pill.classList.remove('g-pill--shown');
      const card = document.querySelector('.g-card[hidden]');
      if (card) card.hidden = false;
    }
  });

  const overlay = document.querySelector('.g-overlay[data-guide-leave]');
  if (overlay) {
    const leave = () => window.location.assign(overlay.dataset.guideLeave);
    document.addEventListener('keydown', (event) => {
      if (event.key === 'Escape') leave();
    });
    overlay.addEventListener('click', (event) => {
      if (event.target === overlay) leave();
    });
    const first = overlay.querySelector('.rd-btn--primary, a, button');
    if (first) first.focus({ preventScroll: true, focusVisible: false });
  }
})();
