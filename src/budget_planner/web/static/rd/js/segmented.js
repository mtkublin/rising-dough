/*
 * Segmented controls built from <button aria-pressed>: pressing one un-presses its siblings.
 * (Radio-based segmented controls need no JS.) HTMX requests the new content from the pressed button.
 */
(() => {
  document.addEventListener('click', (event) => {
    const option = event.target.closest('.rd-segmented > button.rd-segmented__option');
    if (!option) return;
    option.parentElement.querySelectorAll(':scope > button.rd-segmented__option').forEach((b) => {
      b.setAttribute('aria-pressed', String(b === option));
    });
  });

  // A tab strip that scrolls sideways opens with the current tab in view (scrolls the strip only, never the page).
  // Tab widths depend on the web font, so the strip is placed again once the fonts have loaded.
  const showCurrentTabs = () => {
    document.querySelectorAll('.rd-tabs[data-scroll-current]').forEach((nav) => {
      const current = nav.querySelector('[aria-current="page"]');
      if (current && current.offsetLeft + current.offsetWidth > nav.clientWidth) {
        nav.scrollLeft = current.offsetLeft + current.offsetWidth - nav.clientWidth;
      }
    });
  };
  showCurrentTabs();
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(showCurrentTabs);
})();
