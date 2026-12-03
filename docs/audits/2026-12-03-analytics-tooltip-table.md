# Frontend audit: analytics tooltip and spend table (ANALYTICS)

Item ANALYTICS (T-UR106, T-UR107, T-UR105 part), branch `wi/docs/post-v3.3.0-handoff/ANALYTICS` at `355300bf`.
Run with the `frontend-visual-audit` diagnostics (`scripts/audit_frontend.py` DIAGNOSTIC_JS) on a scratch DB
(`/tmp/analytics-audit.sqlite`, migrated copy of `data/demo.sqlite` plus two shifted copies of its
transactions so 13 months carry income and expenses, and one 70-character category name). Playwright, Chromium.

## Result: FINDINGS (3, two blocking)

### F1 (blocking, Behavior): `/plan?tab=analytics` returns 500 at `355300bf`
`pages/plan/analytics.html:40` reads `analytics.color_rules`, which the analytics view model does not have
(`color_rules` exists only on today/ledger/settings data). The app raises `jinja2.exceptions.UndefinedError` and
the page never renders, for any data. The "no-op until PLANCOLOR merges" assumption is wrong: the block is a 500
until the field exists. The remaining checks below were run on a scratch copy of `src/` with only those 5 lines
(`{% if analytics.color_rules %}...{% endif %}`) removed; the item branch itself was not edited.
Fix: add `color_rules: str` to the analytics page DTO (default `""`) or guard with `analytics.color_rules|default("")`.

### F2 (blocking, Layout): spend table scrolls sideways by 8 px at every width
`.rd-row--spend` has `margin: 0 calc(var(--space-2) * -1)` (plan.css ~l.261) inside `.rd-table-scroll.rd-analytics__scroll`
(`overflow-x: auto`); the row's right edge is 8 px past the scroller's padding box. Measured
`scrollWidth/clientWidth` of `.rd-analytics__scroll` and of `table.rd-ledger--spend`:
1440: 673/665; 1024: 493/485; 375: 285/277; 900: 762/754. Row right = scroller right + 8 (1440: 802 vs 793.9;
375: 334 vs 326). Expected scrollWidth <= clientWidth. Fix: drop the negative margin on the stacked rows, or give
`.rd-analytics__scroll` `padding-inline: var(--space-2)`.

### F3 (blocking, Layout): stacked spend layout not applied at 1024 and 1440 (grid-area override loses to the components layer)
`components/ledger.css:326` (`@media (width >= 48rem) .rd-row > * { grid-area: auto !important }`, layer `components`)
beats the `@container (width < 44rem) { .rd-spend__* { grid-area: ... !important } }` rules in layer `pages`: `!important`
declarations in an earlier layer win. Computed `grid-area` of `.rd-spend__cat` is `auto` at 1440, 1100 and 1024 (cat at 375 only).
The row grid is the 2-column stacked template (`475px 174px` at 1440) but the cells auto-place: category chip alone on row 1,
bar on the right, period under the category (x 129..604), delta right (see `1440_analytics_spend.png`: each
category spans two visual lines with the bar on the right of the category and the amount below). At 375 it is correct
(`cat` area, bar under category). At 900 the four-column layout applies and looks right.
Fix: exclude the spend row from the components rule, e.g. `.rd-row:not(.rd-row--spend) > *` at ledger.css:326.
Note: card content width is 665 px at 1440 and 1920 (< 44rem = 704), so the four-column layout is only reachable
at about 768-1000 px viewports (900 verified), not at desktop.

