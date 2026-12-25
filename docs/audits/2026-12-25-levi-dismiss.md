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
