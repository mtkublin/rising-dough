# Frontend visual audit: guide v5 placeholders, the rest (#811)

Change: `domain/guide.py` (fact types), `services/guide_facts.py`, `web/guide_view.py`, `web/guide_view_facts.py`,
`web/guide_copy_steps.py`, `web/guide_page.py` and `web/routers/guide.py` (the tour card builds the facts). No template,
CSS or JS edit: only card text changes. Branch `wi/feat/guide-rework/811`, base `origin/feat/guide-rework`.

Run: `frontend-visual-audit` diagnostic on the e2e `live_server` (temp DB, never `data/budget.sqlite`), prod CSP
enforced. Viewports 1440x900, 1024x768, 375x812, light and dark. The visual-auditor fills the signals and the review.

## Routes and states

| State | Route | Setup | Checked |
|---|---|---|---|
| step 1 done | `/accounts` | one account, 4,240.00 opening | "Main A is in, with 4,240.00 PLN. Have savings or cash too? ..." |
| step 2 | `/accounts` | one account | body "4 things to know on this page." and the Balance point names the account |
| step 3 done | `/settings?tab=categories` | 1 income, 2 expense | "You have 1 income category and 2 expense categories." |
| step 4 done | `/ledger` | expense entry, no budget | "{entry} is in Actual, ..." plus "Once you set a budget, it counts as spent." |
| step 9 done | `/ledger?view=upcoming` | planned in 7 days; today, overdue, later period | variants; Promote point starts "Due in 7 days." |
| step 9 promoted | `/ledger?view=upcoming` | promote task ticked | one body line, no points, one ticked task row |
| step 11, 12 | `/plan?tab=budget` | one budget | period point with month and dates; scope list "every november" |
| step 15 | `/today` | no set aside | per-day with days left, period bar with dates, afford without the goal clause |
| tours | `/settings?tab=categories`, `/plan?tab=year` | anchor not set | income anchor point names the income category; year point counts |

## Behaviour contract (Step 3b)

1. No template arithmetic: no template changed; amounts go through `money.format_figure`, dates through
   `view_models.day_month` and `month_name`.
2. Rendered equals service: `tests/contract/test_guide_v5_placeholders_rest.py` asserts the exact strings against
   `guide_facts.build`; a second user's names and amounts are absent.
3. A failing save keeps the existing flash paths; this change adds none.
4. Guide JS unchanged (gzip total as before).

## Findings

To be filled by the visual-auditor and the ui-reviewer.
