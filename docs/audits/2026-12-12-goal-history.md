# Frontend audit 2026-12-12: T-GS28 edit and delete allocation history rows

Item T-GS28 (#310), branch `wi/feat/goals/T-GS28`.
Change: `fragments/dialogs/goal-allocation-edit.html` (new), `web/goal_allocation_edit.py` (dialog context, live line, save), `goal_allocation_view.edit_preview`, the row menu items already in `detail-history.html` (edit, delete, cancel).
Design-Ref: `docs/design/specs/goal-allocation-edit.md`, `docs/design/goals-starter/pages/goals/detail--history-menu.html`, `allocation-edit.html`, `allocation-edit--error.html`, `detail--allocation-deleted.html`.

## Audit result (frontend-visual-audit skill diagnostics, scratch copy of data/demo.sqlite, password login, real clicks)

Method: uvicorn on a scratch DB copy, Chromium via Playwright with `scripts/audit_frontend.py` DIAGNOSTIC_JS, run under the heavy lock. Per viewport and scheme a fresh login, then on `/goals/1` (Emergency fund, two allocate rows): open the first history row menu, click `edit`, type an amount above free and save (422), click the quick fix, type 123.45, wait for the live line, save, open the menu again, click `delete`, click `undo` in the toast.

Routes x viewports: `/goals/1` x 1440, 1024, 375 x light, dark: 7 steps each (detail, menu open, edit default, edit error, quick fix, saved, delete toast, undone), 42 screenshots.
Per row: horizontalScroll=false, overflowingElements=0, duplicateIds=[], requestFailures=[]. consoleErrors: 0 except the browser's own "Failed to load resource: 422" line on the forced over-limit save (same page, shared listener); no page script error.
Observed values: default dialog amount 4500.00 and line "Emergency fund becomes 14,500.00 of 20,000.00 · Investments A free goes to 3,191.29"; error "▲ Only 7,691.29 PLN is free in Investments A." with `[ save changes ]` disabled; quick fix fills 7,691.29 and enables save; typing 123.45 shows "becomes 10,123.45 of 20,000.00 · Investments A free goes to 7,567.84"; after save the first row is "11 DEC + allocate Investments A +123.45 PLN 123.45"; delete leaves 1 row and shows the toast "Allocation deleted · +123.45 PLN, Investments A." with `undo`; undo brings the row back (2 rows).
Screenshots viewed: menu (light 1440), edit error (light 1440, dark 375), edit default (light 375), delete toast (light 375).

## Step 3b
- Template: no `float`, `/ 100`, `* 100`, no arithmetic and no `set` block; every figure (aside, line, error, quick fix) is a string built in `web/goal_allocation_edit.py` / `goal_allocation_view.py` from `domain.money`.
- Rendered numbers equal the service values, asserted in `tests/unit/web/test_goal_history_menu.py` (aside "1,400.00 EUR free with this row", line "6,150.00 of 8,000.00 ... Revolut free goes to 900.00 EUR", error "Only 1,400.00 EUR is free in Revolut.", release error "Only 5,000.00 PLN is held for Vacation in mBank Savings.", progress 5,720.00 -> 6,720.00 after a release is deleted).
- hx-target: the form posts to the default `#modal-root`; the live line swaps `#allocation-result` and the unit label out of band; one element each, no duplicate ids after the swaps.
- Failing saves are visible: amount above the limit, bad amount and bad date each render a `▲ message` line at their field (asserted), the quick fix reopens the dialog filled in.
- No `<script>`, no inline `style`, no `.style.` in JS.
- Scratch data only; `data/budget.sqlite` untouched.

## Design deviations
- The event and account fields are read-only inputs, not a combobox: the service never changes an allocation's account or kind (G1.3), so the "account combobox" of the spec text is shown as the fixed account with its `<X> free with this row` aside (the board draws the combobox role on the same read-only look).
- `[ save changes ]` is never disabled (the board draws it disabled in the error state): the server re-validates every save, as in the allocate dialog.
- Delete is at once from the menu (no confirm), with the undo toast, as the spec.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/goal-allocation-edit.md
CHECK-UI: PASS (HINT new-template goal-allocation-edit.html, covered by the handoff)
ROUTES: /goals/1[menu, edit, error, retype after 422 + save, quick fix, saved, deleted toast, undone], /goals/5[release menu, release edit, release error] x 1440/1024/375 x light/dark (real clicks, scratch demo copy; 0 hscroll, overflow, dup ids, request failures; console only the forced 422)
FINDINGS:
  - Round 1 RETURNs closed by 45fc0dfa (implementer's fixes: submit never disabled; aside without currency, stacked under the name below 48rem; menu heading with the event; grouped default amount that parses):
    - save after 422: save enabled in every error state; typing 100.00 and saving closes the dialog and the row shows +100.00 PLN, all 6 width x theme runs (shots-r2/results.json `*-05c-saved-after-retype`).
    - 375 account name: "Investments A" in full, aside "7,691.29 free with this row" below it (shots-r2/r2-still-375-dark-error.png).
    - phone menu heading: "+123.45 PLN · allocate" and "−1,500.00 PLN · release" (r2-still-375-light-menu.png, 375-dark-11-release-menu.png).
SUGGESTIONS:
  - none blocking; release wording, delete toast + undo and the live line match the spec.
VERDICT: PASS
