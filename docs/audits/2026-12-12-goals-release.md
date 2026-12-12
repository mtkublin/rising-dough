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
Run on all 5 routes x 3 viewports x 2 themes: 0 serious, 0 critical. One moderate finding on `/goals/<id>` (envelope): `landmark-unique`. The Allocation history `<section aria-labelledby="hist-h">` and its scroll `role="region" aria-label="Allocation history"` in `fragments/goals/detail-history.html` shared one name. Fixed at the root: the section is no longer named (the heading stays), so the scroll region is the single landmark; `test_allocation_history_is_one_landmark_not_two` asserts one region and one heading. Re-run on `/goals/<envelope>`, `/goals/<net worth>` and `/plan?tab=goals` at 1440/1024/375 light and dark: 0 violations of any impact (36 scans).

## Lighthouse (requirements §10.2)
`a11y-perf.yml` dispatched on `feat/goals` (run 48941079280, advisory job, 3 runs per URL, median-run, 13 URLs, 39 runs). Budgets of §10.2 (`tests/perf/lighthouserc.json`): LCP <= 2500 ms, CLS <= 0.1, TBT <= 200 ms, script <= 307200 B, stylesheet <= 51200 B. `/today` and `/plan?tab=goals` raised no assertion failure, so every budget is met on both (lhci prints values only for failures). The run's only failure is `/settings/security` LCP 2506.79 ms against 2500, not a goals surface and 7 ms over.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (check-ui vs feat/goals); goals handoff docs/design/goals-starter/ used as the reference
CHECK-UI: PASS
ROUTES: /today[goals card, afford 2,000 and 20,000 dip line], /plan?tab=goals[list, shelf, archived], /goals/1[envelope, history], /goals/3[net worth], /accounts[set-aside column], dialogs new, edit, allocate, release, archive, delete, allocation edit x 1440/1024/375 x light/dark (dialogs 1440/375), scratch copy of data/demo.sqlite; 58 runs, 0 hscroll, overflow, dup ids, console errors, request failures
Cross-surface figures agree: set aside 25,000.00 on Today, Plan and Accounts (13,800 + 10,000 + 1,200 by account; 14,500 + 9,300 + 1,200 by goal); net worth 34,439.69 everywhere; 72% / 116% reached / 34% behind on Today, Plan and detail; "1,454.91 more a month" on Plan and the net-worth detail; allocation edit "12,453.04 free with this row" = Savings balance. History has one region landmark (fc6b7dd7). Dark mode legible on every surface.
FINDINGS: none
SUGGESTIONS:
  - Today card says "→ jan 2027" where Plan and the detail say "about jan 2027" (estimate qualifier dropped).
  - /goals/1 at 375: held-in Total and IN PLN scroll out of view (as the handoff); the total could wrap below.
  - Allocate/release goal select truncates "14,500.00 …" at 375.
VERDICT: PASS

## Today goals card estimate wording
Checked against the handoff board (`docs/design/goals-starter/pages/today/today.html` and its variants): the Today goals mini row draws `→ aug 2027` (arrow, month, no "about"), while Plan and detail say "about <month>". The app's `→ jan 2027` matches the board; no change.
