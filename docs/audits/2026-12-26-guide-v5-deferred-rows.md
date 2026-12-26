# Frontend visual audit: guide v5 deferred rows (#813)

Change: `fragments/ledger/upcoming-row.html` (the bill's `<tr>` carries `data-guide-pin="7"` while the guide is on step 8; round 2),
`web/ledger_upcoming_view.py` and `web/ledger_data.py` (flag that row), `web/guide_copy.py`, `web/guide_view.py`
(`needs` facts `planned_row` and `bill_row`), `web/guide_copy_steps.py`, `web/guide_view_facts.py`, `web/guide_page.py`
(the Accounts tour reads the net worth), `domain/guide.py` (`NetWorthFact`), `services/guide_facts.py` (net worth through
`fortune` and the FX owner, `FACTS_QUERY_BUDGET` 20). Branch `wi/feat/guide-rework/813`, base `origin/feat/guide-rework`.

Run: `frontend-visual-audit` diagnostic on the e2e `live_server` (temp DB, never `data/budget.sqlite`), prod CSP
enforced. Viewports 1440x900, 1024x768, 375x812, light and dark. The visual-auditor fills the signals and the review.

## Routes and states

| State | Route | Setup | Checked |
|---|---|---|---|
| step 8 done, bill due this period | `/ledger?view=upcoming` | one monthly bill, next date in this period | one point "Your bill. Due 25 nov. Once its category has a budget, it counts as committed." lights the bill's row (slot 7), badge 1, pager "1 of 1" |
| step 8 done, bill in a later period | `/ledger?view=upcoming` | bill starts next period | no point, no badge, no pager count |
| step 9 done, item in this period | `/ledger?view=upcoming` | planned in 7 days | Promote (3) and menu (4) points as before |
| step 9 done, only a later-period item | `/ledger?view=upcoming` | planned next period, no other row | both points dropped, body reads the later-period line, no pager count |
| accounts tour, one currency | `/accounts` | one PLN account, 4,240.00 | point 6 "... Your net worth is 4,240.00 PLN." |
| accounts tour, two currencies | `/accounts` | PLN 4,240.00 plus 100.00 EUR at a cached 4.30 | point 6 "... Your net worth is 4,670.00 PLN, with other currencies converted to PLN." equals the hero figure |
| accounts tour, no cached rate | `/accounts` | EUR account, no rate | point 6 keeps "... in PLN." |

## Behaviour contract (Step 3b)

1. No template arithmetic: the one template edit is a conditional attribute on the existing row; the net worth goes through
   `compute_fortune` and `money.format_figure`, the date through `view_models.day_month`.
2. Rendered equals service: `tests/contract/test_guide_deferred_rows.py` asserts the exact strings (bill point, slot 7 on
   the bill row only, the net worth with two currencies and the single-currency and missing-rate variants); a second
   user's rows are absent (their bill carries no slot, their account does not move the total).
3. A failing save keeps the existing flash paths; this change adds none.
4. Guide JS unchanged.

## Design deviations

- The bill point has no handoff board of its own: v5 names the row, not the page. It reuses the Upcoming tour's lit-row
  treatment on the bill's row (slot 7, the next free slot of the page: 1 to 6 are the range bar, overdue, promote,
  menu, tags and the filter).
- The Net worth point reads "Everything you own minus what you owe. Your net worth is {net_worth}." plus ", with other currencies
  converted to {base_currency}" for foreign accounts: v5 gives the two clauses, not their joining; the spec's Differences list the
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
| accounts tour, PLN 4,240.00 + EUR 100.00 at 4.30 | round 1 wording "..., converted to PLN." (replaced in round 2), figure equals the hero 4,670.00 | same | same | 0 / 0 / 0 / 0 / 0 |
| accounts tour, EUR without a rate | "Everything you own minus what you owe, in PLN." | same | same | 0 / 0 / 0 / 0 / 0 |

Step 3b: the template edit is one conditional attribute (no arithmetic, `float` or literal); the bill date on the
card (28 dec) is the stored `next_due`; the net worth on the card equals the Accounts hero and 4,240.00 + 100.00 x 4.30;
no new form or HTMX target.

Round 1 blocking (fixed in round 2, below): at 375 the step 8 point lit nothing. Below 48rem `.rd-row__desc` is `display: contents !important`
(`static/rd/css/components/ledger.css:57`, restored to `block` only at `:330`), so the `td[data-guide-pin="7"]`
(`templates/fragments/ledger/upcoming-row.html:10`) has a 0x0 box, `box(7)` in `guide-spotlight.js` returns null, no
hole, no badge and no peek. Other pins do draw at 375 (step 9's menu, the accounts tour's balance and hero). The e2e
gate `if width >= 1024` (`tests/e2e/test_guide_chapter3.py:257`) hides this; the comment's peek reason is wrong.
Fix: carry the slot on an element with a box on phone (`.rd-row__title`, or the row), then drop the width gate.

Round 2 (93115421): the slot moved to the bill's `<tr>` (`fragments/ledger/upcoming-row.html:9`), the e2e width
gate is gone (`tests/e2e/test_guide_chapter3.py:257` asserts the hole at 1440 and 375), and the converted line reads
"..., with other currencies converted to {base_currency}.". Re-captured step 8 at 1440 and 375 and the accounts tour
PLN + EUR, light and dark (round 1 rows above keep their round 1 text):

| State | 1440 | 375 | Signals |
|---|---|---|---|
| step 8 done, bill this period | hole 7 on the whole row (1244x64), badge 1, pager 1 of 1 | peek closed: hole 7 on the row card (323x139), badge 1; peek open and closed again: hole and badge follow the row | 0 / 0 / 0 / 0 / 0 |
| accounts tour, PLN 4,240.00 + EUR 100.00 at 4.30 | point 4 "Everything you own minus what you owe. Your net worth is 4,670.00 PLN, with other currencies converted to PLN.", hole 6 on the hero 4,670.00 | same, peek closed and open | 0 / 0 / 0 / 0 / 0 |

Screenshots: the ui-reviewer's scratchpad `shots2/bill__{1440,375}_{light,dark}[_expanded|_recollapsed].png`,
`shots2/accounts_eur_rate__*.png`; viewed: the row is ringed and badged at both widths and themes, the 375 peek leaves
the row visible above the card.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[step 8 done, step 9 this period, step 9 later period only], /accounts[tour PLN, PLN+EUR rate, PLN+EUR no rate] x 1440/1024/375 x light/dark (375 peek closed and open); round 2: /ledger?view=upcoming[step 8 done], /accounts[tour PLN+EUR rate] x 1440/375 x light/dark
FINDINGS:
  - closed in round 2 (93115421): the round 1 RETURN (step 8 point drew no hole at 375, slot on a `display: contents` cell) is fixed; hole 7 and badge 1 draw at 375 with the peek closed, open and closed again, light and dark (shots2/bill__375_light.png, shots2/bill__375_dark_expanded.png)
SUGGESTIONS:
  - Round 1's wording suggestion is applied ("with other currencies converted to PLN") and the hole now covers the whole row; both closed.
  - Accounts tour at 375, peek open: the pager reads "1 of 3" while the body says "4 things to know" (shots/accounts_eur_rate__375_dark_expanded.png); looks like the existing narrow-width point filter, not this change; worth a check in a later item.
VERDICT: PASS
