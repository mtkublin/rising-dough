# Frontend visual audit: undo carries the confirmation toast across the reload (#796)

Change: `src/budget_planner/web/static/rd/js/app-toast.js` only. The undo form built by app-toast.js (toasts sent
through the `toast` HX-Trigger with an `undo_url`) still reloads the page after a successful undo, but first stores
the server's HX-Trigger `toast` in sessionStorage (`bp-toast-carry`); the next page load replays it once and deletes
the key. No template or CSS edit. Branch `wi/feat/guide-rework/796`, audited at 2330b028 with the
`frontend-visual-audit` skill (scripts/audit_frontend.py DIAGNOSTIC_JS, Playwright Chromium).

## Setup

Migrated scratch copy of `data/demo.sqlite`, app on port 8039, signed in as the demo user. Per row: fresh browser
context at the width and `color_scheme`, trigger the action from its row menu (native `hx-confirm` accepted), press
`undo` in the toast, then read `#toast-root` 0.4 s and 1.6 s after the load, `sessionStorage['bp-toast-carry']`, the
DB row and the page row; then navigate to `/`, back to the route, and reload, reading `#toast-root` each time.

## Routes x viewports

Flows: goal set-aside delete (`/goals/5`), recurring skip (`/ledger?view=upcoming`), category archive
(`/settings?tab=categories`), transaction delete (`/ledger`). Each at 1440, 1024, 375 in light and dark (24 rows).
All rows: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0.

| Flow | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures | toast after undo |
|---|---|---|---|---|---|---|---|
| goal | 1440 | false | 0 | 0 | 0 | 0 | Restored |
| goal | 1024 | false | 0 | 0 | 0 | 0 | Restored |
| goal | 375 | false | 0 | 0 | 0 | 0 | Restored |
| skip | 1440 | false | 0 | 0 | 0 | 0 | Skip undone |
| skip | 1024 | false | 0 | 0 | 0 | 0 | Skip undone |
| skip | 375 | false | 0 | 0 | 0 | 0 | Skip undone |
| category | 1440 | false | 0 | 0 | 0 | 0 | Category restored |
| category | 1024 | false | 0 | 0 | 0 | 0 | Category restored |
| category | 375 | false | 0 | 0 | 0 | 0 | Category restored |
| transaction | 1440 | false | 0 | 0 | 0 | 0 | none |
| transaction | 1024 | false | 0 | 0 | 0 | 0 | none |
| transaction | 375 | false | 0 | 0 | 0 | 0 | none |

Values are the same in light and dark for every row.

## Behaviour evidence

- Goal, skip, category (the app-toast.js undo form): exactly one toast after the reload, with the server's text;
  the carry key is null after the load; the toast is still the only one at 1.6 s; 0 toasts on `/`, on the route
  again and after a manual reload (no stale replay). Data restored: `goal_allocations.deleted_at` NULL,
  `categories.deleted_at` NULL with `#category-<id>` back, the `recurring_rule_overrides` skipped row gone and the
  occurrence's `skip this month` item back.
- Transaction: restored in the DB and the row is back, but no confirmation toast. This flow does not use the changed
  handler: `deleted_txn_response` renders the server toast `fragments/toast/undo.html` (also used by planned
  delete, `routers/planned.py:261`), whose undo form is `hx-post` with `hx-target="#toast-root"`. The restore
  response carries the `Transaction restored` HX-Trigger toast, which app-toast.js appends, then htmx swaps the empty
  body into `#toast-root` and wipes it. Pre-existing; not touched by this branch.

## Step 3b

No template, CSS or HTMX swap target changed; no number is rendered by this change. The `toast` event has its
listener (app-toast.js), and the replay dispatches the same event. Result: ok.

## Screenshots

`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/uir796/shots/{goal,skip,cat,txn}_{1440,1024,375}_{light,dark}_{toast,after}.png`.
Viewed: goal 1440 light and 375 dark after, skip 375 light after, category 1024 dark after, transaction 1440 light
after (no toast). Checked: one toast bottom-left (desktop) or above the tab bar (375), legible in both themes.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /goals/5[set-aside delete -> undo], /ledger?view=upcoming[skip -> undo], /settings?tab=categories[archive -> undo], /ledger[transaction delete -> undo], each then [navigate away, back, reload] x 1440/1024/375 x light/dark
Reviewed at 2330b028 on a migrated scratch copy of data/demo.sqlite, port 8039. JS-only change, no new component,
token, template or pattern: no /designer gate. The replayed toast is the existing `.rd-toast`, same place and look as a
toast from an HTMX response, legible in both themes.
FINDINGS:
  - RETURN UX (feedback) /ledger[transaction delete -> undo] @ 1440/1024/375 light/dark: undo restores the transaction
    and its row, but the `Transaction restored` confirmation never shows, so issue #796 AC1 ("Undo on a toast shows
    the server's confirmation toast") is not met for this flow. The brief says transaction restore goes through the
    changed handler; it does not. Its undo toast is the server-rendered `fragments/toast/undo.html`, whose form
    (`hx-target="#toast-root"`, src/budget_planner/web/templates/fragments/toast/undo.html:5-8) swaps the empty
    restore body into `#toast-root` after the HX-Trigger toast was appended (src/budget_planner/web/routers/transactions.py:240-247).
    Planned-entry delete (`routers/planned.py:261`) uses the same fragment, judged from the code, not rendered.
    Fix in this item (widen the owned files to the fragment, e.g. swap `none` and drop the toast, or the outerHTML of
    the toast only), or split it into a follow-up and close this with a decision line.
    (txn_1440_light_after.png, txn_375_dark_after.png)
SUGGESTIONS:
  - A failed undo (`!response.ok`, app-toast.js:59) removes the toast and shows nothing. Pre-existing; an error toast
    or the error flash would close the loop.
  - After the reload the browser restores the scroll position (category list stays at the archived row): good; keep it
    when the fix for the transaction flow lands.
VERDICT: RETURN

## Round 2 (RETURN fix)

- `fragments/toast/undo.html`: the undo form gets `hx-swap="none"`, so htmx no longer swaps the empty restore body into `#toast-root` and erases the HX-Trigger toast (transaction and planned-entry undo).
- `app-toast.js`: a failed undo (`!response.ok`) shows an error toast.
- e2e added in `tests/e2e/journeys/test_goal_undo.py` (transaction and planned undo, exactly one "restored" toast); local e2e budget was spent before these two could run, so CI is their first run.
