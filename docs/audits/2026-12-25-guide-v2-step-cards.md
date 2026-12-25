# Visual audit: guide v2 step cards (#778)

Scope: the guide card copy and view models of steps 5 (moving money), 7 (when your period starts), 10 (rules), 12 (just this month), 13 (the ripple) and 14 (a goal); the new include `fragments/guide/disclosure.html` (the collapsed `how it works`, native `details` with the existing `rd-disclosure` component). No CSS, no new token, no change to `card.html` (owned by #780): the disclosure draws once card.html includes it.

## What the implementer checked
- Playwright e2e (`tests/e2e/test_guide_v2_cards.py`, `tests/e2e/test_guide_chapter3.py`, Chromium, 1440, light): the transfer card with one account shows `Moving money needs two accounts in the same currency. You have one account.`, the `add another account` link (goes to /accounts) and `skip`; the anchor card shows `keep calendar months` and `start on payday`; keeping calendar months moves the card to the bill step; start on payday stores the anchor.
- Step 3b: no arithmetic or `float` in templates (the disclosure prints two strings); every date and amount on the cards comes from `guide.anchor_preview` (`periods.period_from_boundaries`) and `money.format_figure` in `web/guide_view.py`.

## Routes and diagnostics
Pending: the visual-auditor sweep of /ledger (step 5), /ledger?view=upcoming (step 7), /plan/rules (step 10), /plan?tab=budget (steps 12, 13), /plan?tab=forecast (step 13 done) and /plan?tab=goals (step 14) at 1440, 1024 and 375, light and dark.
