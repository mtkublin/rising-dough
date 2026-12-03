/*
 * Custom category hues (ADR-0107 section 5, ADR-0113). A server-rendered block
 * <span hidden data-color-rules="..."> holds the rules for hues outside the presets
 * (`[data-color="c-<hex>"]{--cat:..;--cat-edge:..}`). It is inert data (an attribute), so CSP style-src
 * (nonce-only) never sees it. This module feeds the rules to one constructed stylesheet through
 * the CSSOM, which style-src does not govern. It runs at load and on every htmx:load (swapped and out-of-band content), because
 * a fragment response carries its own per-request nonce that the page policy would refuse.
 */
(() => {
  const sheet = new CSSStyleSheet();
  const seen = new Set();
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];

  function apply(root) {
    const blocks = [...root.querySelectorAll('[data-color-rules]')];
    if (root instanceof Element && root.hasAttribute('data-color-rules')) blocks.push(root);
    for (const block of blocks) {
      for (const rule of block.getAttribute('data-color-rules').split('}')) {
        const text = rule.trim();
        if (!text || seen.has(text)) continue;
        seen.add(text);
        sheet.insertRule(`${text}}`, sheet.cssRules.length);
      }
    }
  }

  apply(document);
  // htmx:load fires for every newly loaded element, including hx-swap-oob content.
  document.body.addEventListener('htmx:load', (event) => {
    if (event.target instanceof Element) apply(event.target);
  });
})();
