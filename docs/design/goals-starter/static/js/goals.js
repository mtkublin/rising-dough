/*
 * STATIC STAND-IN FOR THE SERVER (goals dialogs). Delete this file when the templates are wired to FastAPI + HTMX.
 *
 * The goal dialogs are pages (one state each); this script plays the server's part for the few controls that change a
 * dialog in place:
 * - [data-gquick] (quick fix): fills the permitted amount, clears the field error and enables the primary button.
 * - An amount field with an error: typing above the permitted amount (from the error text) brings the error back and
 *   disables the primary; a valid amount clears it.
 * - [data-gnext] (the disabled primary): once enabled it goes on to that page.
 * - Account listbox options: pick one, the field shows it and the list closes.
 * - Colour swatches and "default colour": one pressed at a time, the preview takes the colour.
 * - [data-gvalidate]: the new goal's primary goes to the errors page when the name is empty.
 */
(() => {
  const parse = (text) => Number.parseFloat(String(text).replace(/,/g, ''));

  function setInvalid(field, invalid, message) {
    const control = field.querySelector('input');
    const id = control ? control.id : '';
    let error = field.querySelector('.rd-gfield__error');
    field.classList.toggle('is-invalid', invalid);
    if (control) {
      if (invalid) control.setAttribute('aria-invalid', 'true');
      else control.removeAttribute('aria-invalid');
    }
    if (invalid && message) {
      if (!error) {
        error = document.createElement('span');
        error.className = 'rd-gfield__error';
        error.id = `${id}-e`;
        field.append(error);
      }
      error.textContent = message;
    } else if (!invalid && error) {
      error.remove();
    }
  }

  function setPrimary(dialog, enabled) {
    const primary = dialog.querySelector('[data-gnext]');
    if (!primary) return;
    primary.disabled = !enabled;
    primary.classList.toggle('rd-btn--primary', enabled);
    const quick = dialog.querySelector('[data-gquick]');
    if (quick) quick.closest('.rd-actions').hidden = enabled;
  }

  function initAmount(dialog) {
    const field = dialog.querySelector('.rd-gfield.is-invalid');
    const error = field && field.querySelector('.rd-gfield__error');
    if (!field || !error) return;
    const max = parse((error.textContent.match(/Only ([\d,.]+)/) || [])[1]);
    if (Number.isNaN(max)) return;
    const message = error.textContent;
    field.dataset.gmax = String(max);
    field.querySelector('input').addEventListener('input', (event) => {
      const value = parse(event.target.value);
      const bad = !Number.isNaN(value) && value > max;
      setInvalid(field, bad, message);
      setPrimary(dialog, !bad && !Number.isNaN(value) && value > 0);
    });
  }

  document.addEventListener('click', (event) => {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    const quick = target.closest('[data-gquick]');
    if (quick) {
      const dialog = quick.closest('.rd-gdialog');
      const field = dialog.querySelector('.rd-gfield.is-invalid');
      if (field) {
        field.querySelector('input').value = quick.dataset.gquick;
        setInvalid(field, false);
      }
      setPrimary(dialog, true);
      return;
    }

    const next = target.closest('[data-gnext]');
    if (next && !next.disabled) {
      window.location.href = next.dataset.gnext;
      return;
    }

    const option = target.closest('.rd-goption');
    if (option) {
      const list = option.closest('.rd-glistbox');
      list.querySelectorAll('.rd-goption').forEach((o) => o.setAttribute('aria-selected', String(o === option)));
      const field = list.closest('.rd-gfield');
      const input = field.querySelector('input');
      input.value = option.querySelector('strong').textContent;
      input.setAttribute('aria-expanded', 'false');
      list.hidden = true;
      return;
    }

    const swatch = target.closest('.rd-gswatch');
    const reset = target.closest('.rd-gcolour__default');
    if (swatch || reset) {
      const picker = (swatch || reset).closest('.rd-gcolour');
      picker.querySelectorAll('.rd-gswatch').forEach((s) => s.setAttribute('aria-pressed', String(s === swatch)));
      picker.querySelector('.rd-gcolour__default').setAttribute('aria-pressed', String(Boolean(reset)));
      const tag = picker.querySelector('.rd-goal-tag');
      if (tag) tag.setAttribute('data-goal-color', swatch ? swatch.dataset.goalColor : 'default');
      return;
    }

    const choice = target.closest('.rd-gchoice');
    if (choice) {
      choice.closest('.rd-gfieldset').querySelectorAll('.rd-gchoice').forEach((c) => c.setAttribute('data-gchosen', String(c === choice)));
    }

    const validate =target.closest('[data-gvalidate]');
    if (validate) {
      const name = document.querySelector(validate.dataset.gvalidate);
      if (name && !name.value.trim()) {
        event.preventDefault();
        window.location.href = validate.dataset.gerrorPage;
      }
    }
  });

  document.querySelectorAll('.rd-gdialog').forEach(initAmount);
})();
