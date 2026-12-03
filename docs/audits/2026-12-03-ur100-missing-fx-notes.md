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

## Re-audit at 1cf6ba4e (Today note moved into the hero)

Same scratch DB, skill diagnostics, login per viewport. Note now `p.rd-hero__note#today-rate-note[role=status]` in `fragments/today/hero.html`.

| Route | Viewport | State | Status | Note | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|---|---|
| /today | 1440, 1024, 375 | no rate | 200 | visible, 1 element, class `rd-hero__note` | false | 0 | 0 | 0 | 0 |
| /today | 1440, 1024, 375 | rate | 200 | absent | false | 0 | 0 | 0 | 0 |
| /plan?tab=forecast | 375 | no rate | 200 | visible (unchanged) | false | 0 | 0 | 0 | 0 |

- Hero refresh: `htmx.trigger(body, 'today-stale')` at each width fired the hero and refresher requests (server log); afterwards
  `#today-rate-note` count stayed 1, still visible, no duplicate ids. With the rate: stays absent after the refresh.
- No 5xx in the server log.

### Finding (blocking, layout) at 375

Today @ 375, no rate: the note text wraps into two lines (`rate unavailable for USD: left out of` / `totals`) and its first line
runs under the ASCII sun decoration at the right of the hero, so "USD: left out of" collides with the art and is hard to read.
At 1024 and 1440 the note is clear of the decoration. Screenshot: `/tmp/fe-audit-ur100/re-norate/mobile___today.png`
(crop `/tmp/fe-audit-ur100/crop-mobile-hero.png`). Fix: keep hero notes clear of the decoration at narrow widths (limit the note
width or lay it out above the art; the same applies to the long `note_long` line). Forecast and Accounts heroes at 375 have no such art.

## Re-audit at e2b4f4e5 (Today hero art clearance below 48rem)

Same scratch DB and skill diagnostics; `.rd-hero--tall` now has `padding-block-end: calc(var(--space-16) + var(--space-8))` below 48rem.

| Route | Viewport | State | Status | Note | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|---|---|
| /today | 1440, 1024, 375 | no rate | 200 | visible, 1 element | false | 0 | 0 | 0 | 0 |
| /today | 1440, 1024, 375 | rate | 200 | absent | false | 0 | 0 | 0 | 0 |

- Collision: at 375 the note (two lines) ends above the ASCII loaf with clear space; no overlap. Crop `/tmp/fe-audit-ur100/crop2-item.png`
  (full `/tmp/fe-audit-ur100/re2-norate/mobile___today.png`). With the rate the hero shows only `note_short`, clear of the art
  (`/tmp/fe-audit-ur100/crop2-rate.png`).
- Look: the extra space reads as intentional, the loaf sits in its own band under the text, the panel overlap is unchanged.
  Compared with MAIN bf5640f2 at 375 (extracted source run on a DB copy, rate present, `/tmp/fe-audit-ur100/crop2-main.png`):
  MAIN's `94 days until salary (7 mar)` line itself runs into the art, so this change also fixes a pre-existing collision.
- 1024 and 1440: diagnostics 0, full-page screenshot sizes identical to the previous audit (no layout change); the hero-refresh
  check (`today-stale`) still keeps the note once, no duplicate ids.
- Result: CLEAN.
