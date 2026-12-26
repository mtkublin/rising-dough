/*
 * Dialogs: native <dialog data-js="modal">.
 * - Any modal present in #modal-root on load or after an HTMX swap is opened with showModal().
 * - [data-js="dialog-close"] closes the nearest dialog; Esc is native.
 * - Focus returns to the element that opened it (the last focused element before showModal()), on Esc,
 *   close, submit and when an HTMX swap removes the dialog. If that trigger left the DOM, focus goes to
 *   #main (tabindex -1), never body.
 * - Tab / Shift+Tab wrap inside the open dialog (never reach the skip link or browser chrome).
 * Survives HTMX swaps: delegated listeners on document + init(root) re-run on htmx:load.
 */
(() => {
  const returnFocus = new WeakMap();
  const FOCUSABLE = 'a[href], button, input:not([type="hidden"]), select, textarea, [tabindex]:not([tabindex="-1"])';
  const tracked = new Set();

  function focusables(dialog) {
    return Array.from(dialog.querySelectorAll(FOCUSABLE)).filter(
      (el) => !el.disabled && el.getClientRects().length > 0 && getComputedStyle(el).visibility !== 'hidden',
    );
  }

  function restoreFocus(dialog) {
    tracked.delete(dialog);
    if (tracked.size === 0) removalWatcher.disconnect();
    const target = returnFocus.get(dialog);
    if (target && target.isConnected) target.focus();
    // Trigger gone or hidden (its menu closed): focus() was a no-op, so land on #main, never body.
    if (!target || document.activeElement !== target) {
      const main = document.getElementById('main');
      if (main) main.focus({ preventScroll: true });
    }
  }

  // A swap that replaces the dialog never fires "close": restore focus once it left the DOM.
  // The observer runs only while a dialog is open (connected in open(), disconnected when none is tracked).
  const removalWatcher = new MutationObserver(() => {
    Array.from(tracked).forEach((dialog) => {
      if (!dialog.isConnected) restoreFocus(dialog);
    });
  });

  function open(dialog) {
    if (dialog.open) return;
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    returnFocus.set(dialog, opener);
    tracked.add(dialog);
    removalWatcher.observe(document.documentElement, { childList: true, subtree: true });
    dialog.showModal();
    /* After a 422 focus goes to the first invalid field: the amount when it has an error, else the
       category picker's search button (its radios are not a sensible stop), else any aria-invalid. */
    const invalid = dialog.querySelector('input[aria-invalid="true"], select[aria-invalid="true"], textarea[aria-invalid="true"]')
      || dialog.querySelector('fieldset[aria-describedby] [data-js="combobox-open"]');
    const first = dialog.querySelector('[autofocus]')
      || invalid
      || dialog.querySelector('input:not([type="hidden"]):not([readonly]):not([type="radio"]):not([type="checkbox"]), select, textarea')
      || dialog.querySelector('button');
    if (first) first.focus({ preventScroll: true });
    /* Keep the focused invalid field and its error line in view (WebKit's focus scroll ignores scroll-margin). */
    if (first && first.getAttribute('aria-invalid') === 'true') {
      const errorId = (first.getAttribute('aria-describedby') || '').split(/\s+/).find((id) => id.endsWith('-error'));
      const error = errorId ? document.getElementById(errorId) : null;
      (error || first).scrollIntoView({ block: 'nearest' });
    }
  }

  function init(root = document) {
    root.querySelectorAll('dialog[data-js~="modal"]:not([data-ready])').forEach((dialog) => {
      dialog.dataset.ready = '';
      if (dialog.closest('#modal-root, #drawer-root')) open(dialog);
      dialog.addEventListener('close', () => restoreFocus(dialog));
      dialog.addEventListener('keydown', (event) => {
        if (event.key !== 'Tab') return;
        const items = focusables(dialog);
        if (items.length === 0) return;
        const first = items[0];
        const last = items[items.length - 1];
        const active = document.activeElement;
        if (event.shiftKey && (active === first || !dialog.contains(active))) {
          event.preventDefault();
          last.focus();
        } else if (!event.shiftKey && (active === last || !dialog.contains(active))) {
          event.preventDefault();
          first.focus();
        }
      });
    });
  }

  document.addEventListener('click', (event) => {
    const closer = event.target.closest('[data-js="dialog-close"]');
    if (closer) {
      const dialog = closer.closest('dialog');
      if (dialog) {
        event.preventDefault();
        dialog.close('cancel');
      }
      return;
    }
    // Click on the backdrop (outside the dialog box) closes sheets and dialogs.
    const dialog = event.target;
    if (dialog instanceof HTMLDialogElement && dialog.open) {
      const r = dialog.getBoundingClientRect();
      const inside = event.clientX >= r.left && event.clientX <= r.right && event.clientY >= r.top && event.clientY <= r.bottom;
      if (!inside) dialog.close('cancel');
    }
  });

  window.RD = window.RD || {};
  window.RD.dialog = { init, open };
  init();
  document.addEventListener('htmx:load', (e) => init(e.target));
})();
