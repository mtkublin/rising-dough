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
- The dialog keeps the shared rd-dialog shell (dialog.js open and focus handling, the phone sheet) and uses the board's rd-gfield, rd-gchoice kind cards and rd-goal-tag preview inside it. The board's own rd-gdialog frame is not used, for that reason.
- Native date input for the deadline (as edit-transaction, edit-planned) and a plain 3-letter currency input with the ISO datalist (as the account dialog); the board draws a text date and a select.
- The currency is read-only on edit (G1.1, currency is immutable); the board draws a select there. A net-worth goal hides the currency (base currency) and shows it as an aside in the target field ("PLN"), as the board's "target · PLN".
- Colour: the board's aria-pressed swatch buttons need script, so the swatches are the category dialog's radio swatches (ten presets plus the goal's own); the preview is the goal tag. Goals render all presets: goals.css maps tangerine, leaf, jade, magenta to the goal tokens of the same hue.
- Phone sheet hides cancel (base dialog.css), the board shows it; base-wide, not changed here.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/goals/edit.html,docs/design/goals-starter/pages/goals/new--errors.html,docs/design/goals-starter/pages/goals/new.html
CHECK-UI: PASS (HINT new-template goal-form.html, covered by the handoff)
ROUTES: /goals/new[default, 422 currency+name+target, 422 net-worth floor+deadline, 422 name+target], /goals/1/edit[kind locked], /goals/3/edit[net worth], /goals/7/edit[no allocations, long name] x 1440/1024/375 x light/dark (round 2 at 914f27e3, scratch demo copy). Every row: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0, consoleErrors 0 (except the browser's 422 line after a forced invalid save).
FINDINGS (round 1, re-checked; all closed):
  - closed: kind is now the board's rd-gchoice cards, each with its description (nw_floor__1440__light.png).
  - closed: the preview is the goal tag (colour cell, name, ellipsis) (edit_noalloc__1440__light.png).
  - closed: the net-worth card shows "Today: 34,439.69" from the fortune owner.
  - closed: the target is grouped and right-aligned; target and currency share a row at 375; the deviations (read-only edit currency, net worth hides the currency) are listed above.
  - closed ESCALATE (orchestrator decision under the no-stop run policy, 914f27e3): the full category palette is kept, and goals.css maps tangerine, leaf, jade and magenta to same-hue goal tokens; the net-worth floor rule is adopted (requirements G1.2), and its error renders with the board copy "You're already past 20,000.00. Pick a target above 34,439.69." on the target field (nw_floor__1440__dark__bottom.png).
  - Parse and service errors now show together (name + target, multi_err__375__dark.png).
SUGGESTIONS:
  - The deadline error says "Deadline is at most 60 months away"; the board says "Net-worth goals reach up to five years out: by nov 2031 at the latest." (service copy).
  - With an invalid currency the target error reads "Target must be greater than zero" for "abc"; "Enter a target amount" fits better.
  - The read-only edit currency looks like an editable field; muted styling would signal that it is locked.
  - The phone sheet hides cancel (base-wide).
VERDICT: PASS
