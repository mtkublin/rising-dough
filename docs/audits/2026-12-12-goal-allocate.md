# Frontend audit 2026-12-12: T-GS06f allocate and release dialogs

Item T-GS06f (#283), branch `wi/feat/goals/T-GS06f`. Change: `fragments/dialogs/goal-allocate.html` (allocate; one template for the default, EUR and error states), `goal-release.html` (includes it with `release` true), `fragments/goals/allocation-result.html` (the live result line), `web/goal_allocation_view.py` (display strings), `web/goal_forms.py` dialog context, `GET ?use=&op_date=` on both routes (quick fix), a `disabled` key for the primary action in `dialogs/dialog.html`.
Design-Ref: `docs/design/goals-starter/pages/goals/allocate.html`, `allocate--error.html`, `allocate--eur.html`, `release.html`, `release--error.html`.

## Routes and diagnostics
Dialogs opened on a scratch copy of `data/demo.sqlite` (one account changed to EUR with 1,400.00 EUR free and EUR/PLN 4.30; password login), Chromium via Playwright, `scripts/audit_frontend.py` DIAGNOSTIC_JS, one context per viewport and theme, heavy lock. Opened from the `[ allocate ]` and `release` links on `/goals/<id>` and, for the error state, through the same `htmx.ajax` swap on `/plan?tab=goals`. Screenshots are viewport shots taken after the dialog fade settled (1 s).

| Scenario | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|----------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| allocate PLN (New laptop), allocate EUR (Emergency fund), release with live line (Vacation) | 1440, 1024, 375 | light, dark | false | 0 | 0 | 0 | 0 |
| allocate error, release error (forced 422), resubmit after the error | 1440, 1024, 375 | light, dark | false | 0 | 0 | 1 per forced 422 (the browser's own "Failed to load resource: 422" line) | 0 |

36 rows (round 2, after the fixes below). Dialog scrollWidth equals clientWidth in every row (520 on desktop and tablet, the phone sheet at 375).
Values seen (1440 light): PLN line `→ New laptop becomes 2,700.00 of 6,000.00 · 953.04 stays free`; EUR line `→ Emergency fund becomes ≈ 15,790.00 of 20,000.00 · 300.00 EUR ≈ 1,290.00 PLN at 4.30 today · 1,100.00 EUR stays free` (the board's string); release line `→ Vacation becomes 8,000.00 of 8,000.00, still reached · Investments A free goes to 4,491.29`; the amount label unit follows the account; error `▲ Only 1,953.04 PLN is free in Savings.` with `use 1,953.04 · all it has free`; release error `▲ Only 9,300.00 PLN is held for Vacation in Investments A.` with `use 9,300.00 · all it holds`. After a 422 the submit is enabled: typing 100.00 and saving closed the dialog (resubmit row).
Screenshots viewed: allocate EUR (light 1440), release (light 1440), resubmit (light 1440, detail refreshed with the flash), allocate error (light 375, dark 375), allocate PLN (light 375).

## Round 2 changes (coordinator)
- One public rate formatter, `web.goal_views.rate_text`, used by the detail page and the dialog line; the copy is gone.
- The submit stays enabled after an over-limit 422 (the server re-validates, so a still-too-large amount is a 422 again); a smaller amount saves (test `test_after_an_over_limit_422_a_valid_amount_saves`).
- The release route takes `amount` and returns the board's result line (negative preview through `preview_allocation`).
- At 375 the amount and date stack in the allocation form (`pages/goals.css`, tokens only), so the date is no longer clipped.
- `preview_response` moved to `web/goal_allocation_view.py` (size guard on `goal_forms.py`).

## Step 3b
- Templates: no arithmetic, `float` or `set`; every figure is a string from `web/goal_allocation_view.py` (money via `domain.money`, the rate from `services.fx` `rate_for`, the preview from `services.goal_allocations.preview_allocation`). No inline `style`, no `<script>`.
- Rendered value equals the service value, asserted in `tests/unit/web/test_goal_allocate_dialogs.py`: the EUR line, the PLN line, the release line (3,700.00 of 8,000.00, free goes to 5,100.00), account labels, quick fixes (3,800.00 free, 1,000.00 left to target, 5,000.00 held) and the stored rows (30,000 EUR minor, -130,000 PLN minor).
- Failing saves: no account, bad amount, over free, over held, a liability account and a bad date each answer 422 with a `▲ message` next to the field, the typed values kept and the DB unchanged. A second user's goal or account is a 404 and absent from the account list.
- HTMX contract: the dialog posts to `#modal-root`; the live line swaps into `#allocation-result` (account select and amount input, both dialogs) and updates `#allocation-unit` out of band; a successful save sends `today-stale` and closes the dialog.

## Deviations from the package
- The account is a native select (option text `Savings · 1,953.04 PLN free`), not the board's combobox with a listbox: the combobox needs script that only the category picker has; the figure is in the option text, not an aside.
- The goal field is a disabled single-option select (the board draws a select of all goals); the date is a native date input (as the other goal dialogs).
- The dialog uses the shared rd-dialog shell (band, close, phone sheet), as T-GS06e; the quick-fix button is a GET that reopens the dialog with the limit filled in (the board's `data-gquick` needs script).
- The submit is not disabled after an over-limit save (the board disables it by script); the server re-validates.
- At 375 amount and date stack instead of sharing a row.
- Error copy ends with a period, as the boards; the service text has none, the template adds it.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/goals/allocate--error.html,docs/design/goals-starter/pages/goals/allocate--eur.html,docs/design/goals-starter/pages/goals/allocate.html,docs/design/goals-starter/pages/goals/release--error.html,docs/design/goals-starter/pages/goals/release.html
CHECK-UI: PASS (HINT new-template x3, covered by the handoff layer)
ROUTES: /plan?tab=goals row menu and /goals/<id> actions -> allocate[open, PLN line, over-free 422, quick fix, EUR line], release[open, line, over-held 422], resubmit after 422, target reached (loaf toast) x 1440/1024/375 x light/dark
Scratch copy of demo.sqlite (Checking EUR set to EUR, EUR/PLN 4.30). All 48 captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0; consoleErrors only the browser's 422 line. Each 422 left goal_allocations unchanged; focus lands on the invalid amount (aria-invalid, aria-describedby to the `▲` line); Tab stays in the dialog. A valid amount after the 422 saved (+100.00, flash); reaching the target sets first_reached_at and shows `Emergency fund reached. Loaf baked.` (1440 light) and `New laptop reached. Loaf baked.` (375 dark). Lines match the service: 1,200.00 + 1,000.00 = 2,200.00; 300.00 EUR x 4.30 = 1,290.00; release 3,191.29 + 1,300.00 free = 4,491.29. Listed deviations (native select, GET quick fix, shared dialog shell, submit enabled after 422, phone stack) accepted: none changes the flow.
FINDINGS:
  - RETURN handoff /plan?tab=goals allocate[quick fix] @ 1440/1024/375 light+dark: the quick fix reopens the dialog with account and amount filled but no result line; the board shows the line whenever an account and amount are set, so the user confirms blind (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/shots/alloc-quick_1024_light.png, src/budget_planner/web/templates/fragments/dialogs/goal-allocate.html:96 renders #allocation-result empty on every GET and 422)
  - RETURN handoff /goals/<id> allocate[open], release[open] @ 1440/1024/375 light+dark: amount label reads `amount ·` with a dangling separator before an account is chosen (board: `amount · PLN`) (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/shots/alloc-open_375_light.png, goal-allocate.html:54; allocation-result.html:5 has the `if unit` guard, the dialog does not)
SUGGESTIONS:
  - Release: preselect the account when one account holds money for the goal (board release.html opens filled).
  - Allocate list offers accounts with negative free (`Everyday Spending · -119.86 PLN free`); hide or disable them.
  - At 375 the disabled goal select clips (`New laptop · 1,200.00 of 6,0`).
  - Dark theme: the shared dialog backdrop barely dims the page (board dims it); shell-wide, not this change.
VERDICT: RETURN

## UI review round 2
Fixes for the RETURN: the dialog renders the result line server-side whenever an account and amount are set (quick-fix reopen and the 422 re-render, from the same `preview_line` as the live swap; shared fragment `allocation-line.html`); the amount label shows the unit only with an account; the release dialog preselects the only account that holds money; the disabled goal select ends in an ellipsis at 375 (full text in its title and aria-label).
Re-audit on a scratch DB, allocate open, quick-fix reopen (`use=3,800.00`) and release open at 1440/1024/375, light and dark (18 captures): horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0. Quick fix shows `→ New laptop becomes 6,100.00 of 6,000.00, goal reached · more than is free` and `amount · PLN`; allocate open shows `amount` with no line; release open shows `amount · PLN` with the account chosen. The negative-free account in the allocate list and the dark backdrop stay open suggestions (the backdrop is shell-wide). UI review: left for the reviewer.
