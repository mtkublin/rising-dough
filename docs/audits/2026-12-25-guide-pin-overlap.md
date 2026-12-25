# Frontend visual audit: guide pins and rings no longer overlap (#783)

Change: `guide-spotlight.js` shows points whose holes would overlap one at a time (the active one, then each that clears
those already shown); `guide.css` puts every badge fully outside its slot's corner (just above the slot inside a scrolling
box), and pads the tab row that holds a ringed tab by the ring's reach (negative margin keeps the layout). Branch
`wi/feat/guide-rework/783` at 2998387c, spec `docs/design/specs/guide-rework.md` D3. No template changed.

## Method

`frontend-visual-audit` skill, Chromium, scratch DB (a migrated copy of `data/demo.sqlite` plus a fresh account with 4
categories, 2 accounts, 4 entries, 2 planned entries and 3 budget limits). Page tours were opened from the help menu's
tour link and walked point by point with `Next point` (Accounts, Upcoming `/ledger?view=upcoming`, Budget
`/plan?tab=budget`); the new-entry dialog (`n`) was opened on each kind tab (happened, planned, repeats) and its tour
started. Every screen at 1440x900, 1024x900 and 375x812, light and dark (54 tour walks, 78 measured points). Per screen: the five
signals, every pair of hole boxes, badge boxes and badge-vs-other-hole boxes (badge geometry from the pseudo-element's
used box), badge vs the glyphs and icons of its own slot, badge vs each overflow ancestor and the viewport, and the
ring of a `.rd-tabs` tab. The ripple do-step (ring on the `forecast` tab) was measured the same way for the tab ring.

## Diagnostics

Same result on all 36 route-viewport-theme rows (Accounts, Upcoming, Budget x 3 widths x 2 themes) and the 18 dialog rows
(3 kind tabs x 3 widths x 2 themes): `horizontalScroll` false, `overflowingElements` 0, `duplicateIds` 0 (also after the
kind-tab swap), `consoleErrors` 0, `requestFailures` 0.

| Tour | Points (1440 / 1024 / 375) | Hole or badge intersections | Badge on own text or icon | Badge clipped |
|------|----------------------------|-----------------------------|---------------------------|---------------|
| Accounts | 4 / 4 / 3 | 0 | 0 | 375: yes (below) |
| Upcoming | 4 / 4 / 2 | 0 | 0 | 0 |
| Budget | 3 / 3 / 3 | 0 | 0 | 375: yes (below) |
| New-entry dialog, each kind tab | 1 / 1 / 1 | 0 | 0 | 0 |

Light and dark gave identical numbers. Ring in the `.rd-tabs` row (ripple step, `forecast` tab): ring box
[353, 324.8, 465.4, 380.8] inside the row's scroll port [98, 324.8, 666.6, 380.8] at 1440, [297..409.4] in
[42..610.6] at 1024, [245, 263, 345.4, 319] in [26, 263, 349, 319] at 375 (row scrolls, scrollWidth 497 vs 323):
cut on every side 0 px, both themes; the row's padding 6px / margin -6px equals the ring reach (6px). A ring on the
first tab is not produced by any step, so it was not measured.

## Findings

1. **Medium, Layout. Badge clipped by `.rd-table-scroll` at 375, light and dark.** The badge sits above its slot in a scroll
   box, and when the slot is in the box's first row the top 11 to 15 px of the 24 px badge are cut off by the box:
   - Accounts point 1 (`.rd-row__amount`, badge 1): 15.0 px cut (badge top 337.4, box top 352.4); point 2 (badge 5): 11.5 px;
     point 3 (badge 1): 15.0 px.
   - Budget all 3 points (badge 3, the row's `rd-btn--icon` menu): 11.0 px cut.
   - Screenshots (badge visible only as a sliver): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/out/accounts__375__light__s0.png`,
     `.../out/budget__375__light__s0.png` (dark: same names with `dark`).
   - Not at 1440 or 1024 (the box does not clip there). Fix is CSS: pad the first row of the box by the badge height, or
     keep the in-slot corner for a slot in the first row (`guide.css`, the `.rd-table-scroll, .rd-tabs, .rd-scroll` rule).
2. None other. No badge crosses a text glyph or icon in its own slot, no two holes or badges (nor a badge and another
   point's hole) intersect, and no badge touches the viewport edge (right edge of the dialog tab slot at 375: 365, of 375).

Static check (Step 3b): no template, HTMX target or number changed (CSS and JS only); the kind-tab HTMX swap was
exercised on every tab with no duplicate id, console error or failed request. Failing-save and money-format checks do not
apply to this change.

## Screenshots viewed

`.../scratchpad/out/accounts__375__light__s0.png`, `budget__375__light__s0.png`, `upcoming__1024__dark__s0.png`,
`dialog-planned__375__light__s0.png`, `.../scratchpad/out2/ripple__375__dark.png`: ring and badge placement, the clipped
badges of finding 1, the tab ring fully visible, the card clear of the holes.

## Measured by the e2e test

`test_neighbouring_rings_and_badges_never_overlap` (Accounts tour) was not re-run here; the final CSS was measured as
above. It does not see the scroll-box clip of finding 1.
