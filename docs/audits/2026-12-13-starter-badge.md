# Visual audit: header starter badge (T-GS18, #182)

Skill frontend-visual-audit at 5f5e12d9, fresh migrated scratch DB (one login user, never `data/budget.sqlite`), uvicorn dev server, Chromium, run under the heavy lock. Handoff reference: header in `docs/design/goals-starter/pages/today/today.html`.

Routes: /today /ledger /plan /accounts /settings /starter (the badge's no-JS full-page target), each at 1440, 1024 and 375, light and dark, in three states: seed badge (after an account and one `GET /starter/badge`), fed (after a check-in), hidden (`show_starter` off). 108 captures: 6 routes x 3 viewports x 2 themes x 3 states.

| Rows | Result |
|------|--------|
| rising/fed states (72 captures: all 6 routes x 1440/1024/375 x light/dark) | horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0 |
| hidden, 5 app routes x 6 (30 captures) | same, all zero; badge markup absent (badgeCount 0) |
| hidden, /starter x 6 (1440/1024/375 x light/dark) | 404 by design (S1.9), so one "Failed to load resource" console error each; the other four signals 0. Expected, not a defect |

Totals: horizontalScroll=0 overflowingElements=0 duplicateIds=0 consoleErrors=0 (6 forced/by-design 404s excluded) requestFailures=0.

## Badge states
- Seed badge: the seed state reached was **sleepy**, not rising: accessible name "Levi is sleepy. Open starter", `data-state="sleepy"`. Rising was not reached on the scratch DB (it needs the first goal), so "Levi is rising. Open starter" was not observed here; the name pattern is "{name} is {state}. Open starter" and is asserted for states in unit tests.
- Fed: after the check-in on /today at 1440 light the badge refetched `/starter/badge` once (counted by a request listener) and carried `data-fed`; at 1024/375 and dark the check-in was already done by the first run (no button), so only the persisted `data-fed` was seen there. Opening /starter (full page) records the look and clears it, as designed.
- Hidden: `POST /settings/preferences/starter` show off answers 200; `GET /starter/badge` answers 200 with an empty body; `GET /starter` 404 (HTMX and full page); every page renders no badge.
- 375: header holds badge (x 106-150, 44 px), "?" and "settings" (x 202-279, y 40-84), sign out; settings reachable, no horizontal scroll, in both themes. At 1440 the badge sits left of [ new entry ].
- /starter full page: the drawer is an open dialog (non-modal, `open` attribute), main has zero height because the dialog is fixed; it is visible (x 509 w 421 at 1440; full width at 375, taller than the 812 viewport, page scrolls).

## Stylesheet transfer on /today (Lighthouse `resource-summary:stylesheet:size`, budget 51200)
Dev server is uncompressed. Sizes of the three sheets: app.bundle.css 198181 B, starter-motion.css 10867 B, overrides.css 9297 B = 218345 B raw. Gzip -9 (prod transfer): 36702 + 2375 + 3568 = **42645 B**, under 51200 with 8555 B headroom. The bundle gzips to 36702 B against 36613 B on feat/starter (+89 B for this item).

## Step 3b
- Swap targets: `#modal-root`, `#upcoming-list`, `#afford-result` each match exactly 1 element; `#starter-badge` and `#starter-badge-slot` 1 each; duplicate ids 0 after the drawer opens.
- Failing saves visible (forced 404/409/500 via route intercept): opening the drawer from the badge shows a flash each time ("That item was not found...", "...changed in the meantime...", "Something went wrong on our side. Try again."); undo of the check-in with the same three codes shows the flash and the card stays "today's covered" (not left looking saved).
- Rendered = service: badge name and state equal the starter view (Levi, sleepy); the drawer heading reads "Levi". No money on the badge. Templates (`badge.html`, `base.html` block, `pages/starter/index.html`, `drawer.html`): no `float`, `/ 100`, `* 100`, `set`, currency or period literals.
- Listeners and emitters: `starter-changed` is emitted by the drawer and check-ins and listened to by `#starter-badge-slot` and `#starter-checkin`.
- Scratch data only.

## Findings
1. **Settings hide does not remove a live badge** (Behavior, non-blocking). With the badge on /settings?tab=prefs, switching "Show the starter" to hidden saves (200, toast) but `#starter-badge` stays in the header until reload. `save_starter_preferences` (`routers/settings.py`) triggers only the toast, not `starter-changed`, so the 200-empty refetch never happens. Suggested: also `trigger(response, ...)` the `starter-changed` event on a save (the refetch returns the empty 200).
2. Rising state not exercised (see above); sleepy only.

## Screenshots
Under the audit scratchpad `gs18/out/{rising,fed,hidden}_{light,dark}_{1440,1024,375}_{today,ledger,plan,accounts,settings,starter}.png` and `live_hide_settings.png`. Viewed: rising light 1440 and 375 /today (badge left of new entry / settings, no overflow), rising dark 375 /starter (drawer content, header intact).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/pages/starter/drawer.html,docs/design/goals-starter/pages/today/today.html
CHECK-UI: PASS (HINT new-component .rd-badge-btn and HINT new-template pages/starter/index.html are both drawn by the handoff: `.rd-badge-btn` in the package's `static/css/starter.css:26`, the full-page drawer is `pages/starter/drawer.html`; not a skipped designer)
ROUTES: /today[badge sleepy, bubbly (real), rising, overflowing, dormant (injected fragment), focus, drawer open], /ledger[badge, drawer open], /settings?tab=prefs[badge, live hide], /starter[full page] x 1440/1024/375 x light/dark
Reviewer run: bc4b5e3f, copy of data/demo.sqlite migrated + one login user, uvicorn on 127.0.0.1:8741, Chromium under the heavy lock; screenshots in the reviewer scratchpad `gs18rev/out/` (demo_*, state_*, nobadge_*, focus_*, drawer2_*, starterpage_*, handoff_today_*, hide_live_dark_375.png). All 18 route x width x theme rows: horizontalScroll=false, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0.

Checked:
- Design system: `.rd-badge-btn` uses `--size-control` (44 px), `--color-rule`, `--radius-pill` only; same rules as the handoff's `starter.css:26-27`. Badge art legible in both themes for all five states (state_*_{light,dark}_*.png); dormant and sleepy still read on the dark ground.
- Handoff: order in `.rd-topbar__actions` is badge, [ new entry ], ?, settings, sign out, as in `pages/today/today.html:55-59`. At 1024 the actions wrap to a second row with the badge first (topbar 120 px vs 60 px without the badge, nobadge_light_1024.png); the handoff page wraps identically at 1024 (handoff_today_1024.png), so this matches the design. At 375 the badge sits left of "?" (the base app's help button, which the handoff page predates) and settings; settings at x 202-279, 44 px tall, no horizontal scroll.
- Accessible name "Levi is sleepy. Open starter" / "Levi is bubbly. Open starter" read from the live badge; rising name rendered from the fragment ("Levi is rising. Open starter"), injected into /today and captured at every width and theme (state_rising_*.png). The seeded demo copy reaches sleepy, then bubbly after the drawer launch; rising itself was not reached from data (it needs health >= 58).
- Keyboard: Tab order skip link, brand, main nav (desktop/tablet), badge, [ new entry ]; focus ring is the global 2 px solid outline (ink in light, ground in dark), visible (focus_*.png). Enter on the badge opens the drawer as a modal dialog labelled by `starter-drawer-name`.
- The bc4b5e3f fix: on /settings?tab=prefs at 375 dark, switching "Show the starter" to hidden removes `#starter-badge` without a reload (hide_live_dark_375.png).
FINDINGS:
  - none for this branch.
SUGGESTIONS:
  - Cross-item, not this branch's scope: the drawer the badge opens is unstyled (no `.rd-sdrawer*` rule anywhere in `static/`; the dialog background is transparent, page content shows through and the /starter full page runs flush to the screen edge; drawer2_badge-click_ledger_light_1440.png, starterpage_light_375.png). The same happens from the Today card's "open" link on feat/starter, and the drawer styling is T-GS18b (#298, open). Because the badge now opens that drawer from every page, #298 must merge before 3.8.0 is released.
  - Re-show after hide: the hidden refetch swaps the whole `#starter-badge-slot` out, so switching "Show the starter" back to shown on the same Settings page leaves no listener and the badge only returns on the next navigation (hide.py: restored count 0). Return an empty slot span (same id, hx-get, hx-trigger) instead of an empty body so the badge reappears in place.
  - 1024: the badge pushes the actions to a second row on every page. This matches the handoff, but a designer pass could keep a one-row header at tablet width (for example, settings as an icon).
VERDICT: PASS
