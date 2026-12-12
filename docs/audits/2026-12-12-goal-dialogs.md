# Frontend audit 2026-12-12: T-GS06e new and edit goal dialogs

Item T-GS06e (#282), branch `wi/feat/goals/T-GS06e`.
Change: `fragments/dialogs/goal-form.html` (one template for `GET /goals/new`, `GET /goals/{id}/edit` and the 422 re-render), `web/goal_forms.py` dialog context, colour presets from `domain/category_colors.py` (ADR-0048).
Design-Ref: `docs/design/goals-starter/pages/goals/new.html`, `new--errors.html`, `edit.html`.

## Audit result (frontend-visual-audit skill diagnostics, scratch copy of data/demo.sqlite plus the demo goals, password login as admin)

Method: uvicorn on a scratch DB copy, Chromium via Playwright with `scripts/audit_frontend.py` DIAGNOSTIC_JS, run under the heavy lock. The Plan goals tab and detail page are not on this branch yet (T-GS06c, T-GS06d), so each dialog was opened from `/accounts` with `htmx.ajax('GET', <dialog route>, target #modal-root)`, the same swap a `[ new goal ]` link performs.

Routes x viewports: `/goals/new`, `/goals/1/edit` (Emergency fund, 2 allocations, kind locked), `/goals/2/edit` (Vacation, 1 allocation) at 1440, 1024, 375, light and dark: 18 rows.
Per row: horizontalScroll=false, overflowingElements=[], duplicateIds=[], requestFailures=[], dialog open. Dialog scrollWidth equals clientWidth in every row (520 at 1440 and 1024, 375 on the phone sheet).
consoleErrors: 0 on every row except those following the forced 422 below, where the one entry is the browser's own "Failed to load resource: 422" line for the intentional invalid save (same page, shared listener); no page script error.

Forced error state (light and dark at 1440): kind net worth, name "100k net worth", target 100000.00, deadline 2032-01-31, Create. Result: HTTP 422, dialog re-rendered in place, the deadline field shows "▲ Deadline is at most 60 months away" (the demo DB already has a goal named "100k net worth", so the name field also shows its error line), duplicateIds=[] after the swap. Picking the sky swatch moved the preview chip to `data-color="sky"`.

Screenshots viewed: edit (light 1440), new (light 375 sheet), new with errors (dark 1440). Checked: band with title and close, kind read-only line on edit, fields stacked, 10 colour swatches plus default colour, preview chip, cancel and save actions; the 375 sheet fills the width with no horizontal scroll.

## Step 3b
- Template: no `float`, `/ 100`, `* 100` or arithmetic; no `set` block (the `tpl-set` guard allowance stays 0); `net_worth` and `kind_locked` come from the context. The target is printed from the view model string `format_major(goal.target_amount, goal.currency)`.
- Rendered number equals the service value: edit of Vacation seeded at 600000 minor renders `6000.00` (asserted in `tests/unit/web/test_goal_dialogs.py`); Emergency fund renders `20000.00`.
- hx-target: the form posts with the default `#modal-root` target; one element, before and after the swap. No `<script>` or inline `style` in the template (asserted: no `style=` in the new dialog).
- Failing saves visible: every service or parse error (name, target, currency, deadline, kind) renders a `▲ message` line next to its field (asserted per field in `tests/contract/test_goals.py` and the dialog tests); unknown or service-level keys fall back to the dialog-level line. 404 and 500 answers were not forced in this run; they are the shell's global handlers.
- Money formatting by currency: the target is edited in major units of the goal's own currency; a JPY or EUR goal was not part of this run (PLN demo goals only).
- Scratch data only; `data/budget.sqlite` untouched.

## Deviations from the package
- The handoff `rd-gdialog` kind choice cards, text date input and swatch buttons are not in the app bundle; the dialog uses the shared dialog shell, segmented kind control (hint text below instead of per-card descriptions), the category dialog's swatch and preview markup, and a native date input. The "Today: 71,400.00" net-worth hint and "target · PLN" label of `new--errors.html` are not rendered (no view-model field for them in this item).
- Colour stored as the preset name (`sky`, `teal`), rendered as `data-color`; presets are the category dialog's ten, plus the goal's own preset when it is another one.
