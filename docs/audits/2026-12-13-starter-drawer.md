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
