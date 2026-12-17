# Visual audit: guide release sweep (#357)

Skill run at 21a0cb5f (scratch copy of `data/demo.sqlite`, migrated; `just dev-demo` walkthrough done on that copy so the tracked file stays clean). Chromium, 1440 / 1024 / 768 / 375, light and dark, one fresh pass after the round-2 changes. An earlier pass at fa59785d was discarded.

Routes: welcome after Meet Levi, later notice, start from the notice; the 12 step cards and rings (`/settings?tab=prefs`, `/accounts` x2, `/settings?tab=categories`, `/ledger?view=upcoming` x2, `/plan?tab=budget` x2 incl. forecast tab, `/ledger`, `/plan/rules`, `/plan?tab=goals`, `/today`); 18 page tours from the help menu (all PAGE_TOURS incl. upcoming, recently deleted, plan year/analytics/goals, goal detail, settings prefs/currency/security/users/feedback), rest and last-line focus; 4 overlay tours (new entry, feedback, starter drawer, paid-by); pill; paused notice and resume; re-offer notice (forced: scratch server patches `GUIDE_VERSION=2`, `STEP_CHANGED_IN`); Preferences guide section in four states.

| Set | Rows (light + dark) | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures | axe serious/critical |
|---|---|---|---|---|---|---|---|
| Main sweep, 4 widths | 630 | 0 | 0 | 0 | 0 guide* | 0 guide* | 0 |
| Re-offer notice, 4 widths | 8 | 0 | 0 | 0 | 0 | 0 | 0 |
| Loaf check, empty DB | 12 | 0 | 0 | 0 | 0 | 0 | 1 (pre-existing, below) |

*16 rows show one 404 or 422 each, none from the guide: `/settings/users` is 404 for the non-admin demo user (no tour row, correct); `/recurring/formula/preview` is 422 for the half-filled formula my check (a) leaves.

## Checks
- (a) Checked tick: chip and multi-select tick render (`content: "✓" / ""`, 18 px box, ink fill) at all widths and themes (16/16); accessibility snapshots read `radio "Travel" [checked]` and `checkbox "Bank Fees #18" [checked]`, no tick.
- (b) `/accounts` loaf (`pre.rd-empty__loaf`, empty DB): `aria-hidden="true"`, decorative, colour rgb(217,210,200) light / rgb(58,58,52) dark on the page ground, sampled contrast 1.4 / 1.58. Axe flags it `color-contrast` serious with and without the guide; the sample under the tour veil (18.7 / 16.4) is not trustworthy (the lit spotlight hole is in the crop). The `/today` hero loaf has no axe hit. Axe in the e2e test excludes the loaf.
- Reduced motion: no guide element has a CSS duration above 11 ms and no guide animation runs (8/8); with no preference the same elements carry transitions or animations. The fed line did not show in these states, so its animation was not exercised.
- Round 2: toast above the phone sheet at 375 (toast bottom 357, sheet top 502); `start over` left edge aligns with the chapter rows, `resume at step 6` right-aligned at 375 (right edge 322 = rows' right); notice labels: later `not now` / `start the guide`, paused `stop` / `resume`, re-offer `not now` / `show me what's new`; tour-line focus ring sits on the round number badge. Pill with a dialog open: hidden at 375 (finding).
- Budgets (gzip -9): largest base JS 35,452 B (limit 40,000), guide JS 5,876 B (8,000), CSS bundle 41,053 B (50,000). Lighthouse not run locally.
- Step 3b: no `float`, `/ 100`, `* 100`, `set` or inline arithmetic in the guide fragments or the 50 templates with `data-guide-pin`; no hx-target duplicates after swaps (0). No number is printed by the guide templates; forced 404/409/500 saves were not run.

## Known accepted deviations (recorded, not findings)
Dialog padding reserve below 90rem; hero pinned inline span 17 to 20 px; overlay card over the right of the primary button at 1200-1439; page-guide step card partly behind the dialog at 1200-1327.

## Findings
- Pill hidden at 375: with a dialog open the pill sits at 240,688-367,732 above the tab bar but the new-entry dialog (0,78-375,812) covers it; `elementFromPoint` at its centre is `INPUT#field-description`. At 1024 and 768 it stays in the header corner under the backdrop. Screenshots: `shots/r2-pill-dialog__light-375.png`, `shots/r2-pill-dialog__dark-375.png`, `pillprobe-375.png`.
- Axe `color-contrast` serious on the decorative loaf (above); aria-hidden, WCAG exempt.
- The paid-by `listitem` axe hit seen at fa59785d is gone at 21a0cb5f (7afb3833).

Screenshots (scratchpad `a357/shots/`, viewed: step account, toast over sheet, pill dialog, focus ring, prefs guide paused 375): `<name>__<theme>-<width>.png`.

## UI review
