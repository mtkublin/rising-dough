# Frontend audit: PLANCOLOR plan tab category colours (2026-12-03)

Change: PLANCOLOR (T-UR105). Custom (non-preset) category colours `c-<hex>` need a nonce'd `<style>` rule; Plan budget and year tabs now emit it, and the rule builders of ledger, settings, today and plan are consolidated into `domain/category_colors.color_rules`. Branch wi/docs/post-v3.3.0-handoff/PLANCOLOR, sha e38b24d1 (includes the Today change). Template diff vs 621016de: 5 added lines each in pages/plan/budget.html and pages/plan/year.html (the style block); no forms, no hx-target, no CSS changed.

Run: frontend-visual-audit skill (`DIAGNOSTIC_JS` from scripts/audit_frontend.py), logged in through the real login form, own server on 127.0.0.1:8123. Scratch DB: migrated copy of data/demo.sqlite at /tmp/plancolor-audit.sqlite (never data/budget.sqlite), plus seeded category PresetOrange (#ff9f43), CustomNavy (#123456), each with a budget default, two transactions and (today) a planned item. The demo DB has 5 coloured categories (all custom hues) and 24 with no colour (neutral by design). Screenshots: /tmp/plancolor-shots/{1440,1024,375}___<route>.png and extra__*.png; viewed 375 plan budget, 1440 plan forecast, 1440 today.

## Diagnostics (all 21 rows identical)

Routes: /plan?tab=budget, /plan?tab=year, /plan?tab=forecast, /plan?tab=analytics, /ledger, /settings?tab=categories, /today; each at 1440, 1024, 375. For every row: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0 (so no CSP violation from the new nonce'd style blocks), requestFailures=0.

## Colour check (getComputedStyle `--cat`, chip background and left border, 1440; same values at 1024 and 375)

| Surface | Preset (PresetOrange) | Custom (CustomNavy and demo hues) | Notes |
|---|---|---|---|
| /plan budget | ok: --cat #ff9f43, edge #c77c34 | ok: #123456, #dbb700, #00b7db, #b611e4, #3f16d4 | rule block present; 12 chips without data-color are the uncoloured demo categories, neutral as on /ledger |
| /plan year | ok | ok (chips are `a.rd-chip` links, coloured) | same rule block |
| /plan forecast | n/a | n/a | no category element at all (chart plus month table; no category names in page text at horizon 6/12): nothing to colour, not a finding |
| /plan analytics | ok (orange resolves #ff9f43 for months with PresetOrange data) | grey (--cat empty): expected, item ANALYTICS | no rule block on this branch |
| /ledger | ok | ok | identical values to plan budget/year for the same categories |
| /settings categories | ok (chip and swatch dot) | ok | unchanged |
| /today | ok (upcoming PresetOrange plan) | ok (CustomNavy plan, demo hues) | consolidated rule block; colours match ledger |

Bars on the budget tab use the brand segment palette, not the category colour (design, same as before).

## Step 3b

No arithmetic, `float`, `/ 100`, `* 100` or `{% set %}` in the touched templates (rg: no match); the added lines print the existing view-model style block. No form or hx-target touched, so failing-save and money-format checks are not applicable; no number printed by the change. Rendered values on the budget page unchanged.

Findings: none. Not compared against a running MAIN instance; the ledger, settings and today values equal each other and the seeded hues, and the regression screenshots show the expected chips.
