# Visual audit: starter drawer empty feeds and Preferences starter card (T-MT87, #699)

Skill frontend-visual-audit at 19b1f07e. Scratch DBs only (never data/budget.sqlite): a migrated empty DB with a login user (seeded so no feed is live: starter_state, three milestones and one overdue rule backdated to Aug/Sep 2026; "no feeds" state) and a copy of data/demo.sqlite plus login ("with feeds", 2 feeds). One uvicorn per DB, Chromium via Playwright, under the heavy lock. Design ref: docs/design/specs/starter-followups-3.8.1.md, goals-starter preferences page.

Routes: /today with the starter drawer closed and open (no feeds; with feeds), /today after clicking "log something" in the empty drawer, /settings?tab=prefs (Starter card, and after an invalid name save).

| Route / state | 1440 | 1024 | 375 |
|---------------|------|------|-----|
| /today closed + drawer open, no feeds | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today closed + drawer open, with feeds | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today after "log something" (entry dialog) | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /settings?tab=prefs card | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /settings?tab=prefs after invalid name (422) | 0/0/0/1*/0 | 0/0/0/1*/0 | 0/0/0/1*/0 |

Cells: horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures, identical in light and dark (42 captures: 2 themes x 3 widths x 7 states). *The single console line is Chrome's "Failed to load resource ... 422" for the provoked invalid-name save; the 422 is the designed response and the error is rendered, so it is excluded as provoked.

## Step 3b
- Empty drawer: RECENT FEEDS caption stays; no ul, one muted line "Nothing fed lately." plus link "log something →" (colour rgb(99,92,85) light, rgb(138,138,128) dark). href and hx-get /add?when=happened&dialog=1, hx-target #modal-root: clicking opens the new-entry dialog (1 dialog in #modal-root) in all 6 runs. With feeds the list renders unchanged (2 rows, no empty line).
- Swap targets: #starter-badge, #starter-badge-slot, #modal-root each match exactly 1 element on every run; after the dialog swap no duplicate ids.
- Failing save: starter name of 40 chars (maxlength removed) -> 422, the form re-renders with "▲ Name must be 1–24 characters.", aria-invalid=true, one #starter-form, at all viewports and themes.
- Preferences card geometry: 2 setting lines, second has a 1px solid top border (divider LEVI/NAME); hint text starts 20px in, on the same x as the LEVI label text (same as the Appearance card).
- Templates: rg float, / 100, * 100 and set blocks over fragments/starter/drawer.html and fragments/forms/starter-form.html: none. No money in either. The drawer scroll width equals client width (480/480, 375/375).
- HX-Trigger unchanged by this item.

Findings:
- None.

Screenshots viewed: 375 dark no-feeds drawer (empty line and link legible, no overflow), 1440 light prefs card (divider and hint alignment). All 42 PNGs under /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/out (names <width>-<theme>-<nofeeds|feeds>-<state>.png).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/starter-followups-3.8.1.md
CHECK-UI: PASS (colours, lengths, tokens; no HINT)
ROUTES: /today[drawer open, dormant no feeds], /today[drawer open, with feeds], /today[log something → entry dialog], /settings?tab=prefs[Starter card], /settings?tab=prefs[invalid name 422] x 1440/1024/375 x light/dark
Independent capture at 78ed2889 (reviewer's own run, scratch DBs, 42 PNGs under /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/c817cef2-609f-4860-955e-b62975364af4/scratchpad/uir87/out): all five signals 0 except the provoked 422 console line on the invalid-name save. Checked: RECENT FEEDS caption kept, no empty ul, muted "Nothing fed lately." on a color-rule hairline plus rd-link "log something →" (same target as the card's [ log something ]: /add?when=happened&dialog=1 into #modal-root, opens the entry dialog in all 6 runs); with feeds the list is unchanged (2 rows); drawer Tab cycles Close ↔ link inside the dialog; Preferences card divider 1px color-rule between LEVI and NAME (matches goals-starter .rd-gsetting + .rd-gsetting), hint text x = label x (+20px, space-5) at all widths; invalid name shows "▲ Name must be 1–24 characters." with aria-invalid. Both themes legible. Matches the handoff page starter/drawer--dormant-empty (copy, order, hairline); drawer keeps the shipped 200 px art (package deviation 1).
FINDINGS:
  - none
SUGGESTIONS:
  - The new rules in components/starter.css:108,112 scope by id (#starter-form); a modifier class on the card (as the handoff's .rd-gsetting does) would match the other component files, none of which use id selectors.
  - "log something →" is an inline text link 117x17 px at 375 (inline-link exemption applies; same pattern as the card's "open →"), so not a blocker.
  - Settings at 375 (pre-existing, not this change): the invalid-name error sits under the label row, far from the input at 1440; leave as is unless the settings form pattern changes.
VERDICT: PASS
