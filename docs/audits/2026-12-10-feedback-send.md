# Frontend audit 2026-12-10: T-FB23 feedback send flow (wiring)

Item T-FB23 (issue #263), branch `wi/feat/feedback/T-FB23`, audited at `e38ccd07`.
Change: `rd/js/feedback.js` wires the dialog (where combobox and phone where-sheet, type radios, send and Ctrl+Enter to
`POST /feedback`, sending / sent / 422 / 429 / 5xx / offline states, discard confirm), plus `feedback-report.css`,
`fragments/dialogs/feedback.html` and `help-menu.js`.
Design-Ref: docs/design/feedback/ (bug-empty, bug-filled, feature, errors, where-open (+390/320), sending, sent, send-failed,
discard), docs/design/specs/feedback.md.

Run: `frontend-visual-audit` skill (Playwright Chromium, `scripts/audit_frontend.py` diagnostics), under the heavy lock,
on a migrated scratch copy of `data/demo.sqlite` (never `data/budget.sqlite`), logged in as a scratch admin.
`POST /feedback` was fulfilled with `page.route` (201, 422 in the `feedback_flow.py` shape, 422 snapshot, 413, 429 with
Retry-After, 503, 500, 404, route abort; the sending state by holding the response). 100 diagnosed captures, 170+ PNGs.
Screenshots: `<scratchpad>/fb23/shots` and `shots1` (`<theme>_<width>_<route>_<state>[_dialog].png`); package
references `<scratchpad>/fb23/pkg_<page>_<1440|390>.png`. Viewed: empty, where-open (1440, 1024, 375 sheet), client-errors,
feature-empty, sending, sent toast, err-429, err-503 (light 1440, dark 375), discard (light and dark 1440), help menu 1024,
package errors / sending / send-failed.

## Routes x viewports

| Route | Viewport / theme | hScroll | overflowing | dupIds | consoleErrors | requestFailures |
|-------|------------------|---------|-------------|--------|---------------|-----------------|
| /today (open via `f`, help menu, every state) | 1440 light | 0 | 0 | 0 | 0 | 0 |
| /today | 1024 light | 0 | 0 | 0 | 0 | 0 |
| /today | 375 light | 0 | 0 | 0 | 0 | 0 |
| /today | 1440 dark | 0 | 0 | 0 | 0 | 0 |
| /today | 375 dark | 0 | 0 | 0 | 0 | 0 |
| /ledger (dialog open, validation, 422) | 1440, 1024, 375 light | 0 | 0 | 0 | 0 | 0 |
| /settings (dialog open, validation, 422) | 1440, 1024, 375 light | 0 | 0 | 0 | 0 | 0 |

/today 1024 dark was not run (time box). Counts are the page defects; the forced answers are not counted: every
`Failed to load resource` console line (422 x16, 429, 503, 500, 404, 413 x5 each, `net::ERR_FAILED` x5) and request
failure was a routed `POST /feedback` answer made on purpose. No other console error or failed request. Exactly one
`#feedback` per page, 0 broken images, no horizontal scroll with the dialog, the where list or the sheet open.

## `f` key (asked)

`f` is bound: it opens the dialog on /today, /ledger and /settings at 1440, 1024 and 375 (light and dark), through
`aria-keyshortcuts="f"` on the help-menu row (shortcuts.js), and the focus lands on `#fb-title` every time. The help
menu / help sheet row opens it the same way, focus on the title. Esc on an untouched dialog closes it without the discard
question.

## Step 3b

- Template logic: rg of `fragments/dialogs/feedback.html` and `fragments/menus/help-menu.html` for `float`, `/ 100`,
  `* 100`, `{% set`: no match. The dialog prints no numbers. Ok.
- Swap targets: every `hx-target` on /today, /ledger, /settings matches exactly one element in every capture (hxBad 0).
  The dialog adds no HTMX. Ok.
- Failing saves are visible, form not left looking saved (dialog stays open, text kept, [ send ] restored):
  422 shows the three `▲` field messages; 429 shows "▲ Too many reports at once. Try again in a minute." (no retry);
  503, 500, 404, 413, abort show "▲ Couldn't send. Your report is still here." with retry. Client validation shows the same
  `▲` lines with no request. 201 closes, resets the form and shows the toast "● Sent. Thanks for the report. · view"
  (feature: "Thanks for the idea."). Sending: the button reads "[ sending ··· ]", `aria-busy=true`, a second click
  sends nothing. Ctrl+Enter posts once. Discard: the confirm opens with focus on "keep writing"; keep returns the
  draft; discard closes. Ok, with findings 1 and 2 below.
- IDs and listeners: no duplicate ids after any state (dupIds 0 in all 100 captures). Not exercised: the real
  offline line (see below) and the 30 s timeout (same catch branch as the abort, which shows the generic line).
  Offline with `page.route` still answers from the route, so the "You're offline" line was not seen.
- Real unrouted POST was not made (no GitHub sink on the scratch DB).

## Comparison with the package pages

Errors, sending, send-failed, feature, discard and where-open match the package in layout, copy, order, colours (light and
dark), the dialog at 560 px and the phone sheet. Differences:

1. While sending, the package greys the field text and the attach box (is-disabled); ours keeps the title and details text
   at full contrast (only the button fades). Polish.
2. 375: the title placeholder is still cut ("... doesn't move af"); carried from the T-FB21 audit.

## Findings

1. /today @ 1440 and 1024 (desktop where list): with the where list open, a click on [ send ] opens "Discard this report?"
   instead of sending or validating. The list is in flow, so the mousedown blurs the combobox, the list collapses, [ send ]
   moves up (top 2380 px with the list open, 734 px after) and the mouseup lands on the dialog's own padding, which
   `feedback.js` treats as a backdrop click (`e.target === dialog`). Reproduced at 1440 light and dark; at 1024 the
   click fell on a field instead. Fix: hide the list on pointerdown outside it without moving the layout, or position
   the list absolutely under the field. (light_1440_today_client-errors.png in `shots1` of the first run; row
   `send-with-list-open` in `summary2.json`.)
2. /today @ 375: after a failed send the alert line sits at the bottom of the scrolling body behind the pinned foot:
   "▲ Couldn't send. Your report is still here." is cut ("here." hidden) and the retry link is below the fold; the alert is
   not scrolled into view. Fix: `alertEl.scrollIntoView({block: 'nearest'})` in `setAlert` (dark_375_today_err-503.png).
3. A 422 / 413 with only a `snapshot` key (`SNAPSHOT_UNREADABLE`, `SNAPSHOT_TOO_LARGE`) is shown as the generic
   "Couldn't send" with a retry that resends the same snapshot; the server's "Untick attach this page" advice is dropped
   (`FIELD_OF` in `feedback.js` has no `snapshot`). Show the message in the alert line.
4. Not verifiable here: the offline line and the timeout line (see Step 3b).

Findings 1 and 2 are the blocking ones for a visual sign-off; 3 and the polish are for the implementer to triage.

## Re-check 2026-12-11 (tip 07e2d666, after the audit fixes)

Same method (skill run, scratch copy of the demo DB, scratch admin, `POST /feedback` routed). Routes /today (full
flow: where list, sending, 422, 422 snapshot-only, 413, 429, 503, 500, 404, abort, offline, discard, Ctrl+Enter),
/ledger and /settings (open, client errors, 422); 1440, 1024, 375 x light and dark; 126 diagnosed captures, 234 PNGs
(`<scratchpad>/fb23b/shots`, `summary2.json`).

Diagnostics over all 126 captures: horizontalScroll 0, overflowingElements 0, duplicateIds 0, hx-target mismatches 0,
one `#feedback` per page. consoleErrors and requestFailures 0 apart from the routed answers (422, 429, 503, 500, 404,
413, `ERR_FAILED`), each a deliberate `POST /feedback` reply. Step 3b unchanged: no template change, every failure
shows a visible message, dialog stays open, form not left looking saved.

| # | Earlier finding | Result |
|---|-----------------|--------|
| 1 | Send with the where list open discards | Fixed at 1440 and 1024, light and dark: [ send ] stays at 734 px while the list is open, no discard dialog, the two field errors show. |
| 2 | Alert hidden at 375 | NOT fixed. The alert is in the viewport (bottom 734, foot 748) but its box is 44 px high while its text wraps to two lines: "here." and the retry link are clipped at the foot (light and dark 375, 503/500/404/abort). The box looks flex-shrunk; add `flex-shrink: 0` to `.rd-fb-alert` (feedback-report.css:278). light_375_today_err-503.png, dark_375_today_err-503.png. |
| 3 | Snapshot-only 422/413 | Fixed: the server's sentence shows in the alert, no retry (retryVisible false), 3 widths x 2 themes. |
| 4 | Fields grey while sending | Fixed: the input wrappers and the textarea are at opacity 0.6 (aria-busy), button 0.6. light_375_today_sending-fields.png. |

Finding 2 fixed (T-FB23 follow-up): the alert sat in the scrolling fields column, a flex container, and shrank to 44 px; `flex-shrink: 0` on `.rd-fb-alert` (feedback-report.css) makes it fit its content at 375, light and dark, retry link above the foot (375: 44 px to 98 px, scrollWidth equals clientWidth at 375, 1024, 1440; evidence: `<scratchpad>/fb23b/shots23`).

Still carried: the offline and timeout lines cannot be seen with `page.route` (it answers while offline).
The e2e journey (`tests/e2e/journeys/test_feedback.py`) is not run by the visual-auditor (guard): the pr.yml run on the pushed branch is the evidence.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/feedback/
CHECK-UI: PASS (HINT new-component `.rd-fb-wheresheet`: drawn in the package, `where-open` p390; no escalation)
ROUTES: /today[idle, client-errors, where-open, sending, err-503, err-422, err-413 snapshot-only, success toast, discard-confirm] x 1440/1024/375 x light/dark
Reviewed at 713b7304 on a migrated scratch copy of `data/demo.sqlite`, `POST /feedback` answered by `page.route`; 54 captures plus the package pages at 1440 and 390 (`<scratchpad>/uir/shots`, `<scratchpad>/uir/pkg`). All 54: hScroll 0, overflowing 0, dupIds 0, hx-target mismatches 0, one `#feedback`, no console error or failed request besides the routed answer. The 4 re-check fixes hold: list overlay (send stays at 730 px), 375 alert 98 px with retry above the foot, snapshot-only 413 shows the server's sentence with no retry, fields at 0.6 while sending (one POST on a double click). Error, sending, sent, send-failed, discard and where-open match the package at 1440 and 390 in both themes.
FINDINGS:
  - RETURN UX (keyboard) /today[idle, where focused] @ 1440 and 1024 light and dark: Tab from the where field lands on `#fb-where-lb` (focusable because `overflow-y: auto` makes it a Chromium keyboard-focusable scroller), the blur handler hides the list and focus drops to `<body>`: a dead tab stop with no focus ring, next Tab goes to details. Trace: `fb-where -> fb-where-lb`, active BODY. Fix: `tabindex="-1"` on both listboxes. (`<scratchpad>/uir/shots/tab_after_where_1440.png`; feedback-report.css:171, fragments/dialogs/feedback.html:79 and :175, feedback.js:312)
SUGGESTIONS:
  - Handoff difference, reason given (re-check finding 1, CSS comment at feedback-report.css:161): the desktop where list floats over the fields; the package pushes them down. Add it to PR #569 `## Design deviations`.
  - 375: focusing where by Tab opens the modal where sheet (a change of context on focus); open it on click or ArrowDown only.
  - 1024x768: the dialog is taller than the viewport, [ send ] is half below the fold at idle and the close button scrolls under the top edge after an error (carried from T-FB21 layout; pin the foot as on phone).
  - Focus after a 503 or 413 stays on [ send ]; the alert is `role=alert`, so it is announced. Ok as is.
  - Carried: title placeholder cut at 375; offline and timeout lines not visible under `page.route`.
VERDICT: RETURN

## Fixes after UI review
Listboxes `tabindex="-1"`; no retry on 413/422 (e2e case added); no sheet on Tab focus at 375; dialog head and foot pinned from 768 px. Playwright at 1440, 1024, 375, both themes: send and close visible idle, after 422 and 413; scrollWidth equals clientWidth.
