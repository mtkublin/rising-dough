# Frontend visual audit: guide v5 deferred rows (#813)

Change: `fragments/ledger/upcoming-row.html` (the description cell carries `data-guide-pin="7"` on the guide's bill row),
`web/ledger_upcoming_view.py` and `web/ledger_data.py` (flag that row), `web/guide_copy.py`, `web/guide_view.py`
(`needs` facts `planned_row` and `bill_row`), `web/guide_copy_steps.py`, `web/guide_view_facts.py`, `web/guide_page.py`
(the Accounts tour reads the net worth), `domain/guide.py` (`NetWorthFact`), `services/guide_facts.py` (net worth through
`fortune` and the FX owner, `FACTS_QUERY_BUDGET` 20). Branch `wi/feat/guide-rework/813`, base `origin/feat/guide-rework`.

Run: `frontend-visual-audit` diagnostic on the e2e `live_server` (temp DB, never `data/budget.sqlite`), prod CSP
enforced. Viewports 1440x900, 1024x768, 375x812, light and dark. The visual-auditor fills the signals and the review.

## Routes and states

| State | Route | Setup | Checked |
|---|---|---|---|
| step 8 done, bill due this period | `/ledger?view=upcoming` | one monthly bill, next date in this period | one point "Your bill. Due 25 nov. Once its category has a budget, it counts as committed." lights the bill row's description cell (slot 7), badge 1, pager "1 of 1" |
| step 8 done, bill in a later period | `/ledger?view=upcoming` | bill starts next period | no point, no badge, no pager count |
| step 9 done, item in this period | `/ledger?view=upcoming` | planned in 7 days | Promote (3) and menu (4) points as before |
| step 9 done, only a later-period item | `/ledger?view=upcoming` | planned next period, no other row | both points dropped, body reads the later-period line, no pager count |
| accounts tour, one currency | `/accounts` | one PLN account, 4,240.00 | point 6 "... Your net worth is 4,240.00 PLN." |
| accounts tour, two currencies | `/accounts` | PLN 4,240.00 plus 100.00 EUR at a cached 4.30 | point 6 "... Your net worth is 4,670.00 PLN, converted to PLN." equals the hero figure |
| accounts tour, no cached rate | `/accounts` | EUR account, no rate | point 6 keeps "... in PLN." |

## Behaviour contract (Step 3b)

1. No template arithmetic: the one template edit is a conditional attribute on an existing cell; the net worth goes through
   `compute_fortune` and `money.format_figure`, the date through `view_models.day_month`.
2. Rendered equals service: `tests/contract/test_guide_deferred_rows.py` asserts the exact strings (bill point, slot 7 on
   the bill row only, the net worth with two currencies and the single-currency and missing-rate variants); a second
   user's rows are absent (their bill carries no slot, their account does not move the total).
3. A failing save keeps the existing flash paths; this change adds none.
4. Guide JS unchanged.

## Design deviations

- The bill point has no handoff board of its own: v5 names the row, not the page. It reuses the Upcoming tour's lit-row
  treatment on the description cell (slot 7, the next free slot of the page: 1 to 6 are the range bar, overdue, promote,
  menu, tags and the filter).
- The Net worth point reads "Everything you own minus what you owe. Your net worth is {net_worth}." plus "converted to
  {base_currency}" for foreign accounts: v5 gives the two clauses, not their joining; the spec's Differences list the
  wording. The done cards of steps 1 and 2 keep "{account} and {n} more are in" (no net worth clause).
- Step 9 drops its two points with an item in a later period (v5 keeps them): they would light no row (#811 UI review).

## Findings

Captured on the e2e `live_server` (temp DB, prod CSP, real clock 2026-12-26: period dec, bill and planned item due
28 dec, later-period item 7 jan), 1440x900, 1024x768, 375x812, light and dark (`emulate_media`); at 375 the peek was
also opened with its toggle where the card has one. Screenshots: the ui-reviewer's scratchpad `shots/<state>__<w>_<theme>.png`.

| State | 1440 | 1024 | 375 | Signals (all widths, both themes) |
|---|---|---|---|---|
| step 8 done, bill this period | hole 7 on the bill's description cell, badge 1, pager 1 of 1 | same | **no hole, no badge, no peek**: the card covers the row | hs false, overflow 0, dup ids 0, console 0, request failures 0 |
| step 9 done, item this period (comparison) | holes 3·4, badge 3·4 | same | peek closed and open: hole 4 on the menu button | 0 / 0 / 0 / 0 / 0 |
| step 9 done, only a later-period item | no points, no pager, body "Dinner is due 7 jan, in a later period..." | same | same | 0 / 0 / 0 / 0 / 0 |
| accounts tour, PLN only | point 4 "... Your net worth is 4,240.00 PLN.", hole 6 on the hero | same | same, peek closed and open | 0 / 0 / 0 / 0 / 0 |
| accounts tour, PLN 4,240.00 + EUR 100.00 at 4.30 | "... Your net worth is 4,670.00 PLN, converted to PLN." equals the hero 4,670.00 | same | same | 0 / 0 / 0 / 0 / 0 |
| accounts tour, EUR without a rate | "Everything you own minus what you owe, in PLN." | same | same | 0 / 0 / 0 / 0 / 0 |

Step 3b: the template edit is one conditional attribute (no arithmetic, `float` or literal); the bill date on the
card (28 dec) is the stored `next_due`; the net worth on the card equals the Accounts hero and 4,240.00 + 100.00 x 4.30;
no new form or HTMX target.

Blocking: at 375 the step 8 point lights nothing. Below 48rem `.rd-row__desc` is `display: contents !important`
(`static/rd/css/components/ledger.css:57`, restored to `block` only at `:330`), so the `td[data-guide-pin="7"]`
(`templates/fragments/ledger/upcoming-row.html:10`) has a 0x0 box, `box(7)` in `guide-spotlight.js` returns null, no
hole, no badge and no peek. Other pins do draw at 375 (step 9's menu, the accounts tour's balance and hero). The e2e
gate `if width >= 1024` (`tests/e2e/test_guide_chapter3.py:257`) hides this; the comment's peek reason is wrong.
Fix: carry the slot on an element with a box on phone (`.rd-row__title`, or the row), then drop the width gate.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[step 8 done, step 9 this period, step 9 later period only], /accounts[tour PLN, PLN+EUR rate, PLN+EUR no rate] x 1440/1024/375 x light/dark (375 peek closed and open)
FINDINGS:
  - RETURN handoff /ledger?view=upcoming[step 8 done] @ 375 light and dark: the "Your bill." point draws no hole, badge or peek; the slot sits on a `display: contents` cell with no box on phone, while step 9 and the accounts tour pins draw at 375 (shots/bill__375_light.png, shots/bill__375_dark.png vs shots/planned_2__375_light.png; components/ledger.css:57, fragments/ledger/upcoming-row.html:10, tests/e2e/test_guide_chapter3.py:257)
SUGGESTIONS:
  - Net worth with a foreign account reads "4,670.00 PLN, converted to PLN": the code is said twice. "Your net worth is 4,670.00 PLN, with other currencies converted to PLN." keeps both v5 clauses and reads cleaner (spec Differences, guide_copy_steps.py:150).
  - The step 8 hole lights the description cell only, not the amount; a whole-row hole would match "Your bill." better once the slot moves.
  - Accounts tour at 375, peek open: the pager reads "1 of 3" while the body says "4 things to know" (shots/accounts_eur_rate__375_dark_expanded.png); looks like the existing narrow-width point filter, not this change; worth a check in a later item.
VERDICT: RETURN
