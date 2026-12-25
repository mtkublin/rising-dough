# Visual audit: guide focus rows (#779)

Markers only: `data-guide-target` on each own account, entry, rule and budget row, `data-guide-focus` on the newest account and newest actual entry. No class, token or layout change, so no pixel difference is expected at 1440, 1024 and 375 in either theme.

## Routes and checks
| Route | Check | Result |
|---|---|---|
| /accounts | two accounts: both rows carry `account:<id>`, the newer carries `data-guide-focus` and slot 1 | contract test passes |
| /ledger | two entries: rows carry `entry:<id>`, the newer carries focus and slot 2 | contract test passes |
| /plan?tab=budget | summary targets `budget:<first category by name>`; two rows carry `budget-line:<id>` | contract test passes |
| /accounts, /ledger with no rows | no row marker | contract test passes |

Another user's account never appears on the page or in a marker. Browser sweep (diagnostics at 1440, 1024, 375, light and dark) is left to the orchestrator's `visual-auditor`.

## Step 3b
No arithmetic in templates; ids come from the view models.
