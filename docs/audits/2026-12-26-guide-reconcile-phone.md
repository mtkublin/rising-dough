# Visual audit: accounts tour Reconcile line at 375 (#812)

## Cause
`pages/accounts.css:41` hides `.rd-account__reconcile` on the phone grid (display none), and `fragments/rows/account-row.html:48` puts slot 4 on that cell. The control lives in the row menu there (`accounts_view.py:299`, `phone: True`), closed at rest. Slot 4 had no box, so line 4 lit nothing and the stepper (which counts drawn holes) read "1 of 3" next to four lines.

## Fix (GU1.10, D12)
The reconcile item is not visible at rest on a phone (it sits inside the closed menu), so the line is dropped, not pinned. Generic, in `guide-spotlight.js` `draw()`: a numbered line whose slot draws no hole is `hidden` and the visible lines renumber from the first number. Hole badges read the renumbered labels. Desktop and tablet are unchanged (all four slots draw). JS gzip: guide.js 3097 + guide-spotlight.js 4896 = 7993 B of 8000 (base 7848, +145).

## Routes and states
- /accounts, accounts tour card, seeded account with set-aside: 375 (lines 1 2 3 = slots 1 5 6, "1 of 3"), 1024 and 1440 (four lines, slots 1 4 5 6).
- Light and dark: no CSS change; the dropped line uses the `hidden` attribute only.

## e2e
`test_accounts_tour_at_375_drops_the_hidden_reconcile_line_and_renumbers` (tests/e2e/test_guide_spotlight.py): visible labels 1..3, slots 1 5 6, three holes, stepper ends "of 3".

## Step 3b
No arithmetic in templates (none touched). Rendered numbers are the service values; the only client change is the line label.

## Design deviations
None from the guide-rework spec. The accounts card body no longer counts lines ("A few things to know on this page."), since the spotlight can hide a line at a width; `ACCOUNTS_BODY` and its special case in `plain_lines` are removed. No other page-tour body counts its lines. Spec Differences line added; `GUIDE_CATALOGUE_HASH` unchanged (hash test rc=0).

## UI review
Pending the visual-auditor and ui-reviewer run by the orchestrator.
