# Frontend visual audit: feedback dialog failed state, retry clear of the sticky send foot (#802)

Change: `src/budget_planner/web/static/rd/css/components/feedback.css` only. One rule, in the phone block
(`@media (width < 48rem)`): `.rd-fb-dialog .rd-fb-alert { flex: none; }`. The earlier scroll-margin rule is removed.

Mechanism (corrected after the UI review RETURN on 0a6cc0f1): in the phone sheet the scrolling column
(`.rd-sheet-form__fields`) is a flex column, and its bottom edge is the foot's top edge (the foot does not overlay the
scroller). The error alert is a flex item with the default `flex-shrink: 1`, so it was squeezed to its 44 px minimum
height while its content needs about 92 px. The second line of the message and `retry` then rendered outside the alert's
bordered box, under the foot's top edge. The scroll-margin attempt only forced the scroller to its maximum scroll; it did
not change the alert's box. `flex: none` keeps the alert at its content height, so the message and `retry` sit inside
the border and the scroller scrolls them into view. No token and no literal px were added; no template or `feedback.js`
change.

## Method

- `tests/e2e/test_feedback_failed_toast.py` (Chromium, 375x800): a forced 503 on `POST /feedback`, then
  `retry` must hit-test true: `document.elementFromPoint` at the centre of `retry` lies inside `retry`.
  Red run (round 1, scroll-margin rule absent): the hit test returned false (the `[ send ]` foot is on top). Green run
  (round 1): 3 passed. Round 2 extends the test (retry's box inside the alert's box; the message span inside the alert)
  and changes the rule to `flex: none`; the round-2 test has no local run (the local e2e budget is spent), CI verifies it.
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

The table is the round-1 measurement (scroll-margin rule, now removed): at 375 the retry button sat at 679 to 723, flush
with the foot's top (723), because the scroller only reached its maximum scroll; the alert was still squeezed, so this
row does not show that retry is inside the alert. Round-2 measurement (reviewer, `flex: none`, no scroll margin): at 375
the alert spans 637 to 735, the message and `retry` (686 to 730) sit inside it, and the hit test at retry's centre is
true. The 1440 and 1024 rows are unchanged by the phone-only rule.

## Behaviour evidence

- Failed send at 375: the alert shows its line and `retry`; `retry` is the element at its own centre (hit test true).
- Failed send at 1024: same, with the alert and `retry` clear of the foot.
- Red before the rule (the e2e hit test): `[ send ]` is the element at the retry centre.

## Findings

- Pre-existing, not from this change: `PRE.rd-hero__loaf` on `/today` overflows the 375 viewport by 1 element (idle
  state too). `horizontalScroll` is false, so the page does not scroll sideways. Follow-up for the operator to decide.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[feedback dialog idle], /today[feedback dialog after forced 503 send], /today[after tapping retry, second 503] x 1440/1024/375 x light/dark
EVIDENCE (Playwright on a migrated scratch copy of data/demo.sqlite; screenshots under the reviewer's scratchpad
`r802/shots/`, `branch__<w>__<theme>__{idle,failed,retry-focus}.png`; base = the same page with the #802 rule
cancelled through CSSOM, `base__...`):
  - Diagnostics, every row: horizontalScroll=false, overflowingElements=0 (dialog open), duplicateIds=0,
    requestFailures=0; consoleErrors=2, both the forced 503s (send, retry).
  - 1440 and 1024, both themes: identical to the base (alert 730-784 / 706-760, retry inside it, hit test true);
    the rule is phone-only (computed scroll-margin-block-end 0px).
  - 375, both themes: scroller `.rd-sheet-form__fields` 100-735, foot 735-812, alert 642-686, retry 691-735, hit test
    at retry centre and bottom true, a tap on retry resends (1 request). Base: alert 690-734, retry 739-783, hit false.
    Tab from retry goes to `[ send ]`. Both themes legible; foot background is the panel token in each.
FINDINGS:
  - RETURN design-system/UX /today[feedback dialog after forced 503 send] @ 375 light and dark: the error alert is
    shrunk to its 44 px min-height (flex-shrink 1 inside the scrolling flex column) while its content is 92 px, so the
    second line "here." crosses the alert's error border and `retry` renders outside the bordered alert, under it
    (shots `branch__375__light__failed.png`, `branch__375__dark__failed.png`; alert 642-686, text 655-695, retry
    691-735; src/budget_planner/web/static/rd/css/components/feedback-report.css:375-381 with feedback.css:83-93).
    This is also the real cause of #802: the foot does not overlay the scroller (scroller bottom 735 = foot top 735);
    retry was hidden because it overflowed the shrunk alert past the scroller's bottom. The new rule
    (feedback.css:238-242) works only by forcing the scroller to its maximum scroll (scrollTop 48 = max 48), and its
    comment and this record's rationale ("the foot's own height") misstate the mechanism. Pre-existing visual (base
    identical), but it is the defect this item set out to fix. Measured fix candidate: `flex: none` on
    `.rd-fb-dialog .rd-fb-alert` in the phone block, with no scroll margin: alert 637-735 encloses the text and retry
    (686-730), hit test true (`probe__375__light__flex-none-no-margin.png`). The e2e hit test stays a valid guard; add
    an assertion that retry lies inside the alert's box.
SUGGESTIONS:
  - feedback.css:244-245: the #802 comment is duplicated after the rule as an orphan; drop it.
  - 1024x768 (pre-existing, base identical): the centred dialog's foot starts at 780, below the 768 viewport, so
    `[ send ]` is off-screen until the dialog scrolls (`branch__1024__dark__failed.png`).
  - Known and not this item's: `/today` hero loaf overflow at 375 (follow-up filed).
VERDICT: RETURN
