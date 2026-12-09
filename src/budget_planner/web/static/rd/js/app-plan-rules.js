/*
 * Plan > Rules (T-LU21). A saved override, edit or delete announces `ledger-stale` (HX-Trigger): the
 * results and the hero are refetched with the rules that are open kept open (`?rule=<id>`), and the
 * dialog that sent the save is closed. A rule named by `?rule=` on load is scrolled into view.
 */
(() => {
  const refetch = (gone) => {
    const url = new URL(window.location.href);
    url.searchParams.delete('rule');
    document.querySelectorAll('#rules-results .rd-expand[aria-expanded="true"]').forEach((button) => {
      const row = button.closest('tr');
      if (row && row.id.startsWith('rule-') && row.id !== gone) url.searchParams.append('rule', row.id.slice(5));
    });
    const href = `${url.pathname}${url.search}`;
    window.htmx.ajax('GET', href, { target: '#rules-results', select: '#rules-results', swap: 'outerHTML' });
    window.htmx.ajax('GET', href, { target: '#rules-hero', select: '#rules-hero', swap: 'outerHTML' });
  };

  // The delete dialog names the rule it removes: its id is dropped from the open set before the refetch.
  let deleted = '';
  document.addEventListener('submit', (event) => {
    const match = /\/plan\/rules\/(\d+)\/delete$/.exec(event.target.getAttribute('hx-post') || '');
    deleted = match ? `rule-${match[1]}` : '';
  }, true);

  document.addEventListener('ledger-stale', () => {
    const open = document.querySelector('#modal-root dialog[open]');
    if (open) open.close('cancel');
    if (document.getElementById('rules-results')) refetch(deleted);
    deleted = '';
  });

  const focusRule = () => {
    const row = document.querySelector('[data-rule-focus]');
    if (row) row.scrollIntoView({ block: 'center' });
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', focusRule);
  else focusRule();
})();
