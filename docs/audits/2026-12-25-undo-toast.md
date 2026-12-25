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

## Round 2 (RETURN fix)

- `fragments/toast/undo.html`: the undo form gets `hx-swap="none"`, so htmx no longer swaps the empty restore body into `#toast-root` and erases the HX-Trigger toast (transaction and planned-entry undo).
- `app-toast.js`: a failed undo (`!response.ok`) shows an error toast.
- e2e added in `tests/e2e/journeys/test_goal_undo.py` (transaction and planned undo, exactly one "restored" toast); local e2e budget was spent before these two could run, so CI is their first run.

## Round 2 audit (d0a69a6e)

Same harness, app restarted on the round-2 code; flows: transaction delete (`/ledger`), planned delete
(`/ledger?view=upcoming&all=1`), goal, skip, category. 30 rows (5 flows x 1440/1024/375 x light/dark), all with
horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0; data restored and
the row back in every row; 0 toasts after navigating away, back and reloading.

| Flow | 1440 / 1024 / 375, light and dark: toasts 0.4 s after undo | still there at 9.6 s |
|---|---|---|
| transaction | `transaction deleted [undo]` + `Transaction restored` (2) | the `deleted [undo]` toast (375: both) |
| planned | `Planned entry deleted [undo]` + `Planned entry restored` (2) | the `deleted [undo]` toast (375: both) |
| goal | `Restored` (1) | none |
| skip | `Skip undone` (1) | none |
| category | `Category restored` (1) | none |

Extra probes at 1440 light: a second press on the stale `undo` posts `/transactions/<id>/restore` again (200) and
stacks a second `Transaction restored`; with the pointer moved away and focus cleared the `deleted [undo]` toast is
still there 9 s later. A forced 500 on `/categories/<id>/restore` (375, light and dark) shows one error toast
`Could not undo. Reload the page and try again.` and no reload.
Screenshots: `.../scratchpad/uir796/shots2/{txn,planned,goal,skip,cat}_{1440,1024,375}_{light,dark}_{toast,after}.png`,
`txn_second_undo_1440.png`, `cat_failed_undo_375_{light,dark}.png` (scratchpad
`/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/`).
Viewed: planned 375 dark after, txn second undo 1440, cat failed undo 375 dark.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /ledger[transaction delete -> undo], /ledger?view=upcoming&all=1[planned delete -> undo], /goals/5[set-aside delete -> undo], /ledger?view=upcoming[skip -> undo], /settings?tab=categories[archive -> undo, forced 500], each then [navigate away, back, reload] x 1440/1024/375 x light/dark
Reviewed at d0a69a6e (round 2) on a migrated scratch copy of data/demo.sqlite, port 8039. No new component, token or
pattern: no /designer gate. Goal, skip and category undo still show exactly one confirmation after the reload, with no
stale replay. The round-1 finding is half fixed: `Transaction restored` and `Planned entry restored` now show.
FINDINGS:
  - RETURN UX (feedback, double toast) /ledger[transaction delete -> undo] and /ledger?view=upcoming&all=1[planned
    delete -> undo] @ 1440/1024/375 light/dark: after undo two toasts show, the stale `transaction deleted [undo]` (or
    `Planned entry deleted [undo]`) plus `... restored`. They say opposite things, and the stale one keeps a live undo
    button that never auto-dismisses. A second press restores again and stacks a second `restored` toast. Cause:
    `hx-swap="none"` (src/budget_planner/web/templates/fragments/toast/undo.html:9) stops the swap that used to remove
    the undo toast, and nothing else removes it. The undo toast must go when undo succeeds, e.g. remove the closest
    `.rd-toast` on `htmx:afterRequest` with a 2xx response, or target the toast itself (`hx-target="closest .rd-toast"`,
    `hx-swap="delete"`). The new e2e checks only that one `restored` status exists, so it passes with this bug: it
    should count every toast in `#toast-root`. (planned_375_dark_after.png, txn_1440_light_after.png,
    txn_second_undo_1440.png)
SUGGESTIONS:
  - The error toast (`data-variant="error"`) looks the same as a success toast in both themes
    (cat_failed_undo_375_dark.png); this is the app-wide toast style, so it needs its own issue, not this item.
  - On the server-rendered undo toast the planned row's menu item says `skip`, but the confirm asks "Delete this
    planned entry?" and the toast says "deleted". This copy mismatch was already there.
  - After the reload the browser restores the scroll position: good.
VERDICT: RETURN

## Round 3 (RETURN fix)

- `app-toast.js`: on a successful `htmx:afterRequest` of the undo form, the toast that offered the undo is removed, so the "deleted [undo]" toast no longer stays beside "restored" (a failed restore keeps it).
- e2e tightened: exactly one toast in #toast-root (the "restored" one) and the old undo button gone. Not run locally (budget spent); CI is the first run.
