# Visual audit: starter drawer (T-GS18b, #298)

Skill frontend-visual-audit at 0c745fd1 (stacked on unmerged T-GS18). Scratch copy of a migrated demo.sqlite with a login user (never data/budget.sqlite), one uvicorn per run, Chromium via Playwright, under the heavy lock. 6 runs (1440, 1024, 375 x light, dark), each on a fresh DB copy. Handoff: docs/design/goals-starter/pages/starter/drawer.html.

Routes: drawer opened from the header badge on `/today` and `/ledger`; `/starter` as a full page with JavaScript disabled (no-JS target).

| Route | 1440 | 1024 | 375 |
|-------|------|------|-----|
| /today + drawer (closed, open, after Esc, after close) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /ledger + drawer (same states) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /starter, no JS | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark. Duplicate ids were measured open, after Esc, after reopen and after the close button. The forced 404 and 500 openings each log one Chrome "Failed to load resource" console line, excluded as provoked.

Drawer geometry: 480 px side sheet at 1440 and 1024 (x=960 at 1440, full height 900); at 375 it is the full-height sheet (375 x 812, scrollWidth = clientWidth = 375, no horizontal scroll). `::backdrop` scrim is rgba(18,16,16,0.4).

## Step 3b
- Swap targets: `#starter-badge`, `#starter-badge-slot` and `#modal-root` each match exactly 1 element before open, open, after Esc, after reopen and after close on both routes and all viewports.
- Content: 10 setup milestones and 4 achievements in every run. On the scratch DB: "GETTING SET UP · 8 OF 10", "MILESTONES · 1 OF 4"; unlocked rows carry the unlock date (27 OCT, 29 OCT, 11 DEC), locked rows "TO TRY". Rendered set and dates equal `starter_milestones` in the scratch DB (first_account, first_category, first_entry, first_recurring_rule, first_budget 27 OCT; first_planned_payment 29 OCT; first_goal, first_allocation, first_goal_reached 11 DEC); the achievements are listed with the same data.
- Feeds newest first: "Meet Levi. TODAY", then "Saved towards a goal 11 DEC". An "ongoing" row was not present in this data state, so "ongoing on top" is verified in code only (services/starter.py:463-471 puts ongoing items first), not in the rendered page.
- Focus: Esc and the close button both return focus to `A#starter-badge`; focus is inside the drawer after open.
- Badge refetch: GET /starter/badge fires after close (Esc and button); exactly one badge remains, no duplicate ids.
- Failing opens are visible: a forced 404 on GET /starter shows the flash "That item was not found. It may have been removed."; a forced 500 shows "Something went wrong on our side. Try again." (all runs).
- No `float`, `/ 100`, `* 100` or `set` in drawer.html, badge.html, pages/starter/index.html (rg). The drawer has no money. Dates come from the view model (`short_date`).
- HX-Trigger: `starter-changed` has listeners (badge.html, checkin-control.html) and many emitters; GET /starter (HX) sends none (see deviation 3).

## Stylesheets
- /today stylesheet transfer, gzip -9: app.bundle.css 36702, overrides.css 3568, starter-motion.css 2375 = 42645 B vs budget 51200 (8555 B under). Raw on the dev server (uncompressed on the wire): 198716 + 9830 + 11401.
- Prefetched starter-drawer.css (3081 raw, 1106 gzip): Chrome (CDP Network) reports it as resource type `Other`, not `Stylesheet`, so the prefetch is not counted as a stylesheet resource. Even if counted, 43751 B stays under the budget.
- On first open the drawer's `<link rel=stylesheet>` is served from the disk cache (fromDiskCache true, 0 bytes): the prefetch worked. In a first-frame probe the drawer's computed style already had the drawer rules (width min(480px,100%)) at the first animation frame; the `<dialog>` is not shown before showModal. No unstyled flash observed.

## Implementer deviations (recorded as asked)
1. Handoff draws an absolute aside plus overlay; the app uses its native modal `<dialog>` (dialog.js, `::backdrop` scrim token).
2. The setup row order follows the Milestone enum, slightly different from the handoff mock.
3. GET /starter (HX) no longer sends HX-Trigger `starter-changed`; the badge refetches on the dialog's `close` event instead.

Findings:
- None blocking. No layout, overflow, duplicate-id, console or request findings.

