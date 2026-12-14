# One header menu replaces the ? button, settings and sign out

- Date: 2026-12-13 · Status: accepted
- Canvas: https://claude.ai/artifact/4NmhwLcuHAJJUmKH21sd3U (artboards: `Header--now-*`, `Header--D-*`)

## Problem

The header's right side holds the Levi badge, `[ new entry ]`, `?`, `settings` and `sign out`. At 1024 px the header wraps to two rows (#682). On a phone (390 px, iPhone 13 Pro) the wordmark runs under the Levi badge; at 375 the actions wrap to a second row (operator report, 2026-12-13; reproduced on the scratch demo DB and on the canvas board `Header--now-390`).

## Proposal

One ⋮ button holds everything that was behind `?` plus `settings` and `sign out`: help rows first, a separator, then the account rows. Desktop: the existing help menu popover. Phone: the existing help sheet, captioned `MENU`. The header becomes brand, nav, Levi badge, `[ new entry ]`, ⋮: one row at 1440, 1024, 390 and 375. The `?` key keeps opening the shortcut sheet, `f` keeps opening feedback, `g s` keeps going to settings. Spec: `docs/design/specs/starter-followups-3.8.1.md`.

## Scope impact

- `docs/requirements.md` §17 FB1.1 ("On desktop `?` opens a help menu … On a phone `?` opens the same help menu as a sheet") and §3.9 command palette line ("`?` opens the help menu"): the button that opens the menu becomes ⋮; the `?` key opens the shortcut sheet. The 3.8.1 task for #682 makes this edit (docs impact: requirements).
- 3.9.0 guide: `docs/design/specs/guide-tours.md` and its agreed boards put `tour this page` and `take the guide` in the "`?` menu". They go at the top of the ⋮ menu's help rows instead; same rows, same order, new opener. This PR updates the spec's wording; #342 (T-UG17) and #328 (T-UG04f) get the same note. The guide canvas boards are not redrawn (the rows are unchanged; the builder renders them in the ⋮ menu and lists it as a derived state).
- No v1 out-of-scope item; no ADR (a UI pattern inside ADR-0175 and the design system).

## Operator decision

Accepted 2026-12-13 in the 3.8.1 prework (option D on the canvas, operator's own proposal: "move all the `?` options under there … keep the header uncluttered"). Issue: #682.
