/*
 * Ledger page (T-UR09): a saved entry announces `ledger-stale` (HX-Trigger). The page refetches its
 * table region itself; the dialog that sent the save sits in #modal-root and answers with no body
 * (HX-Reswap none), so it is closed here. Errors answer 422 without the event and keep the dialog open.
 */
(() => {
  document.addEventListener('ledger-stale', () => {
    const open = document.querySelector('#modal-root dialog[open]');
    if (open) open.close('cancel');
  });

  /*
   * Back and Forward: htmx restores the page from an innerHTML snapshot, which keeps the markup but not
   * what the user typed or chose, so the filter fields would not match the restored URL and table (and
   * the next change would drop the hidden filter). The URL is the source of truth (the server pushes the
   * canonical /ledger?... URL on each filter change), so the fields are set back from it. Re-fetching on
   * every restore (hx-history="false") would cost a request per Back and flash the page; this does not.
   */
  document.addEventListener('htmx:historyRestore', () => {
    const form = document.getElementById('ledger-filters');
    if (!form) return;
    const params = new URLSearchParams(window.location.search);
    form.querySelectorAll('select[name], input[name]').forEach((field) => {
      if (field.name === 'view' || field.type === 'hidden') return;
      field.value = params.get(field.name) || '';
    });
  });

  /*
   * Paid-by picker (T-LU19): [ link ] is aria-disabled (the design system's disabled button) until a
   * payment is picked, and again when a search swaps the list; the server still answers a submit with
   * no pick by the visible "Pick the payment to link." alert.
   */
  const syncLink = () => {
    const button = document.getElementById('paid-by-link');
    if (!button) return;
    const picked = document.querySelector('#paid-by-dialog input[name="txn_id"]:checked');
    button.setAttribute('aria-disabled', picked ? 'false' : 'true');
  };
  document.addEventListener('change', (event) => {
    if (event.target instanceof Element && event.target.matches('#paid-by-dialog input[name="txn_id"]')) syncLink();
  });
  document.addEventListener('htmx:load', syncLink);
  document.addEventListener('click', (event) => {
    const button = event.target instanceof Element ? event.target.closest('#paid-by-link') : null;
    if (button && button.getAttribute('aria-disabled') === 'true') event.preventDefault();
  });

  /* A saved planned entry moves Upcoming to its period with ?focus=p-<id> (#773): bring its row into view once. */
  const focusSaved = () => {
    const url = new URL(window.location.href);
    const id = url.searchParams.get('focus');
    if (!id) return;
    const row = document.querySelector(`[data-focus-id="${CSS.escape(id)}"]`);
    if (row) row.scrollIntoView({ block: 'center', behavior: 'auto' });
    url.searchParams.delete('focus'); // once only: later swaps must not scroll back
    window.history.replaceState(window.history.state, '', url);
  };
  document.addEventListener('htmx:afterSettle', focusSaved);
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', focusSaved);
  else focusSaved();
})();
