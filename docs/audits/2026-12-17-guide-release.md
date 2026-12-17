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
LAYERS design-system=on: base-ui=on handoff=docs/design/guide,docs/design/guide/,docs/design/specs/guide.md
CHECK-UI: PASS (colours, lengths, tokens; HINTs new-component/new-template/new-property are the guide's own handoff components and tokens, docs/design/guide + specs/guide.md, ADR-0192: not an undesigned change)
ROUTES: /ledger[guide step 7 card, guide save 500, new-entry dialog open + pill, dialog save 500], /accounts[step 2 card + fed line, toast over phone sheet], /settings?tab=prefs[guide paused section], /today[paused notice], /ledger[page tour, line focus ring, Tab order], /ledger?view=upcoming[paid-by dialog, ArrowDown], /ledger[new-entry chip checked, happened/planned tab swap], /plan?tab=budget x 1440/1024/375 x light/dark
Reviewed at 3acbe90b on scratch DBs (handoff seed guide-entry / guide-paused / guide-account, demo copy), frozen clock 2026-10-31. Screenshots: scratchpad `uir/shots/<case>__<width>-<theme>.png`; all viewed for 375 light/dark plus 1440 samples.
Diagnostics: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0 on every row; consoleErrors 0 except the 500s this review forced.
Checks:
- c1351803 tick: checked chip renders `content: "✓" / ""`, ink fill, same as before (newentry-chip__1440-dark.png, all 6 rows).
- 28d971c0: toast at 375 sits above the sheet (toast 386-418, sheet top 466; accounts-toast__375-dark.png); `start over` text left 130/74/54 vs chapter rows 129/73/53; `resume at step 7` wraps right-aligned at 375 (right 322 = rows right 322); tour line focus ring radius 28px (--radius-lg), 2px solid --ring (rust light, lime dark), follows the round corners (tour-focusline__375-dark.png); notice labels `stop` / `resume` render from copy constants (today-paused__375-light.png).
- 7afb3833 paid-by: radiogroup on the wrapper div, 28 radios, ArrowDown moves focus and checked to the next candidate, visuals unchanged (paidby__375-light.png).
- 65ffc46e pill: dialog open at 1024 and 375 the pill shows in the header corner (224,24-351,68 at 375; dialog sheet top 78), legible under the backdrop in light and dark (entry-dialog__375-light.png, entry-dialog__375-dark.png; baseline tests/visual/__snapshots__/guide-pill-dialog.375.dark.png viewed, matches); hidden at 1440 where the card slides left. It is inert under the modal backdrop (elementFromPoint = the dialog), as any page element while a modal is open.
- 21a0cb5f htmx defer: no inline script or non-deferred script uses htmx (only theme.js runs before it); htmx.ajax dialogs, guide card posts, paid-by, the happened/planned tab swap and navigation all work with 0 console errors; no visible flash in captures.
- Step 3b leftover: guide `skip` POST forced to 500 shows the error alert "Something went wrong on our side. Try again." and the card stays on 7/12 (entry-fail500__375-light.png, entry-fail500__1440-light.png); new-entry save forced to 500 with the guide running un-hides the card line "Not saved yet, so the step stays open..." (entry-dialog-fail500__375-light.png). No silent failure.
FINDINGS:
  - none (the visual-auditor's pill-hidden-at-375 finding is fixed at 65ffc46e, verified above)
SUGGESTIONS:
  - Pill under a modal is display-only (role=status, inert under the backdrop); spec row "Pill ... restores the card" reads as tappable. Worth one line in the spec or #748 that it is a status chip while a dialog is open.
  - /ledger page tour at 375: ring pin "1" sits over the end of the `actual 61` chip label (tour-focusline__375-dark.png); pre-existing pin placement, candidate for #748.
  - Phone toast with the sheet up lands mid-screen (top 386); fine per the round-2 call, but two stacked toasts there cover list rows; no action needed now.
VERDICT: PASS