### Verified OK (T-UR106): tooltip is top-most and unclipped
Tooltip k shows on hover and on keyboard focus of month k; all tooltips sit in one `g.rd-chart__tips` after the months.
Screenshots show the tooltip box painted over the later months' bars (no bars through the box) for the first, middle
and last month at 1440, 1024 and 375, fully inside the card, the plot box and the viewport (rects from
`getBoundingClientRect`, all `inViewport/inCard/inPlot = true`). Examples: 1440 month 0 tip [868,598,1098,653],
month 11 [1081,556,1311,611]; 1024 month 11 [785,547,951,586]; 375 month 0 [49,371,193,405], month 11
[182,345,326,379] (card x 33..344). `document.elementFromPoint` cannot be used on this layer because
`.rd-chart__tips` is `pointer-events: none` by design; paint order was confirmed with screenshots and with a probe that
temporarily enabled pointer events on the visible tip only (centre hits the tip for month 11; other months hit
gaps between text, not another element's fill, per screenshot).
Forecast tab: tooltip appears on focus at 1440/1024/375, no errors; its tooltip is still drawn inside each month, so a
later month's dot can overlap the right edge of a tooltip (1440, April tip over the May dot). Unchanged by this item.

## Diagnostics (page, scratch copy without the 5-line block)

| Route | Width | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /plan?tab=analytics | 1440 | false | 0 | 0 | 0 | 0 |
| /plan?tab=analytics | 1024 | false | 0 | 0 | 0 | 0 |
| /plan?tab=analytics | 375 | false | 0 | 0 | 0 | 0 |
| /plan?tab=forecast | 1440 | false | 0 | 0 | 0 | 0 |
| /plan?tab=forecast | 1024 | false | 0 | 0 | 0 | 0 |
| /plan?tab=forecast | 375 | false | 0 | 0 | 0 | 0 |

Unmodified item branch: `/plan?tab=analytics` is HTTP 500 (F1) at all widths.

## Step 3b
- No `float`, `/ 100`, `* 100` or `{% set %}` in `income-vs-expense.html`, `pages/plan/analytics.html`,
  `rows/analytics-category.html` (rg: no match). Tooltip reveal is CSS only (nth-of-type), no template arithmetic.
- Swap targets: the range buttons use `hx-target="#main"` / `hx-select="#main"`; one `#main` on the page.
- Rendered number: hero "22,862.28 PLN spent" equals the October tooltip "out 22,862.28".
- No state-changing form on this page; failing-save forcing not applicable.

## Screenshots (viewed)
`/tmp/fe-audit-analytics/`: `{1440,1024,375,900}_analytics.png`, `*_analytics_hover.png`, `*_analytics_focus.png`,
`*_analytics_spend.png`, `{1440,1024,375}_tip_0.png`, `{1440,1024,375}_tip_11.png`, `{1440,1024,375}_forecast*.png`.
Checked: tooltip over bars and inside card, spend table row layout (broken at 1440, correct at 375 and 900), forecast tooltip.

---

# Re-audit at `9c2403d5` (F1-F3 fixes)

Same scratch DB (`/tmp/analytics-audit.sqlite`) plus category colours: Taxes `#123456` (custom), Travel `#ff8a8a` (preset),
and the existing hues. Unmodified worktree tip, served directly (no scratch copy). Result: **CLEAN**.

| Route | Width | HTTP | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|---|
| /plan?tab=analytics | 1440 / 1024 / 375 / 900 | 200 | false | 0 | 0 | 0 | 0 |
| /ledger | 1440 / 1024 / 375 / 900 | 200 | false | 0 | 0 | 0 | 0 |
| /plan?tab=forecast | 1440 / 1024 / 375 / 900 | 200 | false | 0 | 0 | 0 | 0 |

- F1 fixed: analytics renders (200); a nonce'd style block carries `[data-color="c-123456"]{--cat:#123456;...}`; the Taxes chip is
  slate-blue (custom) and Travel coral (preset), seen in `re/1440_spend.png`, `re/1024_spend.png`.
- F2 fixed: `.rd-analytics__scroll` scrollWidth/clientWidth 665/665 (1440), 485/485 (1024), 277/277 (375), 754/754 (900);
  table 657/649, 477/469, 269/261, 746/738 (the table is inside the padded scroller, no sideways scroll).
- F3 fixed: computed `grid-area` of the spend cells is `cat/bar/period/delta` at 1440, 1024 and 375 (stacked, two columns
  `547px 86px` at 1440); at 900 it is `auto` with four columns `180px 264px 130px 140px`. Stacked layout looks right at 1440
  and 1024 (category chip over the share bar on the left, amount over delta on the right).
- Four columns at the 1440 card (content width 665 px, threshold 44rem = 704 px): tracks 180 + 130 + 140 plus three 16 px gaps
  leave 167 px for the share bar, 151 px after the 8 px row padding each side; the stacked bar is about 173 px and the 900 px layout gives it 264 px.
  So four columns would technically fit at 1440 with a 151 px bar; the 44rem threshold is conservative, not required by an overflow. Not blocking.
- Tooltip (T-UR106) unchanged and top-most: month 0 / month 11 inside card and viewport at 1440 [868,598,1098,653]/[1081,556,1311,611],
  1024 [632,577,798,616]/[785,547,951,586], 375 [49,371,193,405]/[182,345,326,379], 900 [73,305,465,398]/[436,233,827,326]
  (`re/*_tip_*.png`).
- /ledger vs MAIN `751d0662` served side by side: per-row computed `grid-template-columns`/areas and each cell's `grid-area` and
  box (first 40 rows) are identical at 1440, 1024 and 375, and the full-page screenshots are pixel-identical (difference bbox none).
- /plan?tab=forecast: 200, zero signals at all widths; tooltip code unchanged.
- Screenshots: `/tmp/fe-audit-analytics/re/` (viewed: `1440_spend.png`, `1024_spend.png`).
