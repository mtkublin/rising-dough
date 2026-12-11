/*
 * Feedback (T-FB05a): help menu, help sheet, the feedback dialog and its states.
 * STATIC STAND-IN: the pages are static, so this script plays the server's part just enough to click through:
 * a valid report goes to "sending" and then to the "sent" page. Delete it when the templates are wired (T-FB06).
 *
 * - [data-js="help-menu"]  the ? button. >= 768 px: menu button pattern (Enter/Space/click opens the menu, focus to the
 *   first item, arrows wrap, Home/End, Esc or an outside click closes and returns focus). < 768 px: opens the help sheet.
 * - f                      opens feedback ([data-js="feedback-open"]); ignored while typing or while a dialog is open.
 * - dialogs [data-js="fb-modal"] are opened on load with showModal(); data-fb-focus="title|where|none" picks the focus.
 * - [data-js="fb-close"]   the x and Esc: nothing typed closes (back to data-fb-home); anything typed asks first.
 * - type radios            is-on follows the checked input; placeholders and the no-details line follow the type.
 * - where combobox         the fixed key list: typing filters and underlines, arrows move, Enter picks, Esc closes the list.
 * - send                   validates; errors under the fields; valid: the form is disabled and the button shows sending.
 */
(() => {
  const WHERE = [
    ['TODAY', 'today · whole page', 'today'],
    ['TODAY', 'today · left to spend', 'today.hero'],
    ['TODAY', 'today · period bar', 'today.period'],
    ['TODAY', 'today · can i afford it?', 'today.afford'],
    ['TODAY', 'today · net worth', 'today.net_worth'],
    ['TODAY', 'today · upcoming', 'today.upcoming'],
    ['TODAY', 'today · goals card', 'today.goals'],
    ['TODAY', 'today · levi', 'today.starter'],
    ['LEDGER', 'ledger · actual', 'ledger.actual'],
    ['LEDGER', 'ledger · planned', 'ledger.planned'],
    ['LEDGER', 'ledger · recurring', 'ledger.recurring'],
    ['LEDGER', 'ledger · filters and search', 'ledger.filters'],
    ['LEDGER', 'ledger · recently deleted', 'ledger.recently_deleted'],
    ['PLAN', 'plan · budget', 'plan.budget'],
    ['PLAN', 'plan · year', 'plan.year'],
    ['PLAN', 'plan · forecast', 'plan.forecast'],
    ['PLAN', 'plan · analytics', 'plan.analytics'],
    ['PLAN', 'plan · goals', 'plan.goals'],
    ['PLAN', 'plan · goal detail', 'plan.goal_detail'],
    ['ACCOUNTS', 'accounts · list', 'accounts.list'],
    ['ACCOUNTS', 'accounts · reconcile', 'accounts.reconcile'],
    ['SETTINGS', 'settings · categories', 'settings.categories'],
    ['SETTINGS', 'settings · currency and fx', 'settings.currency_fx'],
    ['SETTINGS', 'settings · preferences', 'settings.preferences'],
    ['SETTINGS', 'settings · security', 'settings.security'],
    ['SETTINGS', 'settings · users', 'settings.users'],
    ['SETTINGS', 'settings · feedback', 'settings.feedback'],
    ['DIALOGS AND MENUS', 'new or edit entry', 'dialog.entry'],
    ['DIALOGS AND MENUS', 'recurring rule', 'dialog.recurring_rule'],
    ['DIALOGS AND MENUS', 'category picker', 'dialog.category_picker'],
    ['DIALOGS AND MENUS', 'new or edit account', 'dialog.account'],
    ['DIALOGS AND MENUS', 'goal dialogs', 'dialog.goal'],
    ['DIALOGS AND MENUS', 'keyboard shortcuts', 'dialog.shortcuts'],
    ['DIALOGS AND MENUS', 'row menu', 'menu.row'],
    ['EVERYWHERE', 'header and navigation', 'app.header'],
    ['EVERYWHERE', 'sign-in and invites', 'app.auth'],
    ['EVERYWHERE', 'levi drawer', 'app.starter_drawer'],
    ['EVERYWHERE', 'not sure · somewhere else', 'app.other'],
  ];
  const COPY = {
    bug: {
      title: 'e.g. Budget bar doesn’t move after an edit',
      details: 'What you did, what you expected, and what happened instead.',
      noDetails: 'Tell us what happened.',
      toast: '● Sent. Thanks for the report.',
    },
    feature: {
      title: 'e.g. Split one payment across two categories',
      details: 'What you are trying to do, and what gets in the way today.',
      noDetails: 'Tell us what would help.',
      toast: '● Sent. Thanks for the idea.',
    },
  };
  const phone = window.matchMedia('(max-width: 47.99rem)');
  const typing = (el) => el && el.closest && el.closest('input, textarea, select, [contenteditable="true"]');

  /* ── help menu and help sheet ── */
  const helpBtn = document.querySelector('[data-js="help-menu"]');
  const menu = document.getElementById('help-menu');
  const sheet = document.getElementById('help-sheet');
  const menuItems = () => (menu ? [...menu.querySelectorAll('[role="menuitem"]')] : []);

  function setMenu(open, focus = true) {
    if (!menu || !helpBtn) return;
    menu.hidden = !open;
    helpBtn.setAttribute('aria-expanded', String(open));
    helpBtn.classList.toggle('is-open', open);
    if (open && focus && menuItems()[0]) menuItems()[0].focus();
    if (!open && focus) helpBtn.focus();
  }

  if (helpBtn) {
    helpBtn.addEventListener('click', () => {
      if (phone.matches && sheet) {
        sheet.showModal();
        helpBtn.classList.add('is-open');
        helpBtn.setAttribute('aria-expanded', 'true');
        return;
      }
      setMenu(menu.hidden);
    });
  }
  if (sheet) {
    sheet.addEventListener('close', () => {
      if (!helpBtn) return;
      helpBtn.classList.remove('is-open');
      helpBtn.setAttribute('aria-expanded', 'false');
      helpBtn.focus();
    });
  }
  if (menu) {
    document.addEventListener('click', (e) => {
      if (!menu.hidden && !e.target.closest('.rd-help')) setMenu(false, false);
    });
    menu.addEventListener('keydown', (e) => {
      const list = menuItems();
      const i = list.indexOf(document.activeElement);
      let next = null;
      if (e.key === 'ArrowDown') next = list[(i + 1) % list.length];
      if (e.key === 'ArrowUp') next = list[(i - 1 + list.length) % list.length];
      if (e.key === 'Home') next = list[0];
      if (e.key === 'End') next = list[list.length - 1];
      if (next) {
        e.preventDefault();
        next.focus();
      }
      if (e.key === 'Escape') {
        e.preventDefault();
        setMenu(false);
      }
    });
    menu.addEventListener('click', (e) => {
      if (e.target.closest('[data-js="shortcuts-open"]')) setMenu(false, false);
    });
  }
  document.querySelectorAll('[data-js="shortcuts-open"]').forEach((el) => {
    el.addEventListener('click', (e) => {
      e.preventDefault();
      const dlg = document.getElementById('shortcuts');
      if (sheet && sheet.open) sheet.close();
      if (dlg) dlg.showModal();
    });
  });

  document.addEventListener('keydown', (e) => {
    if (e.key !== 'f' || e.metaKey || e.ctrlKey || e.altKey || e.defaultPrevented) return;
    if (typing(e.target) || document.querySelector('dialog[open]')) return;
    const open = document.querySelector('[data-js="feedback-open"]');
    if (open) {
      e.preventDefault();
      window.location.assign(open.href);
    }
  });

  /* ── dialogs ── */
  document.addEventListener('click', (e) => {
    const closer = e.target.closest('[data-js="dialog-close"]');
    if (closer && closer.closest('dialog')) {
      e.preventDefault();
      closer.closest('dialog').close();
      return;
    }
    const d = e.target;
    if (d instanceof HTMLDialogElement && d.open && ['help-sheet', 'shortcuts', 'fb-where-sheet'].includes(d.id)) d.close();
  });

  const dlg = document.getElementById('feedback');
  const discard = document.getElementById('fb-discard');
  const form = dlg && dlg.querySelector('form');
  const f = (sel) => (form ? form.querySelector(sel) : null);

  function openModals() {
    document.querySelectorAll('dialog[data-js="fb-modal"]').forEach((d) => {
      if (d.open || (d.hasAttribute('data-fb-phone-only') && !phone.matches)) return;
      d.showModal();
      const where = d.dataset.fbFocus || 'none';
      const target = where === 'title' ? '#fb-title' : where === 'where' ? '#fb-where, #fb-where-q' : where === 'confirm' ? '[data-fb-default]' : '';
      const el = target && d.querySelector(target);
      if (el) el.focus({ preventScroll: true });
      else if (document.activeElement && document.activeElement !== document.body) document.activeElement.blur();
    });
  }
  openModals();

  /* Your reports: the settings tabs scroll so the last (active) tab shows; Esc or a click on the scrim closes the
     read-only report and goes back to the list (data-fb-home). */
  document.querySelectorAll('.rd-panel--reports .rd-tabs').forEach((t) => { t.scrollLeft = t.scrollWidth; });
  const report = document.getElementById('report');
  if (report) {
    const back = () => window.location.assign(report.dataset.fbHome);
    report.addEventListener('cancel', (e) => { e.preventDefault(); back(); });
    report.addEventListener('click', (e) => { if (e.target === report) back(); });
  }

  if (!dlg || !form) {
    if (discard) {
      discard.addEventListener('cancel', (e) => e.preventDefault());
    }
    return;
  }

  const home = dlg.dataset.fbHome;
  const sentPage = dlg.dataset.fbSent;
  const startWhere = dlg.dataset.fbWhere || '';
  const typeOf = () => (f('input[name="type"]:checked') || { value: 'bug' }).value;

  function dirty() {
    return Boolean(
      f('#fb-title').value.trim() || f('#fb-desc').value.trim() || typeOf() !== 'bug'
      || f('#fb-where').value !== startWhere || f('#fb-attach').checked,
    );
  }

  function close() {
    if (dirty() && discard) {
      discard.showModal();
      const keep = discard.querySelector('[data-fb-default]');
      if (keep) keep.focus();
      return;
    }
    window.location.assign(home);
  }

  document.querySelectorAll('[data-js="fb-close"]').forEach((b) => b.addEventListener('click', (e) => {
    e.preventDefault();
    close();
  }));
  dlg.addEventListener('cancel', (e) => {
    e.preventDefault();
    if (listOpen()) closeList();
    else close();
  });
  dlg.addEventListener('click', (e) => {
    if (e.target === dlg) close();
  });
  if (discard) {
    discard.querySelectorAll('[data-js="fb-keep"]').forEach((b) => b.addEventListener('click', (e) => {
      e.preventDefault();
      discard.close();
      const el = f('#fb-title');
      if (el) el.focus();
    }));
  }

  /* type */
  function applyType() {
    const t = typeOf();
    f('.rd-fb-type').querySelectorAll('.rd-fb-type__opt').forEach((o) => {
      const on = o.querySelector('input').checked;
      o.classList.toggle('is-on', on);
      o.dataset.state = on ? 'on' : 'off';
    });
    f('#fb-title').placeholder = COPY[t].title;
    f('#fb-desc').placeholder = COPY[t].details;
    const err = f('#fb-desc-err');
    if (err && !err.hidden && /^▲ Tell us/.test(err.textContent)) err.textContent = `▲ ${COPY[t].noDetails}`;
  }
  form.querySelectorAll('input[name="type"]').forEach((r) => {
    r.addEventListener('change', applyType);
    r.addEventListener('click', applyType);
  });

  /* where combobox */
  const whereInput = f('#fb-where');
  const list = f('#fb-where-lb');
  let active = 0;
  const known = (label) => WHERE.some((w) => w[1] === label);
  const listOpen = () => Boolean(list && !list.hidden);
  function matches(q) {
    const n = q.trim().toLowerCase();
    return WHERE.filter((w) => !n || w[1].toLowerCase().includes(n));
  }
  function paint(q, target = list) {
    if (!target) return;
    const found = matches(q);
    target.replaceChildren();
    if (!found.length) {
      const li = document.createElement('li');
      li.className = 'rd-listbox__empty';
      li.setAttribute('role', 'option');
      li.setAttribute('aria-disabled', 'true');
      li.setAttribute('aria-selected', 'false');
      li.textContent = `Nothing matches “${q.trim()}”. Pick “not sure · somewhere else”.`;
      target.append(li);
      return;
    }
    let group = '';
    found.forEach((w, i) => {
      if (w[0] !== group) {
        group = w[0];
        const g = document.createElement('li');
        g.className = 'rd-listbox__group rd-caption';
        g.setAttribute('role', 'presentation');
        g.textContent = group;
        target.append(g);
      }
      const li = document.createElement('li');
      li.className = 'rd-option';
      li.setAttribute('role', 'option');
      li.dataset.value = w[2];
      li.dataset.label = w[1];
      li.setAttribute('aria-selected', String(i === active));
      const span = document.createElement('span');
      const at = q.trim() ? w[1].toLowerCase().indexOf(q.trim().toLowerCase()) : -1;
      if (at >= 0) {
        const mark = document.createElement('mark');
        mark.textContent = w[1].slice(at, at + q.trim().length);
        span.append(w[1].slice(0, at), mark, w[1].slice(at + q.trim().length));
      } else {
        span.textContent = w[1];
      }
      li.append(span);
      target.append(li);
    });
  }
  function openList() {
    if (!list) return;
    active = 0;
    paint('');
    list.hidden = false;
    whereInput.setAttribute('aria-expanded', 'true');
    const caret = whereInput.parentElement.querySelector('.rd-fb-where__caret');
    if (caret) caret.textContent = '▴';
  }
  function closeList() {
    if (!list) return;
    list.hidden = true;
    whereInput.setAttribute('aria-expanded', 'false');
    const caret = whereInput.parentElement.querySelector('.rd-fb-where__caret');
    if (caret) caret.textContent = '▾';
  }
  function pick(label) {
    whereInput.value = label;
    closeList();
    whereInput.focus();
  }
  if (whereInput && list) {
    const wsheet = document.getElementById('fb-where-sheet');
    const wq = document.getElementById('fb-where-q');
    const wlist = document.getElementById('fb-where-lb-sheet');
    const openSheet = () => {
      active = 0;
      wq.value = '';
      paint('', wlist);
      wsheet.showModal();
      wq.focus();
    };
    let skipOpen = false;
    const open = () => {
      if (skipOpen) return;
      if (phone.matches && wsheet) openSheet();
      else if (!listOpen()) openList();
    };
    whereInput.addEventListener('focus', open);
    whereInput.addEventListener('click', open);
    // closing a dialog restores focus to the field: that must not open the sheet again
    const closeSheet = () => {
      skipOpen = true;
      wsheet.close();
    };
    if (wsheet) {
      wsheet.addEventListener('cancel', () => { skipOpen = true; });
      wq.addEventListener('input', () => { active = 0; paint(wq.value, wlist); });
      wq.addEventListener('keydown', (e) => {
        const opts = [...wlist.querySelectorAll('.rd-option')];
        if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
          e.preventDefault();
          if (opts.length) {
            active = (active + (e.key === 'ArrowDown' ? 1 : -1) + opts.length) % opts.length;
            opts.forEach((o, i) => o.setAttribute('aria-selected', String(i === active)));
          }
        } else if (e.key === 'Enter') {
          e.preventDefault();
          if (opts[active]) { whereInput.value = opts[active].dataset.label; closeSheet(); }
        }
      });
      wlist.addEventListener('click', (e) => {
        const li = e.target.closest('.rd-option');
        if (li) { whereInput.value = li.dataset.label; closeSheet(); }
      });
      wsheet.addEventListener('close', () => {
        skipOpen = true;
        whereInput.focus({ preventScroll: true });
        skipOpen = false;
      });
      wsheet.querySelectorAll('[data-js="fb-where-cancel"]').forEach((b) => b.addEventListener('click', (e) => {
        e.preventDefault();
        closeSheet();
      }));
    }
    whereInput.addEventListener('input', () => {
      if (!listOpen()) openList();
      active = 0;
      paint(whereInput.value);
    });
    whereInput.addEventListener('keydown', (e) => {
      const opts = [...list.querySelectorAll('.rd-option')];
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        if (!listOpen()) openList();
        else if (opts.length) {
          active = (active + (e.key === 'ArrowDown' ? 1 : -1) + opts.length) % opts.length;
          opts.forEach((o, i) => o.setAttribute('aria-selected', String(i === active)));
        }
      } else if (e.key === 'Enter' && listOpen()) {
        e.preventDefault();
        e.stopPropagation();
        if (opts[active]) pick(opts[active].dataset.label);
      }
    });
    list.addEventListener('mousedown', (e) => {
      const li = e.target.closest('.rd-option');
      if (li) {
        e.preventDefault();
        pick(li.dataset.label);
      }
    });
    document.addEventListener('mousedown', (e) => {
      if (listOpen() && !e.target.closest('#fb-where-lb, #fb-where')) closeList();
    });
  }

  /* send */
  function fieldError(id, message) {
    const err = f(`#${id}-err`);
    const wrap = err && err.closest('.rd-field');
    const ctl = f(`#${id}`);
    if (!err) return;
    err.hidden = !message;
    err.textContent = message ? `▲ ${message}` : '';
    if (wrap) wrap.classList.toggle('is-invalid', Boolean(message));
    if (ctl) {
      if (message) ctl.setAttribute('aria-invalid', 'true');
      else ctl.removeAttribute('aria-invalid');
    }
  }
  function validate() {
    const t = typeOf();
    const title = f('#fb-title').value.trim();
    const desc = f('#fb-desc').value.trim();
    let titleMsg = '';
    if (!title) titleMsg = 'Add a short title.';
    else if (title.length < 3) titleMsg = 'Title needs at least 3 characters.';
    let descMsg = '';
    if (!desc) descMsg = COPY[t].noDetails;
    else if (desc.length < 10) descMsg = 'A few more words, please.';
    const whereMsg = known(whereInput.value) ? '' : 'Pick a place from the list.';
    fieldError('fb-title', titleMsg);
    fieldError('fb-desc', descMsg);
    fieldError('fb-where', whereMsg);
    const first = [['fb-title', titleMsg], ['fb-where', whereMsg], ['fb-desc', descMsg]].find((x) => x[1]);
    if (first) f(`#${first[0]}`).focus();
    return !first;
  }
  function sending() {
    form.setAttribute('aria-busy', 'true');
    form.querySelectorAll('input, textarea').forEach((el) => {
      if (el.type === 'checkbox') el.disabled = true;
      else if (el.type !== 'radio') el.readOnly = true;
    });
    form.querySelectorAll('.rd-field').forEach((el) => el.classList.add('is-disabled'));
    const alert = f('.rd-fb-alert');
    if (alert) alert.hidden = true;
    const btn = f('[data-js="fb-send"]');
    btn.setAttribute('aria-disabled', 'true');
    btn.replaceChildren();
    const span = document.createElement('span');
    span.className = 'rd-fb-sending';
    const dots = document.createElement('span');
    dots.className = 'rd-fb-dots';
    dots.setAttribute('aria-hidden', 'true');
    dots.textContent = '···';
    span.append('[ sending ', dots, ' ]');
    btn.append(span);
    window.setTimeout(() => window.location.assign(sentPage), 1200);
  }
  function send() {
    if (form.getAttribute('aria-busy') === 'true') return;
    if (validate()) sending();
  }
  form.addEventListener('submit', (e) => {
    e.preventDefault();
    e.stopPropagation(); // the base stand-in must not close the dialog
    send();
  });
  form.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) {
      e.preventDefault();
      send();
    }
  });
  form.querySelectorAll('[data-js="fb-retry"]').forEach((b) => b.addEventListener('click', (e) => {
    e.preventDefault();
    send();
  }));
})();
