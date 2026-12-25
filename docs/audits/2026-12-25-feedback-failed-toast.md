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
