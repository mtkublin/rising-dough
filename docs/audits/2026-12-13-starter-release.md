# Visual audit: starter release candidate 3.8.0 (T-GS20, #184)

Skill frontend-visual-audit on 586dc97f (feat/starter after release bookkeeping; the app code is that of 36226dc2). Scratch copy of demo.sqlite (migrated, login user), uvicorn per run, Chromium via Playwright, heavy lock. Starter states by seeded check-ins: dormant, sleepy, bubbly (plus an "open" run with yesterday's check-in for the Today check-in flow); a fresh DB for the welcome dialog.

## Routes and results

Sweep: `/today`, `/ledger`, `/ledger?view=upcoming`, `/ledger/recently-deleted`, `/accounts`, `/plan`, `/plan?tab=goals`, `/plan?tab=year`, `/plan/rules`, `/settings`, `/settings?tab=prefs`, `/settings?tab=fx`, `/settings/feedback`, `/settings/password`, `/settings/security`, `/settings/users`, `/auth/sessions`, `/starter` (full page), `/goals/1`, plus `/today` with the drawer opened and closed (header badge click). 4 starter states x 3 viewports (1440, 1024, 375) x light, dark: 504 rows (all routes, drawer, reduced motion), then 48 rows for the settings tabs the first pass missed. Login (`/auth/login`) at 3 viewports, both themes.

| Surface | 1440 | 1024 | 375 |
|---------|------|------|-----|
| all routes above, dormant, sleepy, bubbly, open, light and dark | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today drawer open and closed (badge), 4 states, both themes | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today welcome dialog open (fresh DB), both themes | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /today after a check-in (card, badge, toast region), both themes | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| settings Preferences starter shown and hidden; /today with starter hidden | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |
| /auth/login | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |

Cells are horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures. Totals: horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0, no broken images. The only console lines are the browser's "Failed to load resource" for provoked 422/404/409/500 answers, excluded as provoked. `data-theme` matched the requested theme on every sweep row.

Known, cited, not blocking: /login at 375 (#681) and the header wrap at 1024 (#682) raised no signal in this run (login 375 and every 1024 header row: all five 0).

Reduced motion (`prefers-reduced-motion: reduce`, 1440 and 375, light and dark, /today, /starter, /settings, all 4 states): `document.getAnimations().length` = 0 on every row, and 0 after a check-in; the same /today with no preference runs 56 animations in the dormant and open states (the other two states are static). Badge and card still change state on a check-in.

## Step 3b

- Swap targets: every `hx-target` selector (other than `this`) matches exactly one element on every row, before and after swaps; `#starter-checkin`, `#starter-art`, `#starter-badge`, `#starter-live`, `#modal-root` each match once after a check-in, in all 3 viewports and both themes.
- Failing saves: forced 404, 409 and 500 on POST /starter/welcome (dialog stays open), POST /starter/checkins (control not left looking saved), the undo POST (still shows covered) and POST /settings/preferences/starter each show one visible `▲` flash ("That item was not found...", "That item changed in the meantime...", "Something went wrong on our side."). The real 422 (name over 24 characters) shows "▲ Name must be 1–24 characters." in the form, which stays in place. The preference is not written on a forced failure.
- Saves that work: [ say hi ] stores `starter_welcomed`; a check-in marks today covered and undo reverses it; hidden removes the badge and card from /today, `/starter` answers 404, shown restores them.
- No arithmetic or `float` in templates: the starter fragments and pages hold no `/ 100`, `* 100`, `float`, `set` or currency literals (rg over `fragments/starter/`, `pages/starter/`, `starter-form.html`, `preferences.html`); the starter state and number come from the service.
- IDs and listeners: no duplicate id after any swap; `starter-changed` has emitters and listeners. Money on the page is untouched by this item (non-PLN and JPY formatting: no starter surface prints money).
- Scratch DB only.

## Sizes (gzip level 6, the dev server sends uncompressed)

| Route | CSS raw | CSS gz | JS gz (with htmx 16,901) |
|-------|---------|--------|--------------------------|
| /today | 218,119 | 43,174 | 61,194 |
| /starter | 221,351 | 44,308 | 61,194 |
| /ledger, /ledger?view=upcoming | 207,478 | 40,850 | 62,313 |
| /accounts, /settings, /settings/feedback, /settings/users, /goals/1, /ledger/recently-deleted, /plan | 207,478 | 40,850 | 61,194 |
| /plan?tab=goals, /plan?tab=year, /plan/rules | 207,478 | 40,850 | 63,655 / 64,004 / 62,076 |
| /settings/password, /settings/security, /auth/sessions | 207,478 | 40,850 | 64,582 |
| /auth/login | 211,418 | 41,885 | 4,408 |

CSS budget 51,200: the largest is /starter at 44,308 (6,892 under). On /today the starter adds starter-motion.css (2,324 gz); the welcome dialog stylesheet loads only when shown (T-GS17b: +628).

Lighthouse `resource-summary:stylesheet:size` on /today: run 49112025178 (36226dc2) was cancelled and 49112551084 (586dc97f) too; the latest finished pr.yml run is 49108149021 (9d0f7d93), whose perf job failed only on `largest-contentful-paint` for /today (2576.6 ms against 2500, advisory), the stylesheet and script assertions passed; the log does not print their values, and no Lighthouse artefact is uploaded. The measured transfer above (43,174 B) stands for the stylesheet figure until f558410f's run (49113328354) finishes.

JS: the app scripts on /today are 61,194 - 16,901 (htmx) = 44,293 B gz by per-file sum, over the 40 kB (40,960) line of this check and the 30 kB in requirements 10.2; starter-motion.js is 1,047 B of it, so the excess is not the starter's (43,246 B without it). The enforced Lighthouse script budget (307,200 B raw, 171,266 on /today) passes. Triage: pre-existing, needs an owner decision, see findings.

T-GS14c `tests/integration/services/test_starter_perf.py`, run alone under the lock: 6 passed in 2.6 s; the p95 test reads 0.0363 s (median 0.0361, max 0.0686, 20 runs, 20,000 transactions, CPU time) against the 0.5 s ceiling.

## Findings

- JS over the 40 kB line (above): triaged, not caused by the starter; flag to the operator.
- /today LCP 2576.6 ms on the last finished CI run (advisory, over 2500): to check on the f558410f run.
- The first sweep covered `/settings` as the categories tab only; Preferences was added as `/settings?tab=prefs` and the starter form audited there.
- Settings Preferences: the Starter card's setting label reads "LEVI" (the name) beside a "shown / hidden" control; legible, left as designed.
- No layout, overflow, duplicate-id, console or request findings.

Screenshots (viewed: /today bubbly 375 dark, the drawer 375 dark, Preferences 1440 dark; the rest by diagnostics): scratchpad gs20/out (`<state>/`, `x_<state>/`, `interact/`). The orange header, Levi card and "open" badge wrap cleanly at 375; the Starter card on Preferences sits between Appearance and Workspace.

## UI review
LAYERS design-system=on base-ui=on handoff=docs/design/goals-starter (pages today/today, today--dormant, today--welcome, today--milestone-toast, starter/drawer, settings/preferences; MOTION-SPEC.md; specs goals-starter, starter-checkin-undo)
CHECK-UI: PASS (base origin/main; HINT new-template/new-component/token lines all belong to the goals-starter handoff)
ROUTES: /today[dormant (clock +38 d), sleepy, bubbly, overflowing, welcome, check-in, undo, re-check-in, toast], /today[drawer from badge, from "open ->"], /ledger[badge], /settings?tab=prefs[starter], /starter[full page] x 1440/1024/375 x light/dark; reduced motion 1440 light/dark per state; Tab order on /today
Evidence: ui-reviewer scratchpad uir/ (out/, hi/, fu/, fu2/, ho/ = handoff renders). Five signals 0 on every row; data-theme matched; one toast per milestone, no doubles after undo and re-check-in; the drawer opens from the badge and from "open ->" at every width (phone bottom sheet at 375), Esc returns focus to #starter-badge; reduced motion 0 animations (31 to 56 without); welcome autofocuses [ say hi ], Esc leaves it unacknowledged (accepted deviation); dormant card, badge and drawer match today--dormant in both themes.
FINDINGS:
  - ESCALATE (closed) base-UI/UX /today[welcome -> say hi] @ 1440 light, 375 dark: after [ say hi ] the badge turns bubbly while the card keeps "sleepy, Slow and sleepy" until a reload or check-in (hi/afterhi_card_1440_light.png; web/routers/starter.py:96 control refetch reads the stored card while GET /starter/badge syncs). Same split after closing the drawer opened from "open ->" (out/drawer_link__dormant__1440__light.png: drawer "bubbly" over the "sleepy" card; fu2 bubbly toast 375 dark: badge overflowing, card bubbly) and after a check-in (out/checkin__open__375__dark.png). #685 accepted only the check-in case; this is the first thing every user sees after the upgrade. Question was: ship 3.8.0 and widen #685, or fix first? Closed by the orchestrator under the operator's standing no-pause rule (apply the recommended option): 3.8.0 ships, #685 widened to the say-hi, drawer and check-in mismatches (comment and title on #685).
SUGGESTIONS (non-blocking):
  - Dormant drawer: "RECENT FEEDS" caption with no rows and no empty line (fu2/dormant_drawer_375_dark.png); add a one-line empty state.
  - Preferences Starter card: no rule between LEVI and NAME rows and the hint sits 4 px left of its label, unlike the handoff (out/prefs__dormant__1440__dark.png vs ho/settings_preferences.html_1440_dark.png).
  - Toast action 36 px tall at 375 (known, #683).
VERDICT: PASS
