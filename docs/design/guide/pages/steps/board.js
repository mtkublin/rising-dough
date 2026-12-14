/*
 * Guide steps 7 to 12 · behaviour of the board-drawn controls.
 * A segmented option (kind, amount, horizon, range) becomes the pressed one in its group, like the base segmented.js.
 */
(() => {
  document.addEventListener('click', (event) => {
    const option = event.target.closest('.b-segmented__opt');
    if (!option) return;
    const group = option.closest('.b-segmented');
    if (!group) return;
    group.querySelectorAll('.b-segmented__opt').forEach((o) => {
      o.setAttribute('aria-pressed', o === option ? 'true' : 'false');
    });
  });
})();
