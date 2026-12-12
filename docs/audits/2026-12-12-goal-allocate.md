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
ROUTES: /plan?tab=goals row menu and /goals/<id> actions -> allocate[open, PLN line, over-free 422, quick fix, EUR line], release[open, line, over-held 422], resubmit after 422, target reached (round 1, loaf toast) x 1440/1024/375 x light/dark
Round 1 (2f927f74) returned two findings: no result line after the quick fix, and `amount ·` with no unit. Round 2 fixes (16b8aa40): line rendered server-side on the quick-fix reopen and the 422 (`allocation-line.html`), `if unit` label guard, phone goal select ellipsis with title and aria-label, release preselects the only holding account.
Round 2 re-check on a fresh scratch copy of demo.sqlite (Checking EUR in EUR, EUR/PLN 4.30), 48 captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0, consoleErrors only the browser's 422 line; every 422 left goal_allocations unchanged and focused the invalid amount. Closed: quick fix shows `→ New laptop becomes 3,653.04 of 6,000.00 · 0.00 stays free` with `amount · PLN`; allocate open shows `amount`; release opens on `Investments A · 9,300.00 PLN held`; goal select ends in `…` at 375. Listed deviations accepted (none changes the flow).
FINDINGS:
  - RETURN UX release[over-held 422, and the live line] @ 1440/1024/375 light+dark: the result line under the `▲ Only 9,300.00 PLN is held` error reads `→ Vacation becomes −90,699.00 of 8,000.00 · Investments A free goes to 103,190.29`, a negative goal and an impossible free balance with no marker; allocate flags its case (`more than is free`) and release--error draws no line (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/5a7a342b-4c47-4276-998c-61e2c9b30756/scratchpad/shots/release-error_375_light.png, src/budget_planner/web/goal_allocation_view.py:107, release branch has no over-held check)
SUGGESTIONS:
  - Over-free allocate line says `becomes 1,001,199.00 of 6,000.00, goal reached`; drop `goal reached` when the amount is over the limit.
  - Hide or disable accounts with negative free in the allocate list.
  - Dark theme: the shared dialog backdrop barely dims the page (shell-wide).
VERDICT: RETURN

## UI review round 3
Release above what the account holds: the 422 re-render shows no result line (field error and `use 9,300.00 · all it holds` only); the live preview reads `→ more than is held` (no negative goal, no impossible free figure). Over-free allocate drops `goal reached` (`→ New laptop becomes 100,002,299.00 of 6,000.00 · more than is free`). The allocate list hides accounts with negative free money (service: nothing can be allocated from them). Re-audit on a scratch DB at 1440/375, light and dark (12 captures): horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0, consoleErrors only the browser's 422 line. UI review: left for the reviewer.