Screenshots (viewed 375 light /today open, 1440 dark /ledger open): /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/T-GS18b/out (60 PNGs, names `<width>-<theme>-<route>-<state>.png`). The 375 sheet fills the viewport with the header band and a rounded body; the 1440 dark sheet sits over the ledger with the scrim, both themes legible.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/starter/drawer.html
CHECK-UI: PASS (base origin/wi/feat/starter/T-GS18 for this item's scope; against feat/starter also PASS, the extra HINTs are T-GS18's badge and pages/starter/index.html). HINT new-component rd-sdrawer, rd-feed(s), rd-milestone(s) are the handoff's classes (README "New CSS" slice 3), so not a skipped designer.
ROUTES: /today[drawer open, open scrolled to end, after Esc, keyboard open/Tab/arrow/PageDown scroll, failing open 500], /ledger[same], handoff starter/drawer at 1440 and 390 x 1440/1024/375 x light/dark
FINDINGS:
  - CLOSED (was RETURN, fixed in 82209ea8) handoff /today[drawer open] and /ledger[drawer open] @ 375 light and dark: the phone drawer is a full-screen square sheet (375x812 at y=0, border-radius 0, no scrim left, so tapping outside cannot close it), while the handoff draws a bottom sheet (760 px high on an 844 px board, top corners var(--radius-lg), scrim above; static/css/starter.css:130) and the base dialogs are bottom sheets too (components/dialog.css:6-17, margin auto 0 0, max-height calc(100dvh - var(--space-6))). The body padding also drops to space-5/space-4 where the handoff keeps 24 px (space-6). Neither is a listed deviation, and the template comment says "the sheet below 768 px is the handoff's" (fragments/starter/drawer.html:2-3). Fix in src/budget_planner/web/static/rd/css/components/starter-drawer.css:40-44: in the < 48rem block set .rd-sdrawer { width: 100%; height: auto; max-height: calc(100dvh - var(--space-6)); margin: auto 0 0; border-radius: var(--radius-lg) var(--radius-lg) 0 0; } and drop the .rd-sdrawer__body padding override (or list either as a design deviation with a reason). (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out/375-light-today-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out/375-dark-today-open.png vs /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out/handoff-390-dark-sheet.png)
Re-review at 82209ea8 (375 light/dark from /today and /ledger, 1440 spot-check light/dark, no-JS /starter): the phone drawer is now a bottom sheet, 375x788 at y=24 (max-height calc(100dvh - var(--space-6))), top corners 28px (--radius-lg), scrim visible above (rgba(18,16,16,.4) light, rgba(0,0,0,.62) dark), body padding 24px; a backdrop tap closes it on both routes and returns focus to #starter-badge; 1440 unchanged (480x900 side sheet, x=960); no horizontal scroll, duplicate ids, console errors or failed requests; no-JS /starter renders the plain panel. (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out2/375-light-today-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out2/375-dark-ledger-open.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out2/1440-dark-today-open.png)
SUGGESTIONS:
  - The phone scrim strip above the sheet is 24px (base dialog value) where the handoff leaves about 84px; a small tap target for closing by backdrop, the close button is the main route. Matches the sibling dialogs, so not blocking.
  - The side sheet at 1024 and 1440 animates with rd-sheet-in (translateY from the bottom); a right-edge sheet reads better sliding in from the right (translateX) at >= 48rem. Taste; the handoff gives no motion for the drawer.
  - The dark scrim at 1024/1440 is heavy compared with the handoff's --goal-backdrop dim; it is the base dialog scrim token, so consistent with sibling dialogs (deviation 1 covers the native dialog).
  - Long setup lines wrap to two rows at 375 ("Jar on the counter · first account"); fine and aligned, matches the handoff's 390 board.
Checked and fine: 480 px side sheet at 1440 and 1024 with top-left/bottom-left radius-lg, layout and copy match the handoff page in both themes (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out/1440-light-today-open.png vs /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out/handoff-1440-light.png, /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4e06ee9f-ee7e-4e25-938a-0861b36a44c8/scratchpad/uirev-18b/out/1024-dark-ledger-open.png); hero, feeds, 10 setup + 4 milestone rows, todo rows muted and legible in dark; no horizontal scroll, overflow, duplicate ids, console errors or failed requests in any run; keyboard: Enter on the badge opens with focus on Close (visible ring), Tab stays on Close (the only control, as in the handoff), ArrowDown/PageDown scroll the drawer, Esc and Close return focus to the badge after the badge refetch; close target 44x44; a forced 500 on opening leaves focus on the badge and shows the error flash. Deviations 1-3 of the implementer keep the design intent (no change to what the user sees first or can do).
VERDICT: PASS
