# Frontend audit 2026-12-10: T-FB17b app version meta

Item T-FB17b (issue #257), branch `wi/feat/feedback/T-FB17b`, audited at `d4d21de2`.
Change: `src/budget_planner/web/templates/layouts/base.html` gains
`<meta name="app-version" content="{{ app_version }}">` in `<head>`. No visible change expected.

Run: `frontend-visual-audit` skill (Playwright, `DIAGNOSTIC_JS` from `scripts/audit_frontend.py`), under the
heavy lock, on a migrated scratch copy of `data/demo.sqlite` (never `data/budget.sqlite`), logged in as a
scratch admin. Screenshots: `<scratchpad>/shots/<width>_<theme>_<route>.png`; viewed 375 dark `/today`,
1440 light `/ledger`, 1024 light `/settings`: pages render normally, nothing clipped or shifted.

## Routes x viewports

`/today`, `/ledger`, `/settings` at 1440, 1024 and 375, each in light and dark (18 captures, all HTTP 200).

| Route | 1440 L/D | 1024 L/D | 375 L/D | hScroll | overflowing | dupIds | consoleErrors | requestFailures | meta app-version |
|-------|----------|----------|---------|---------|-------------|--------|---------------|-----------------|------------------|
| /today | yes/yes | yes/yes | yes/yes | 0 | 0 | 0 | 0 | 0 | exactly one, `dev` |
| /ledger | yes/yes | yes/yes | yes/yes | 0 | 0 | 0 | 0 | 0 | exactly one, `dev` |
| /settings | yes/yes | yes/yes | yes/yes | 0 | 0 | 0 | 0 | 0 | exactly one, `dev` |

Totals: horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 requestFailures=0, broken images 0.

## Step 3b

- Template logic: the only touched line is a plain variable output (`{{ app_version }}`); no arithmetic, `float`, `set` or literals (rg on base.html). Ok.
- The rendered meta value `dev` equals `Settings.app_version` default (`config.py`, set as a Jinja global in `web/templating.py`). Ok.
- No hx-target, form or number changed; no swap or save behaviour is touched, so nothing further to force. Ok.

## Findings

None.
