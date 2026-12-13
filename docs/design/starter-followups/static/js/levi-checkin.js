/*
 * Levi card check-in (#705). STATIC STAND-IN for the server: [ nothing to log today ] and `nothing on <day>?` mark the
 * day covered (the row becomes `✓ <day>'s covered · undo`), undo puts the row back. The covered state itself is
 * delivered by the goals-starter package (checkin-undo); this only keeps the controls live here.
 */
(() => {
  const row = document.querySelector('[data-js="levi-check"]');
  if (!row) return;
  const idle = row.innerHTML;
  const covered = (day) => {
    row.textContent = '';
    const done = document.createElement('span');
    done.className = 'rd-levi__done';
    done.setAttribute('role', 'status');
    done.textContent = `✓ ${day}'s covered`;
    const undo = document.createElement('button');
    undo.type = 'button';
    undo.className = 'rd-btn rd-btn--link';
    undo.textContent = 'undo';
    undo.setAttribute('aria-label', `Undo ${day}'s check-in`);
    undo.addEventListener('click', () => {
      row.innerHTML = idle;
    });
    row.append(done, undo);
  };
  row.addEventListener('click', (e) => {
    const target = e.target.closest('[data-checkin-day]');
    if (target) covered(target.dataset.checkinDay);
  });
})();
