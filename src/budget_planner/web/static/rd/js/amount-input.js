/*
 * Amount input: decimal keypad (inputmode="decimal" in markup), right-aligned (CSS),
 * accepts digits, one decimal separator and thousands commas. Selects the value on focus, except
 * the field a 422 answer swapped in (data-keep-caret): htmx refocuses it, the caret goes to the end
 * so the next keystroke appends. A 200 afford answer clears its invalid state (T-UR103).
 * It never formats or computes: the server returns the formatted value.
 */
(() => {
  document.addEventListener('focusin', (event) => {
    const input = event.target;
    if (input.matches && input.matches('[data-js="amount-input"]') && !input.readOnly) {
      /* select() also focuses the input (Chromium): when the user has moved on before the frame
         (tab, click, a fast fill), selecting would pull focus back and send the next field's text here. */
      window.requestAnimationFrame(() => {
        if (document.activeElement !== input) return;
        if (input.hasAttribute('data-keep-caret')) {
          input.setSelectionRange(input.value.length, input.value.length);
        } else {
          input.select();
        }
      });
    }
  });

  document.addEventListener('htmx:afterRequest', (event) => {
    const detail = event.detail || {};
    const path = detail.pathInfo && detail.pathInfo.requestPath;
    if (path !== '/today/afford' || !detail.xhr || detail.xhr.status !== 200) return;
    const input = document.getElementById('afford');
    if (!input) return;
    input.removeAttribute('aria-invalid');
    input.removeAttribute('aria-describedby');
    input.removeAttribute('data-keep-caret');
  });

  document.addEventListener('beforeinput', (event) => {
    const input = event.target;
    if (!input.matches || !input.matches('[data-js="amount-input"]')) return;
    if (event.inputType && event.inputType.startsWith('delete')) return;
    if (event.data && /[^\d.,\s]/.test(event.data)) event.preventDefault();
  });
})();
