# Frontend audit: T-UR100 missing-FX notes on Today and Plan forecast

Date: 2026-12-03. Branch `wi/docs/post-v3.3.0-handoff/UR100` at a7a88537. Run with the `frontend-visual-audit` skill
(`scripts/audit_frontend.py` diagnostics, logged-in context) against a scratch copy of `data/demo.sqlite`
(`/tmp/ur100-audit.sqlite`, migrated; added a USD account "Dollar Wallet" opening 500.00, a USD expense of 123.45 on 2 Dec,
a planned USD row of 20.00 on 6 Dec). Two states: no USD rate cached, and USD->PLN 4.00 cached.

## Routes x viewports

Routes: `/today`, `/plan?tab=forecast`, `/accounts` (reference), each x 1440 / 1024 / 375, each in both states
(rate-less: 9 rows; with rate: 9 rows). All 18 loads returned 200 (no 503).

| Route | Viewport | State | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|
| /today | 1440, 1024, 375 | no rate / rate | false | 0 | 0 | 0 | 0 |
| /plan?tab=forecast | 1440, 1024, 375 | no rate / rate | false | 0 | 0 | 0 | 0 |
| /accounts | 1440, 1024, 375 | no rate / rate | false | 0 | 0 | 0 | 0 |

Note text: `rate unavailable for USD: left out of totals` present with no rate on /today (1440, 1024), /plan?tab=forecast
(all three) and /accounts (all three); absent in every with-rate run.

## Step 3b

- No arithmetic, `float`, `/ 100`, `* 100` or `{% set %}` in the added template lines (rg over the item diff: no hit);
  notes come from `accounts_data.rate_note` via the view model / `unconverted_note`.
- Rendered equals service (same scratch DB, `today_data.budget_summary`, `compute_fortune`, `plan_data.forecast_page_for`):
  - no rate: spent 5,014.55, committed 3,236.25, left -1,801.72, of 6,449.08, net worth 34,439.69, assets 36,895.43;
    forecast hero 27,367.21 (-7,072.48 over 12 months, peak 34,559.09). Service: identical.
  - with rate: committed 3,316.25 (+80.00 = 20 USD x 4), left -1,881.72, forecast hero 28,713.41, note absent. Service: identical.
  - spent stays 5,014.55 with the rate because the USD expense is in "Fixed Costs", which has no budget this period (service
    agrees: unbudgeted lines are excluded from totals).
- No state-changing form or hx-target was added by this item; nothing to force. Server log showed no 5xx.

## Findings

1. Today @ 375: the note is not visible. It sits inside `.rd-today__networth`, which is `display: none` below 48rem
   (`src/budget_planner/web/static/rd/css/pages/today.css:15`, shown from the 48rem media query at line 94). The DOM text
   is absent from the rendered page at 375, so a phone user sees the spent/committed/left figures (which leave USD out) with
   no note. 1024 and 1440 show it. Screenshot: `/tmp/fe-audit-ur100/norate/mobile___today.png`. Layout/content: move the
   note out of the hidden block (or show it in the period panel) so it is visible at 375.
2. Style note (not blocking): on Today the note reuses `.rd-today__nw-note` (muted data size), on forecast and accounts
   `.rd-hero__note`. Forecast and Accounts look identical (hero note); Today differs by design (muted caption in the
   net-worth block). Readable, no overflow.

## Screenshots viewed

`/tmp/fe-audit-ur100/norate/desktop___today.png` (note under assets/liabilities, readable),
`/tmp/fe-audit-ur100/norate/mobile___plan?tab=forecast.png` (note in the hero, wraps cleanly),
`/tmp/fe-audit-ur100/norate/mobile___today.png` (no note: finding 1). Full set under `/tmp/fe-audit-ur100/{norate,rate}/`.
