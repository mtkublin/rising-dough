/*
 * What's new dialog (#715): Esc, the band close and a scrim click mean `got it`.
 * dialog.js only closes the native <dialog>; this posts the dialog's own `got it` form
 * (POST /whats-new/seen) once it closed, so the banner does not come back. Focus return stays
 * with dialog.js. The `got it` button submits the form itself, so the flag below keeps one post.
 * `close` does not bubble: a capture listener on document sees it.
 */
(() => {
  document.addEventListener('close', (event) => {
    const dialog = event.target;
    if (!(dialog instanceof HTMLDialogElement) || dialog.id !== 'dlg-whats-new') return;
    const form = dialog.querySelector('form');
    if (!form || form.dataset.submitted) return;
    form.dataset.submitted = '1';
    form.requestSubmit();
  }, true);
  document.addEventListener('submit', (event) => {
    const form = event.target;
    if (form instanceof HTMLFormElement && form.closest('#dlg-whats-new')) form.dataset.submitted = '1';
  }, true);
})();
