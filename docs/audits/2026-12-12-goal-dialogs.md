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
CHECK-UI: PASS (colours, lengths, tokens; HINT new-template goal-form.html, covered by the handoff)
ROUTES: /goals/new[default, 422 currency, 422 name+deadline, 422 target], /goals/1/edit[kind locked, 2 allocations], /goals/3/edit[net worth], /goals/7/edit[no allocations, long name and note] x 1440/1024/375 x light/dark. Opened from /accounts into #modal-root on a scratch copy of data/demo.sqlite. Every row: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0, consoleErrors 0 (only the browser's 422 line after a forced invalid save). Screenshots: scratchpad shots/<case>__<width>__<theme>[__bottom].png, board renders ref_<page>__<width>__<theme>.png.
Checked against the board: the shared rd-dialog shell (dialog.js, focus, phone sheet) is an acceptable base-UI choice; native date input (as edit-transaction, edit-planned) and the text currency input (as the account dialog) are acceptable deviations; colour presets from category_colors follow #282 and G1.1.
FINDINGS:
  - RETURN handoff /goals/new[default, errors] @ 1440/1024/375 light+dark: kind is a segmented control with one static hint for both kinds; the board draws two choice cards, each with its own description. The deviation's reason is false: rd-gchoice, rd-gfieldset, rd-gcolour, rd-gswatch and rd-goal-tag are in goals.css (896-1190) and app.bundle.css, and they work inside the shared shell. Use the cards, or give a real reason. (new__1440__light.png vs ref_new__1440__light.png; goal-form.html:36-58)
  - RETURN handoff /goals/new, /goals/{id}/edit @ all widths and themes: the preview is the uppercase category chip (EMERGENCY FUND), not the board's goal tag (colour cell plus name, as on the goal list). The same false reason is given. (edit1_alloc__1440__dark.png vs ref_edit__1440__dark.png; goal-form.html:101-104)
  - RETURN handoff /goals/new[net worth] @ all: the "Today: 71,400.00" hint is dropped with the reason "no view-model field". dialog_context belongs to this item, and services.fortune owns the value. Add the hint or give a reason that holds. (new_errors__1440__light.png vs ref_new--errors__1440__light.png; goal_forms.py dialog_context)
  - RETURN handoff /goals/{id}/edit, /goals/new @ all: differences not on the deviation list. The edit currency is read-only (the board has a select; fine under G1.1, but list it). The target shows as "20000.00", left aligned, where the board has "6,000.00", right aligned. At 375 target and currency stack where the board keeps one row. (edit1_alloc__1440__dark.png, new__375__light.png)
  - ESCALATE handoff/requirements: the picker offers the category presets (#282, G1.1), and four of the ten have no goal colour rule: tangerine, leaf, jade, magenta (goals.css:603-675). The goal list, detail and shelf the handoff draws use data-goal-color, so those goals fall back to the default colour unless the pages render data-color. Which palette do goal pages use? (category_colors.py:71-82)
  - ESCALATE requirements: the new--errors board shows "You're already past 60,000.00. Pick a target above 71,400.00." No rule in G1.x or services/goals.py rejects a net-worth target below today, so the app cannot show that state. Should it?
SUGGESTIONS:
  - Parse errors hide service errors: with target "abc", only the target error shows and the duplicate name waits for a second submit (goal_forms.py:69-76, create_from_form).
  - Add list="iso-codes" to the currency input, like the account dialog.
  - Net-worth goals: the board drops the currency field ("target · PLN"); the app still offers an editable currency.
  - Phone sheet hides cancel (base dialog.css:327); the board shows cancel under the primary. That is base-wide, so it is a designer note.
  - A long name wraps the preview chip to three uppercase lines at 375 (edit_noalloc__375__dark__bottom.png).
VERDICT: RETURN

## Round 1 fixes and sweep 2 (2026-12-12)
Kind cards (rd-gchoice, each with its description; net worth card ends "Today: 34,439.69." from `services.fortune` via `goals.fortune_today`), goal-tag preview with ellipsis, target grouped and right aligned with the currency beside it at 375, net-worth floor ("You're already past 30,000.00. Pick a target above 34,439.69.", G1.2 in requirements), full palette rules, parse and service errors together, ISO datalist, net-worth goals without the currency field.
Sweep 2: `/goals/new` (default, net worth card, floor error, 80-character name, tangerine swatch), `/goals/1/edit`, `/goals/3/edit` x 1440/1024/375 x light/dark, 18 rows: horizontalScroll=false, overflowingElements=[], duplicateIds=[] (also after the 422 swap), requestFailures=[], consoleErrors only the browser's 422 line after the forced error. Dialog scrollWidth equals clientWidth (520; 375 sheet). Long name: preview tag stays one line (20 px high, name clipped with an ellipsis). Net worth card: currency field hidden, "PLN" aside shown. Tangerine swatch: preview cell rgb(249, 115, 22).
Screenshots viewed: new floor error (light 1440), new (light 375). The UI review round 2 is pending.
