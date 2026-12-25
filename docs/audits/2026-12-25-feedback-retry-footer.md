# Frontend visual audit: feedback dialog failed state, retry clear of the sticky send foot (#802)

Change: `src/budget_planner/web/static/rd/css/components/feedback.css` only. One rule: `.rd-fb-alert` gets
`scroll-margin-block-end` inside `@media (width < 48rem)`, the phone sheet where `[ send ]` is pinned in the foot. The value is
a calc of existing tokens: `--border-width` + `--space-3` + `--size-control-lg` + `--space-4` + `env(safe-area-inset-bottom)`,
which is the foot's own height (border, top padding, 48 px button, bottom padding, safe area). No new token, no literal px.
`feedback.js` is unchanged: its `scrollIntoView({block: 'nearest'})` now honours the margin, so the alert lands above the
foot. No template, layout or box size changed, so the rendered page and the idle state are the same as before.

## Method

- `tests/e2e/test_feedback_failed_toast.py` (Chromium, 375x800): a forced 503 on `POST /feedback`, then
  `retry` must hit-test true: `document.elementFromPoint` at the centre of `retry` lies inside `retry`.
  Red run before the rule: the hit test returned false (the `[ send ]` foot is on top). Green run after the rule: 3 passed.
- Measurement (temporary Playwright test on the app's live server, login via the shared `page` fixture; the file was
  deleted before the commit): `/today`, the feedback dialog opened, a title and details filled, then a 503 on the send.
  Five diagnostics read at the idle state and after the failed send; geometry read after the failed send. Screenshots: none
  taken in this run (DOM measurements only). The visual sweep and the UI review are the orchestrator's visual-auditor step.

## Routes x viewports

Route `/today`, feedback dialog, failed state (503 on send), 1440, 1024 and 375. The dialog is a sheet below 768 px and a
centred dialog from 768 px up.

| viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|
| 1440 | false | 0 | 0 | 1 | 0 |
| 1024 | false | 0 | 0 | 1 | 0 |
| 375 | false | 1 | 0 | 1 | 0 |

- consoleErrors=1 in each failed row: the forced 503 response on `POST /feedback` (the same single entry as on the #800
  record, where the 503 was the only console error).
- overflowingElements=1 at 375, idle and failed alike: `PRE.rd-hero__loaf` on the `/today` page behind the dialog (page
  element, not in the dialog; the element is 251 px wide and spans 148 to 399 px). It is present before the failed send,
  and this change adds only a scroll margin, so it is not introduced here. Not fixed in this item (out of scope), see
  Findings.

## Geometry and the retry hit test (after the failed send)

| viewport | footer top | footer height | alert bottom | retry top to bottom | hit test at retry centre |
|---|---|---|---|---|---|
| 1440 | 804 | 52 | 784 | 735 to 779 | `BUTTON fb-retry` (true) |
| 1024 | 780 | 52 | 760 | 711 to 755 | `BUTTON fb-retry` (true) |
| 375 | 723 | 77 | 674 | 679 to 723 | `BUTTON fb-retry` (true) |

At 375 the retry button (679 to 723) sits above the foot (723) with the alert ending at 674, so a tap lands on `retry`.
The 77 px footer height is the calc value (1 + 12 + 48 + 16, safe area 0 in this browser). At 1024 the dialog is not a
sticky sheet, and the hit test is true too.

## Behaviour evidence

- Failed send at 375: the alert shows its line and `retry`; `retry` is the element at its own centre (hit test true).
- Failed send at 1024: same, with the alert and `retry` clear of the foot.
- Red before the rule (the e2e hit test): `[ send ]` is the element at the retry centre.

## UI review

Pending: the orchestrator's visual-auditor and `ui-reviewer` (G33) run this record's routes after the merge into the
item worktree. No verdict is recorded here; this record makes no PASS claim.

## Findings

- Pre-existing, not from this change: `PRE.rd-hero__loaf` on `/today` overflows the 375 viewport by 1 element (idle
  state too). `horizontalScroll` is false, so the page does not scroll sideways. Follow-up for the operator to decide.
