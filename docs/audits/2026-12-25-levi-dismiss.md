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
ROUTES: /today[welcome open, after X, after Esc, after reload, guide running] x 1440/1024/375 x light/dark; [backdrop, say hi, hide it, dismiss 500, Tab order] at 1440/1024/375 light
FINDINGS:
  - RETURN behaviour /today[hide it] @ 1440/1024/375 light: console error `The selector "find [name=_csrf_token]" on hx-include returned no matches!`; the close event fires after the hide swap emptied the dialog (shots/1440-light-after-hide.png, fragments/starter/welcome.html:20)
SUGGESTIONS:
  - Drop the `hx-include` (htmx-csrf.js already sends the token header) or point it at a node outside the swapped form.
  - The 375 probe element is `pre.rd-hero__loaf` inside an `overflow: hidden` hero: clipped, no scroll, not this change.
VERDICT: RETURN
