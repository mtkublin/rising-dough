# Frontend audit 2026-12-12: T-GS06f allocate and release dialogs

Item T-GS06f (#283), branch `wi/feat/goals/T-GS06f`. Change: `fragments/dialogs/goal-allocate.html` (allocate; one template for the default, EUR and error states), `goal-release.html` (includes it with `release` true), `fragments/goals/allocation-result.html` (the live result line), `web/goal_allocation_view.py` (display strings), `web/goal_forms.py` dialog context, `GET ?use=&op_date=` on both routes (quick fix), a `disabled` key for the primary action in `dialogs/dialog.html`.
Design-Ref: `docs/design/goals-starter/pages/goals/allocate.html`, `allocate--error.html`, `allocate--eur.html`, `release.html`, `release--error.html`.

## Routes and diagnostics
Dialogs opened on a scratch copy of `data/demo.sqlite` (one account changed to EUR with 1,400.00 EUR free and EUR/PLN 4.30; password login), Chromium via Playwright, `scripts/audit_frontend.py` DIAGNOSTIC_JS, one context per viewport and theme, heavy lock. Opened from the `[ allocate ]` and `release` links on `/goals/<id>` and, for the error state, through the same `htmx.ajax` swap on `/plan?tab=goals`.

| Scenario | Viewport | Theme | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|----------|----------|-------|------------------|---------------------|--------------|---------------|-----------------|
| allocate PLN (New laptop), allocate EUR (Emergency fund), release (Vacation) | 1440, 1024, 375 | light, dark | false | 0 | 0 | 0 | 0 |
| allocate error, release error (forced 422) | 1440, 1024, 375 | light, dark | false | 0 | 0 | 1 (browser's own "Failed to load resource: 422" line for the intentional invalid save) | 0 |

30 rows. Dialog scrollWidth equals clientWidth in every row (520 on desktop and tablet, the phone sheet at 375). The dialog stayed open and the swap kept ids unique after the 422.
Values seen (1440 light): PLN line `→ New laptop becomes 2,200.00 of 6,000.00 · 1,453.04 stays free` (1,000.00 from Savings, 2,453.04 free in the demo data); EUR line `→ Emergency fund becomes ≈ 15,790.00 of 20,000.00 · 300.00 EUR ≈ 1,290.00 PLN at 4.30 today · 1,100.00 EUR stays free` (the board's string); the amount label unit follows the account (`· EUR`); error `▲ Only 2,453.04 PLN is free in Savings.` with `use 2,453.04 · all it has free` and the submit disabled; release error `▲ Only 9,300.00 PLN is held for Vacation in Investments A.` with `use 9,300.00 · all it holds`, submit disabled.
Screenshots viewed: allocate PLN (light 1440, light 375), allocate error (light 375, dark 375), release error (light 1440), allocate EUR (light 1440, 1024). Full-page captures of the tallest pages caught the dialog mid fade (Playwright resizes the viewport for a full-page shot and the dialog transition restarts); a second pass with viewport shots shows it settled.

## Step 3b
- Templates: no arithmetic, `float` or `set`; every figure is a string from `web/goal_allocation_view.py` (money via `domain.money`, the rate from `services.fx` `rate_for`, the preview from `services.goal_allocations.preview_allocation`). No inline `style`, no `<script>`.
- Rendered value equals the service value: the live line for 300.00 EUR on Emergency fund (14,500.00 of 20,000.00, rate 4.30) is the board string, asserted in `tests/unit/web/test_goal_allocate_dialogs.py`; the PLN line, the account labels (`mBank Savings · 3,800.00 PLN free`), the quick fixes (3,800.00 free, 1,000.00 left to target, 5,000.00 held) and the stored rows (30,000 EUR minor, -130,000 PLN minor) are asserted too.
- Failing saves: no account, bad amount, over free, over held, a liability account and a bad date each answer 422 with a `▲ message` next to the field, the typed values kept and the DB unchanged (`tests/unit/web/test_goal_allocate_dialogs.py`, `tests/contract/test_goal_allocations.py`). A second user's goal or account is a 404 and absent from the account list.
- HTMX contract: the dialog posts to `#modal-root`; the live line swaps into `#allocation-result` (account select and amount input) and updates `#allocation-unit` out of band; a successful save sends `today-stale` (detail, list and Today refetch) and closes the dialog.

## Deviations from the package
- The account is a native select (option text `Savings · 2,453.04 PLN free`), not the board's combobox with a listbox: the combobox needs script that only the category picker has; the free and held figures are in the option text, not an aside.
- The goal field is a disabled single-option select (the board draws a select of all goals); the date is a native date input (as the other goal dialogs).
- The dialog uses the shared rd-dialog shell (band, close, phone sheet), as T-GS06e; the quick-fix button is a GET that reopens the dialog with the limit filled in (the board's `data-gquick` needs script), so the disabled submit comes back enabled.
- With the submit disabled after an over-limit save, a smaller amount can only be reached through the quick fix or by reopening the dialog (the board enables it by script).
- The release dialog has no live result line (the board's `→ Vacation becomes ...`): the route serves the allocate preview only.
- Error copy ends with a period, as the boards; the service text has none, the template adds it.

## UI review
(for the ui-reviewer)
