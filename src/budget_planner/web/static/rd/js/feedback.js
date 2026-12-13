/*
 * Feedback dialog wiring (T-FB23, ADR-0182, requirements 17, spec docs/design/specs/feedback.md
 * "Behaviour" and "Responses to POST /feedback").
 *
 * - open        any showModal() of #feedback (help menu, `f`, tests) is seen through the `open` attribute:
 *               focus lands on the title. `openFeedback()` is exported for callers that want the same.
 * - type        the radios switch the placeholders (and the "tell us" line under details).
 * - where       the combobox over the shipped locations (rendered in #fb-where-lb): typing filters, arrows move,
 *               Enter picks, Esc closes the list only; the registry key goes into the hidden `location` field.
 *               Below 768 px the same list opens as the where sheet (#fb-where-sheet).
 * - send        [ send ] and Cmd/Ctrl+Enter: validate, `prepare` (snapshot), one POST /feedback at a time,
 *               then 201 (toast), 422 (messages under the fields), 413/429/5xx/timeout/offline (alert line).
 * - close       Esc and the x: with anything typed the "Discard this report?" confirm opens first.
 * The draft lives only in the form (memory): nothing is written to web storage.
 */
// the snapshot module is imported with this file's ?v= query so a release never reuses a cached copy (T-FB30)
const SNAPSHOT_MODULE = `./feedback-snapshot.js${new URL(import.meta.url).search}`;

const TIMEOUT_MS = 30000;
const SENT_VIEW = '/settings/feedback';
const COPY = {
  bug: {
    title: 'e.g. Budget bar doesn’t move after an edit',
    details: 'What you did, what you expected, and what happened instead.',
    noDetails: 'Tell us what happened.',
    sent: '● Sent. Thanks for the report.',
  },
  feature: {
    title: 'e.g. Split one payment across two categories',
    details: 'What you are trying to do, and what gets in the way today.',
    noDetails: 'Tell us what would help.',
    sent: '● Sent. Thanks for the idea.',
  },
};
const LINES = {
  failed: 'Couldn’t send. Your report is still here.',
  offline: 'You’re offline. Your report is still here.',
  tooMany: 'Too many reports at once. Try again in a minute.',
};
const FIELD_OF = { title: 'fb-title', details: 'fb-desc', location: 'fb-where' };

const dlg = document.getElementById('feedback');
const form = dlg?.querySelector('form') ?? null;
const discard = document.getElementById('fb-discard');
const phone = window.matchMedia('(max-width: 47.99rem)');

/** Open the feedback dialog (focus on the title); a no-op when it is already open. */
export function openFeedback() {
  if (!dlg || dlg.open) return;
  dlg.showModal();
  focusTitle();
}

function focusTitle() {
  form?.querySelector('#fb-title')?.focus({ preventScroll: true });
}

window.RD = window.RD || {};
window.RD.feedback = { open: openFeedback }; // help-menu.js and the `f` key call this

if (dlg && form) wire(dlg, form);
// lazy.js loads this module when the dialog opens, so it is already open here (T-MT86)
if (dlg?.open) focusTitle();

