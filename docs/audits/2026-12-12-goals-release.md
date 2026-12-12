# Frontend audit 2026-12-12: T-GS09 goals release candidate (v3.7.0)

Item T-GS09 (#173), branch `wi/feat/goals/T-GS09`, on `feat/goals` 77ed2feb. Cross-surface audit of the goals release.

## Routes and diagnostics
Chromium via the e2e `live_server` on a scratch DB (never `data/budget.sqlite`): seed world plus three goals made through the app forms: Vacation (envelope, 4,000.00, deadline in 200 days, 1,500.00 allocated from Savings), Laptop (envelope, 1,000.00, fully allocated, reached, one loaf), Reach 50k (net worth, 50,000.00, deadline in 700 days).

Routes `/today`, `/plan?tab=goals`, `/goals/1` (envelope), `/goals/3` (net worth), `/accounts` at 1440, 1024, 375, light and dark (`?theme=`): 30 runs.

| Signal | Result over 30 runs |
|--------|---------------------|
| horizontalScroll | false |
| overflowingElements | 0 |
| duplicateIds | 0 |
| broken images | 0 |
| consoleErrors | 0 |
| requestFailures | 0 |

0 blocking signals.

## Step 3b
Rendered values read at 1440 light and matched against the seed:
1. `/today`: net worth 8,945.50 PLN, "2,500.00 set aside for goals", goals card Vacation 37% on track, Laptop 100% reached, Reach 50k 17% behind.
2. `/plan?tab=goals`: set aside 2,500.00; "3 goals · 2 envelopes · 1 reached · net worth 8,945.50 of 50,000.00"; Vacation 1,500.00 / 4,000.00 (37%); Bakery shelf "1 loaf".
3. `/goals/1`: 1,500.00 of 4,000.00, to go 2,500.00, history row `+1,500.00 PLN` on Savings; `/goals/3`: 8,945.50 of 50,000.00, projected 7,680.50, short by 42,319.50.
4. `/accounts`: Savings "2,500.00 allocated · 2,500.00 free" (5,000.00 balance), "2 goals".
5. No arithmetic or float in templates (money comes from services and view models); the failing-save paths are covered by the per-item audits.

## Accessibility (axe, vendored axe-core, same runner as `test_axe_sweep.py`)
Run on all 5 routes x 3 viewports x 2 themes: 0 serious, 0 critical. One moderate finding on `/goals/<id>` (envelope): `landmark-unique`, `section[aria-labelledby="hist-h"]` in `fragments/goals/detail-history.html:3` (the history section landmark duplicates another landmark label); not blocking, noted for follow-up.

## Lighthouse (requirements §10.2)
`a11y-perf.yml` dispatched on `feat/goals` (run 48941079280); numbers are in the PR (advisory job).

## UI review
(left for the ui-reviewer)
