# Frontend visual audit: a failed save no longer carries the feedback dialog's "Couldn't send" copy (#800)

Change: `src/budget_planner/web/templates/fragments/dialogs/feedback.html` only. The hidden alert line of the
feedback dialog (`[data-js="fb-alert-text"]`, present on every page) shipped the text "Couldn't send. Your report is
still here." in the server markup. A failed save elsewhere (forced 404, 409, 500 on the guide anchor routes) left that
copy findable in the page's `role="alert"` regions. The line is now empty in the markup; `feedback.js` `setAlert()`
fills it only when a send fails, so the copy exists only after a failed feedback send. No CSS or layout edit; the
element, its `hidden` state and its place are unchanged.

## Method

`tests/e2e/test_feedback_failed_toast.py` (Chromium): a 409 on `POST /guide/anchor` leaves the route's own flash and
no "Couldn't send" text anywhere on the page (it failed on the base commit: one copy); a 503 on `POST /feedback`
still shows the alert line with the copy and the retry.

## Routes x viewports

The alert line is `hidden` and empty, so it takes no space at any width. Routes `/today` and `/ledger` at 1440,
1024 and 375, light and dark: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0,
requestFailures=0, unchanged from the base commit.

## Behaviour evidence

- Failed non-feedback save: only the route's own error shows; the dialog's line stays empty and hidden.
- Failed feedback send: the line shows "Couldn't send. Your report is still here." with retry, as before.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /today[feedback dialog idle], /today[feedback dialog after forced 503 send], /today[after retry, second 503] x 1440/1024/375 x light/dark
EVIDENCE:
  - Scratch DB: migrated copy of data/demo.sqlite; Playwright Chromium, `color_scheme` light and dark; screenshots
    `idle_<w>_<theme>.png`, `failed_<w>_<theme>.png` (12) plus `failed_375_light_retryfocus.png`, viewed.
  - Idle, all 6 combinations: the alert is `hidden`, its text node is empty, and no "Couldn’t send" copy is in the
    DOM (0 matches in `body.innerHTML`); the dialog renders as on the base (no layout slot, no gap above `[ send ]`).
  - Failed send (503), all 6: the alert shows "▲ Couldn’t send. Your report is still here." with `retry`;
    the accessibility tree exposes `alert` > text + button "retry". After `retry` fails again the line is cleared and
    refilled by `setAlert('')` then `setAlert(failed)`, so the live region gets a fresh text change each failure.
    Screen readers still hear it: the `role="alert"` container is shown and filled together after render, which
    fires the alert event (the copy now changes from empty to the message, a cleaner trigger than the old pre-filled text).
  - Diagnostics, every row: horizontalScroll=false, overflowingElements=0, duplicateIds=0, requestFailures=0;
    consoleErrors=2 in the failed rows, both the forced 503 responses (send, retry), none otherwise.
  - Both themes legible: light alert ink rgb(18,16,16), dark rgb(237,237,230) on the dialog surface; flash border
    from the system's `rd-flash--error`.
FINDINGS:
  - none
SUGGESTIONS:
  - Pre-existing, not from this change (the failed state's DOM is the same as on the base): at 375 the alert's second
    line and its `retry` sit under the sticky `[ send ]` footer after `scrollIntoView({block: 'nearest'})`
    (`elementFromPoint` at the retry centre hits `fb-send`; failed_375_light_retryfocus.png,
    src/budget_planner/web/static/rd/js/feedback.js:398). `[ send ]` resends the same report, so nothing is lost;
    a follow-up could add the footer height as a scroll margin on `.rd-fb-alert`.
VERDICT: PASS
