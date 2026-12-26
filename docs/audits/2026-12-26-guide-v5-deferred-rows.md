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

Pending the visual-auditor and the ui-reviewer run on this branch.
