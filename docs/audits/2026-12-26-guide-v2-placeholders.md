# Frontend visual audit: guide v2 placeholders and the Transit ring (#799)

Change: `domain/guide.py` (fact types), `services/guide_facts.py`, `web/guide_view.py`, `web/guide_view_facts.py`,
`web/guide_copy.py`, `web/guide_copy_steps.py`, `static/rd/js/guide.js` (several ring keys) and
`pages/entries/new-entry.html` (`data-guide-target="category-field"` on the category slot). Branch
`wi/feat/guide-rework/799`, base `origin/feat/guide-rework`. No CSS edit.

Run: `frontend-visual-audit` diagnostic on the e2e `live_server` (temp DB, never `data/budget.sqlite`), prod CSP
enforced. Viewports 1440x900, 1024x768, 375x812, light and dark. The visual-auditor fills the signals and the review.

## Routes and states

| State | Route | Setup | Checked |
|---|---|---|---|
| transfer dialog | `/ledger` (new entry open) | 2 accounts, step 5 | ring on the happened tab and the category slot together |
| transfer done | `/ledger` | one Transit entry | body "1,234.56 PLN moved from A to B. Both balances changed; your budget didn't." |
| pay done, bill done | `/ledger?view=upcoming` | one pay rule, one bill | "{rule} repeats monthly. Its next date, 5 dec, is in Upcoming." |
| rules | `/plan/rules` | pay and bill | body "starting with {rule}", next-date and menu points name the rules |
| budget, budget done | `/plan?tab=budget` | expense category, one budget | body names the ringed category; done "{category} has {amount} each period." |
| one month done | `/plan?tab=budget` | one one-off change | "{category} has {amount} for june only." |
| planned promoted | `/ledger?view=upcoming` | promote task ticked | "Promoted." with a check mark |
| ripple done | `/plan?tab=forecast` | arrive from step 12 | body names Spent, Committed and Left |

## Behaviour contract (Step 3b)

1. No template arithmetic: the template diff is one attribute; amounts go through `money.format_figure`, dates through
   `view_models.day_month`.
2. Rendered equals service: contract tests assert the exact strings against `guide_facts.build`; a second user's names
   and amounts are absent.
3. A failing save keeps the existing flash paths; this change adds none.
4. Ring: `guide.js` splits the ring key on spaces; the guide JS is 7800 B gzip against the 8000 B limit.

## Findings

Pending the visual audit and the UI review.

## UI review
