# Visual audit: Meet Levi dismissal (#758)

Playwright Chromium on a scratch copy of the audit DB (not `data/budget.sqlite`), dev server on 127.0.0.1:8125. Change: `fragments/starter/welcome.html` gains `hx-post` on the dialog's `close` event (X, Esc, backdrop store the marker); no markup or style change.

## Routes and diagnostics
Route `/today` with the marker unset: the dialog opens, Esc closes it, the page reloads.

| Viewport | Theme | Dialog open on load | Open after Esc + reload | horizontalScroll | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|
| 1440 | light | 1 | 0 | false | 0 | 0 | 0 |
| 1440 | dark | 1 | 0 | false | 0 | 0 | 0 |
| 1024 | light | 1 | 0 | false | 0 | 0 | 0 |
| 1024 | dark | 1 | 0 | false | 0 | 0 | 0 |
| 375 | light | 1 | 0 | false | 0 | 0 | 0 |
| 375 | dark | 1 | 0 | false | 0 | 0 | 0 |

## Findings
- Each Esc sent one `POST /starter/welcome/dismiss`; the next Today load had no `dialog#starter-welcome[open]`.
- At 375 one element sits past the right edge in the count, with no horizontal scroll; the markup it belongs to is not touched here.

## Notes
- Not checked: the ui-reviewer verdict (run by the orchestrator, G33).

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[welcome open, X, Esc, backdrop, reload, say hi, hide it, dismiss 500, guide running] x 1440/1024/375 x light/dark (round 2, a72edb1d)
FINDINGS:
  - closed (round 1 RETURN): "hide it" console error from `hx-include`; a72edb1d drops it, 0 console errors on hide in all 6 width x theme rows (shots2/*-after-hide.png)
SUGGESTIONS:
  - The 375 probe element is `pre.rd-hero__loaf` inside an `overflow: hidden` hero: clipped, no scroll, not this change.
  - A failed dismiss (forced 500) shows the generic flash after the dialog closed; fine while #781 replaces the welcome.
VERDICT: PASS
