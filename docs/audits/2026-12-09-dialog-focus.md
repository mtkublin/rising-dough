# Frontend audit: shared dialog focus trap and focus return (T-MT19, issue #427)

Date 2026-12-09. Branch wi/maint/trunk-2026-12-09/T-MT19, audited at 054b8c7c (includes the follow-up fix "watch dialog removal only while a dialog is open"; an earlier sweep at f5dfe558 gave the same results). Skill: frontend-visual-audit, run under the heavy lock (Playwright Chromium against uvicorn on a migrated copy of data/demo.sqlite in the scratchpad, user 1 made admin there; never data/budget.sqlite). Change: dialog.html aria-modal, static/rd/js/dialog.js (Tab and Shift+Tab wrap inside the open dialog, focus returns to the trigger on close, #main fallback, MutationObserver restore on HTMX swap removal). No visual change intended.

Scripts: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/fe/harness.py`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/fe/audit.py`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/fe/forced.py`; raw results `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/fe/result.json`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/fe/result_forced.json`. Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/87081c8f-f91c-4bf8-b854-5ac7a8e73b9c/scratchpad/fe/shots/<1440|1024|375>__<scenario>.png` (dialog open per scenario, `__load` full-page per route, `new-entry-invalid`, `forced-<code>`). I viewed 1440 new-entry-invalid and 375 dev-sheet: dialog and sheet render unchanged (sheet docks full width at the bottom), no clipping.

## Routes x viewports (each at 1440 / 1024 / 375)

/dev/shell (row menu: standard, blocked, delete, invalid; plus sheet at 375), /accounts (new account, row menu edit, row menu delete), /ledger, /today, /plan (new entry on each; plan row menu "edit budget"), /settings/users (add user, invite by email), new-entry invalid save, forced 404/409/500 save. 55 scenario rows over 3 viewports; 125 diagnostic snapshots (page load, dialog open, after close).

## Diagnostics

| Sweep | Snapshots | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| all routes above, load / open / closed, 1440 | | false | 0 | 0 | see note | 0 |
| same at 1024 | | false | 0 | 0 | see note | 0 |
| same at 375 | 125 total | false | 0 | 0 | see note | 0 |

Note: the only console entries are Chromium's "Failed to load resource: ... 422 (Unprocessable Entity)" lines (5 per viewport) for the app's designed validation responses (the dev "invalid" dialog answers 422 on GET, and the new-entry server validation), and in the forced run the 404, 409 and 500 lines for the responses I forced. No pageerror, no other message.

## Focus behaviour (document.activeElement recorded after each action)

- Opening: focus lands inside the dialog (hero amount, or first field/button). Tab and Shift+Tab pressed 2 x (focusables + 3) times in every dialog: 0 steps landed outside the dialog. Last focusable + Tab -> Close button (first); first + Shift+Tab -> last (for example "[ create account ]", "[ save ]"). At 375 including the phone sheet (dev-sheet).
- Close with Esc and with the close button, each scenario opened twice: direct triggers (new account, new entry on ledger/today/plan at 1440 and 1024, the 375 "+ new entry" FAB, add user, invite by email) -> activeElement is the trigger itself (true for both closes, all viewports). Row-menu items (dev shell, account edit/delete, plan edit budget): the menu closes with the dialog, the item is hidden, so focus lands on that row's "Row menu" button, never body.
- Failing save: empty new entry submit shows the native "Please fill out this field." bubble under the amount, dialog stays open, focus in field-amount. Server 422 (amount without category): visible "Pick a category" line, focus on the category search button inside the dialog. Forced 404 ("That item was not found..."), 409 ("That item changed in the meantime...") and 500 ("Something went wrong on our side...") show a visible error in the dialog, which stays open with focus on [ save ]; not left looking saved. Esc after the invalid state returns focus to the new-entry trigger.

## Step 3b

1. Swap targets: #modal-root count is 1 in every snapshot (before open, open, after close); the dialog replaces content in it.
2. Failing saves visible: yes, 404/409/500 forced and real 422 (above).
3. Templates: diff of templates is only `aria-modal="true"` twice in fragments/dialogs/dialog.html; no arithmetic, float, set or literals.
4. Money formatting and 5. rendered numbers: no template number changes; not applicable.
6. IDs and listeners: duplicateIds 0 after every swap; no new HX-Trigger events.
7. Scratch data only: yes.

## Findings

None. (A first harness check for the empty submit looked for a server-side error element and found none because the browser blocks the submit natively; this is the intended behaviour, not a defect.)