function wire(dialog, f) {
  const q = (sel) => f.querySelector(sel);
  const titleEl = q('#fb-title');
  const descEl = q('#fb-desc');
  const whereEl = q('#fb-where');
  const locationEl = f.elements.namedItem('location');
  const attachEl = q('#fb-attach');
  const sendBtn = q('[data-js="fb-send"]');
  const alertEl = q('.rd-fb-alert');
  const alertText = alertEl?.querySelector('[data-js="fb-alert-text"]');
  const retryBtn = alertEl?.querySelector('[data-js="fb-retry"]');
  const START_KEY = locationEl.value;
  const START_LABEL = whereEl.value;
  const typeOf = () => (q('input[name="type"]:checked') || { value: 'bug' }).value;
  let inFlight = false;

  /* ── open: focus on the title, whoever opened it ── */
  new MutationObserver(() => {
    if (dialog.open) focusTitle();
  }).observe(dialog, { attributes: true, attributeFilter: ['open'] });

  /* ── dirty / close / discard ── */
  const dirty = () => Boolean(
    titleEl.value.trim() || descEl.value.trim() || typeOf() !== 'bug'
    || locationEl.value !== START_KEY || attachEl.checked,
  );

  function reset() {
    f.reset();
    locationEl.value = START_KEY;
    whereEl.value = START_LABEL;
    for (const id of ['fb-title', 'fb-where', 'fb-desc']) fieldError(id, '');
    setAlert('');
    applyType();
    attachEl.dispatchEvent(new Event('change'));
  }

  function requestClose() {
    if (inFlight) return;
    if (!dirty() || !discard) {
      dialog.close();
      return;
    }
    discard.showModal();
    discard.querySelector('[data-fb-default]')?.focus();
  }

  dialog.querySelector('[data-js="fb-close"]')?.addEventListener('click', (e) => {
    e.preventDefault();
    requestClose();
  });
  dialog.addEventListener('cancel', (e) => {
    e.preventDefault();
    if (listOpen()) closeList();
    else requestClose();
  });
  const outside = (e) => {
    const r = dialog.getBoundingClientRect();
    return e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom;
  };
  let downOnBackdrop = false;
  dialog.addEventListener('mousedown', (e) => {
    downOnBackdrop = e.target === dialog && outside(e);
  });
  dialog.addEventListener('click', (e) => {
    if (e.target !== dialog) return;
    const started = downOnBackdrop;
    downOnBackdrop = false;
    e.stopPropagation(); // dialog.js would close it without the discard question
    if (outside(e) && started) requestClose();
  });
  if (discard) {
    discard.querySelector('[data-js="fb-keep"]')?.addEventListener('click', (e) => {
      e.preventDefault();
      discard.close();
    });
    discard.addEventListener('close', () => {
      if (dialog.open) focusTitle();
    });
    discard.querySelector('[data-js="fb-discard"]')?.addEventListener('click', (e) => {
      e.preventDefault();
      discard.close();
      reset();
      dialog.close();
    });
  }

  /* ── type ── */
  function applyType() {
    const copy = COPY[typeOf()];
    titleEl.placeholder = copy.title;
    descEl.placeholder = copy.details;
    const err = q('#fb-desc-err');
    const other = Object.values(COPY).some((c) => err && !err.hidden && err.textContent === `▲ ${c.noDetails}`);
    if (other) err.textContent = `▲ ${copy.noDetails}`;
  }
  f.querySelectorAll('input[name="type"]').forEach((r) => r.addEventListener('change', applyType));

  /* ── where combobox ── */
  const list = q('#fb-where-lb');
  const sheet = document.getElementById('fb-where-sheet');
  const sheetQ = document.getElementById('fb-where-q');
  const sheetList = document.getElementById('fb-where-lb-sheet');
  const caret = whereEl.parentElement.querySelector('.rd-fb-where__caret');
  const ENTRIES = [...list.querySelectorAll('.rd-option')].map((li) => ({
    key: li.dataset.value,
    label: li.dataset.label,
    group: (() => {
      let el = li.previousElementSibling;
      while (el && !el.classList.contains('rd-listbox__group')) el = el.previousElementSibling;
      return el ? el.textContent : '';
    })(),
  }));
  let active = 0;
  let skipOpen = false;
  let sheetLabel = '';
  const listOpen = () => !list.hidden;

  const found = (query) => {
    const n = query.trim().toLowerCase();
    return ENTRIES.filter((e) => !n || e.label.toLowerCase().includes(n));
  };

  function paint(target, query, prefix) {
    const rows = found(query);
    target.replaceChildren();
    if (!rows.length) {
      const li = document.createElement('li');
      li.className = 'rd-listbox__empty';
      li.setAttribute('role', 'presentation');
      li.textContent = `Nothing matches “${query.trim()}”. Pick “not sure · somewhere else”.`;
      target.append(li);
      return;
    }
    let group = '';
    rows.forEach((e, i) => {
      if (e.group !== group) {
        group = e.group;
        const g = document.createElement('li');
        g.className = 'rd-listbox__group rd-caption';
        g.setAttribute('role', 'presentation');
        g.textContent = group;
        target.append(g);
      }
      const li = document.createElement('li');
      li.className = 'rd-option';
      li.id = `${prefix}${e.key}`;
      li.setAttribute('role', 'option');
      li.dataset.value = e.key;
      li.dataset.label = e.label;
      li.setAttribute('aria-selected', String(i === active));
      const span = document.createElement('span');
      const needle = query.trim();
      const at = needle ? e.label.toLowerCase().indexOf(needle.toLowerCase()) : -1;
      if (at >= 0) {
        const mark = document.createElement('mark');
        mark.textContent = e.label.slice(at, at + needle.length);
        span.append(e.label.slice(0, at), mark, e.label.slice(at + needle.length));
      } else {
        span.textContent = e.label;
      }
      li.append(span);
      target.append(li);
    });
  }

  function select(target, input, index) {
    const opts = [...target.querySelectorAll('.rd-option')];
    active = opts.length ? (index + opts.length) % opts.length : 0;
    opts.forEach((o, i) => o.setAttribute('aria-selected', String(i === active)));
    const current = opts[active];
    if (current) {
      input.setAttribute('aria-activedescendant', current.id);
      current.scrollIntoView({ block: 'nearest' });
    }
  }

  function openList() {
    active = 0;
    paint(list, whereEl.value === START_LABEL || locationEl.value ? '' : whereEl.value, 'fb-opt-');
    list.hidden = false;
    whereEl.setAttribute('aria-expanded', 'true');
    if (caret) caret.textContent = '▴';
    select(list, whereEl, 0);
  }

  function closeList() {
    list.hidden = true;
    whereEl.setAttribute('aria-expanded', 'false');
    whereEl.removeAttribute('aria-activedescendant');
    if (caret) caret.textContent = '▾';
  }

  function pick(key, label) {
    locationEl.value = key;
    whereEl.value = label;
    sheetLabel = label;
    fieldError('fb-where', '');
    closeList();
  }

  const entryByLabel = (label) => ENTRIES.find((e) => e.label.toLowerCase() === label.trim().toLowerCase());

  function openWhere() {
    if (skipOpen) return;
    if (phone.matches && sheet) {
      active = 0;
      sheetQ.value = '';
      sheetLabel = whereEl.value;
      paint(sheetList, '', 'fb-wopt-');
      // the form behind shows the field as the open combobox (where-open.p390): expanded, ▴, the query
      whereEl.setAttribute('aria-expanded', 'true');
      if (caret) caret.textContent = '▴';
      sheet.showModal();
      sheetQ.focus();
      select(sheetList, sheetQ, 0);
    } else if (!listOpen()) {
      openList();
    }
  }

  // the phone sheet is modal: Tab-focusing the field must not open it, only a deliberate act
  whereEl.addEventListener('focus', () => {
    if (!phone.matches) openWhere();
  });
  whereEl.addEventListener('click', openWhere);
  whereEl.addEventListener('input', () => {
    const exact = entryByLabel(whereEl.value);
    locationEl.value = exact ? exact.key : '';
    if (phone.matches && sheet) return;
    active = 0;
    paint(list, whereEl.value, 'fb-opt-');
    list.hidden = false;
    whereEl.setAttribute('aria-expanded', 'true');
    select(list, whereEl, 0);
  });
  whereEl.addEventListener('keydown', (e) => {
    const opts = [...list.querySelectorAll('.rd-option')];
    if (phone.matches && sheet && (e.key === 'ArrowDown' || e.key === 'Enter' || e.key === ' ')) {
      e.preventDefault();
      openWhere();
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      if (!listOpen()) openList();
      else select(list, whereEl, active + (e.key === 'ArrowDown' ? 1 : -1));
    } else if (e.key === 'Enter' && listOpen() && !(e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      e.stopPropagation();
      const o = opts[active];
      if (o) pick(o.dataset.value, o.dataset.label);
    }
  });
  list.addEventListener('mousedown', (e) => {
    const li = e.target.closest('.rd-option');
    if (!li) return;
    e.preventDefault();
    pick(li.dataset.value, li.dataset.label);
    whereEl.focus();
  });
  document.addEventListener('mousedown', (e) => {
    if (listOpen() && !e.target.closest('#fb-where-lb, #fb-where')) closeList();
  });
  whereEl.addEventListener('blur', () => {
    if (!listOpen()) return;
    // a click on an option runs mousedown first (it prevents this blur); Tab away closes the list
    closeList();
  });

  if (sheet && sheetQ && sheetList) {
    const closeSheet = () => {
      skipOpen = true;
      sheet.close();
    };
    sheet.addEventListener('cancel', () => {
      skipOpen = true;
    });
    sheet.addEventListener('close', () => {
      whereEl.value = sheetLabel;
      whereEl.setAttribute('aria-expanded', 'false');
      if (caret) caret.textContent = '▾';
      skipOpen = true;
      whereEl.focus({ preventScroll: true });
      skipOpen = false;
    });
    sheetQ.addEventListener('input', () => {
      whereEl.value = sheetQ.value;
      active = 0;
      paint(sheetList, sheetQ.value, 'fb-wopt-');
      select(sheetList, sheetQ, 0);
    });
    sheetQ.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        select(sheetList, sheetQ, active + (e.key === 'ArrowDown' ? 1 : -1));
      } else if (e.key === 'Enter') {
        e.preventDefault();
        const o = sheetList.querySelectorAll('.rd-option')[active];
        if (o) {
          pick(o.dataset.value, o.dataset.label);
          closeSheet();
        }
      }
    });
    sheetList.addEventListener('click', (e) => {
      const li = e.target.closest('.rd-option');
      if (!li) return;
      pick(li.dataset.value, li.dataset.label);
      closeSheet();
    });
    sheet.querySelector('[data-js="fb-where-cancel"]')?.addEventListener('click', (e) => {
      e.preventDefault();
      closeSheet();
    });
  }

  /* ── messages ── */
  function fieldError(id, message) {
    const err = q(`#${id}-err`);
    const ctl = q(`#${id}`);
    if (!err) return;
    err.hidden = !message;
    err.textContent = message ? `▲ ${message}` : '';
    if (ctl) {
      if (message) ctl.setAttribute('aria-invalid', 'true');
      else ctl.removeAttribute('aria-invalid');
    }
  }

  function setAlert(message, { retry = false } = {}) {
    if (!alertEl) return;
    alertEl.hidden = !message;
    if (alertText) alertText.textContent = message ? `▲ ${message}` : '';
    if (retryBtn) retryBtn.hidden = !retry;
    if (message) alertEl.scrollIntoView({ block: 'nearest' });
  }

  /** Client check of the required fields; shows the messages and focuses the first. */
  function validate() {
    const messages = {
      'fb-title': titleEl.value.trim() ? '' : 'Add a short title.',
      'fb-where': locationEl.value ? '' : 'Pick where this happened.',
      'fb-desc': descEl.value.trim() ? '' : COPY[typeOf()].noDetails,
    };
    for (const [id, message] of Object.entries(messages)) fieldError(id, message);
    const first = Object.entries(messages).find(([, message]) => message);
    if (first) q(`#${first[0]}`).focus();
    return !first;
  }

  /* ── send ── */
  function setBusy(busy) {
    inFlight = busy;
    if (busy) f.setAttribute('aria-busy', 'true');
    else f.removeAttribute('aria-busy');
    f.querySelectorAll('input, textarea').forEach((el) => {
      if (el.type === 'checkbox') el.disabled = busy;
      else if (el.type !== 'radio' && el.type !== 'hidden') el.readOnly = busy;
    });
    f.querySelectorAll('.rd-field').forEach((el) => el.classList.toggle('is-disabled', busy));
    if (busy) sendBtn.setAttribute('aria-disabled', 'true');
    else sendBtn.removeAttribute('aria-disabled');
    sendBtn.replaceChildren();
    if (!busy) {
      sendBtn.textContent = '[ send ]';
      return;
    }
    const span = document.createElement('span');
    span.className = 'rd-fb-sending';
    const dots = document.createElement('span');
    dots.className = 'rd-fb-dots';
    dots.setAttribute('aria-hidden', 'true');
    dots.textContent = '···';
    span.append('[ sending ', dots, ' ]');
    sendBtn.append(span);
  }

  function sentToast(type) {
    const root = document.getElementById('toast-root');
    if (!root) return;
    const toast = document.createElement('div');
    toast.className = 'rd-toast rd-toast--action';
    toast.setAttribute('role', 'status');
    toast.dataset.js = 'toast';
    const text = document.createElement('span');
    text.textContent = COPY[type].sent;
    const view = document.createElement('a');
    view.className = 'rd-toast__action';
    view.href = SENT_VIEW;
    view.textContent = 'view';
    toast.append(text, view);
    root.append(toast);
    window.RD?.toast?.arm(toast);
  }

  function showErrors(errors) {
    let first = null;
    for (const [key, message] of Object.entries(errors)) {
      const id = FIELD_OF[key];
      if (!id) continue;
      fieldError(id, message);
      first ??= id;
    }
    if (first) {
      q(`#${first}`).focus();
      return;
    }
    // snapshot, type or form: the server's own words; 422 and 413 never offer a retry (it would resend the same thing)
    const text = errors.snapshot || errors.type || errors.form;
    setAlert(text || LINES.failed);
  }

  async function post(body) {
    const token = window.budgetCsrf?.token() || String(body.get('_csrf_token') || '');
    return fetch(f.getAttribute('action') || '/feedback', {
      method: 'POST',
      body: new URLSearchParams(body),
      headers: { 'X-CSRF-Token': token, Accept: 'application/json' },
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  }

  async function send() {
    if (inFlight) return;
    setAlert('');
    if (!validate()) return;
    const type = typeOf();
    setBusy(true);
    try {
      const { prepare } = await import(SNAPSHOT_MODULE);
      if (!(await prepare(f))) return;
      const response = await post(new FormData(f));
      if (response.status === 201) {
        reset();
        dialog.close();
        sentToast(type);
      } else if (response.status === 422 || response.status === 413) {
        const data = await response.json().catch(() => ({}));
        showErrors(data.errors || {});
      } else if (response.status === 429) {
        setAlert(LINES.tooMany);
      } else {
        setAlert(LINES.failed, { retry: true });
      }
    } catch {
      // fetch rejects with a TypeError when the network is down; a timeout is an AbortError/TimeoutError
      setAlert(!navigator.onLine ? LINES.offline : LINES.failed, { retry: true });
    } finally {
      setBusy(false);
    }
  }

  f.addEventListener('submit', (e) => {
    e.preventDefault();
    send();
  });
  f.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      send();
    }
  });
  retryBtn?.addEventListener('click', (e) => {
    e.preventDefault();
    send();
  });
  applyType();
}
