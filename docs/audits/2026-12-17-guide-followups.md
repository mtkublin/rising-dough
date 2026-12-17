# Visual audit: guide follow-ups (#751, #752, #753, #749)

Skill run at 997edf13 (merged into wi/feat/guide/docs-390). Scratch copy of `data/demo.sqlite` (migrated, login user added), dev server on 127.0.0.1:8123, Chromium, under the heavy lock. Screenshots in `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4120e2e7-fe07-4da3-a0cc-5aa72884aebd/scratchpad/shots/` (viewed: `tour_ledger__375-light.png`, `tour_accounts__1024-light.png`, `overlay_feedback__1440-dark.png`, `g3_dialog__375-light.png`, `g3_today__1440-dark.png`, `plain_settings_tab_prefs__1440-dark.png`).

## Routes and diagnostics
| Set | Rows | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| Plain, no guide: /today /ledger /ledger?view=upcoming /accounts /plan/rules /plan?tab=budget /plan?tab=goals /settings?tab=prefs /settings?tab=categories, 1440/1024/375 x light/dark | 108 | 0 | 0 | 0 | 0 | 0 |
| Page tours (help menu "tour this page"): /ledger, /ledger?view=upcoming, /accounts, /today, /plan/rules, /settings?tab=prefs, /plan?tab=budget + /accounts with scroll, 3 widths x light/dark | 48 | 0 | 0 | 0 | 0 | 0 |
| Feedback overlay tour on /today and /ledger, 3 widths x light/dark | 12 | 0 | 0 | 0 | 0 | 0 |
| Guide running: /today /ledger /accounts /plan/rules, new-entry/override dialog, at 1440 light+dark, 1280, 1024, 375 light+dark | 40 | 0 | 0 | 0 | 0 | 0 |
| Paused notice, Preferences guide card (before start, after start, paused) at 1440/1280/1024/375 | 30 | 0 | 0 | 0 | 0 | 0 |

(`/reports` was in the first list by mistake; it is not an app route, 404 each time, excluded.)

## Per item
- #751: pin badges render above the spotlight on all tours; /accounts tour at 1024 and 375: hole tops follow the page scroll (420 -> 270 after scrolling 150 px at all widths). The grey pins on the table scroll container were not separately exercised (demo table does not scroll horizontally at 1024).
- #752: page-tour header reads `TOUR · LEDGER › UPCOMING`, `PLAN › RULES`, `SETTINGS › PREFERENCES` etc.; `got it` button present; overlay tour card (feedback) has `close` in the top row and `got it`, card left of dialog at 1440 (24-404 vs 440-1000), 1024 and 375 above the sheet. Starter badge clear of the card at 1440/1280/1024/375 (0 overlaps). Dialogs at 1280: card 24-404, dialog 602-1122, no overlap. Below 1200 the `guide · 1/12` pill sits in the header above the backdrop at 375 (the earlier "pill hidden" finding is gone). Ringed control at 375 on /today: not exercised (step 1 has no ring). Ruled task rows and phone toast stack: not exercised in the sweep.
- #753: Preferences guide card shows `start` for a never-started guide, `start over` + `resume at step 1` when paused; paused notice shows `stop` and `resume`. /plan/rules hero refresh after adding a rule: NOT exercised (rules page has only a filter form here); held-back toast: NOT exercised.
- #749: /today at 1440/1024/375 renders Levi card and animated badge; minified bundle: 108 plain-route rows and the guide rows show no styling loss in the screenshots viewed (settings prefs, today, ledger, accounts tours).

## Step 3b
- Templates (guide fragments, rules-hero, help-menu): `rg` for `float`, `/ 100`, `* 100`, `{% set` returns nothing.
- Swap targets: hx-target ids in the guide fragments (#guide-card, #guide-notice-slot, #modal-root) are present on the pages; duplicate ids 0 after the guide actions run. The single-match count per target and the hx-swap-oob refresh were not measured live.
- Rendered numbers: no number printed by the guide templates; rules hero shows -13,754.94 PLN out / in +23,252.61 / net +9,497.67 / 27 rules (not compared against the service).
- Forced 404/409/500 saves and a non-PLN/JPY money check: NOT run.

## Findings
- Medium: /ledger tour at 375, pin badge "1" overlaps the "Actual 616" tab label; #751 says badges stay clear of tab labels (tour_ledger__375-light.png).
- Low: /accounts tour at 1024, the tour card covers the pins on the right-hand table columns (tour_accounts__1024-light.png); check against the accepted deviations.
- Not verified (gaps above): rules hero OOB after add, held-back toast, ruled task rows, phone toast stack, forced failing saves.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide,docs/design/guide/,docs/design/specs/guide.md
CHECK-UI: PASS (colours, lengths, tokens; HINTs new-component/new-template/new-property are the guide's own handoff components and tokens, docs/design/guide + specs/guide.md: not an undesigned change)
ROUTES: /settings?tab=prefs[guide never started, step 1 make_it_yours + Starter keep-clear, two toasts, paused], /ledger[page tour, tab pin], /plan/rules[page tour], /accounts[page tour], /today[feedback overlay tour, overlay close, guide running, paused notice, stop confirm] x 1440/1024/375 x light/dark
Reviewed at d15ebbc2 (feat/guide 6ec7756d merged) on a scratch copy of data/demo.sqlite, Chromium, under the orch-390 heavy lock; boards rendered from docs/design/guide/pages (steps/01-make-it-yours, steps/07-ledger--tour, tours/feedback-dialog, tours/new-entry, tours/accounts). Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4120e2e7-fe07-4da3-a0cc-5aa72884aebd/scratchpad/uir/shots/
Diagnostics: horizontalScroll false, duplicateIds 0, consoleErrors 0, requestFailures 0 on every row.
Checks:
- #751/6ec7756d tab pin: on /ledger the "1" sits before the label inside the tab at every width and theme; badge box vs label text range overlap 0 (6/6). Pins legible above the spotlight in both themes.
- #752 page-tour header reads TOUR · LEDGER / TOUR · PLAN › RULES / TOUR · ACCOUNTS; task rows ruled (40 px rows, 1 px rule, right aside SYSTEM NOW / OPTIONAL) as on the 01-make-it-yours board; keep these is outline, skip a muted link; overlay card close removes the card, dialog stays open (6/6).
- #752 Starter keep-clear: 1440 0 of 3 Starter controls under the card, theme ring clear; 1024 0 of 3; 375 1 of 3 (accepted: ringed control wins).
- #752 phone toasts: two toasts stack from the top (8-40, 48-80) clear of the sheet; desktop toasts bottom-left, clear of the card.
- #753 Preferences: start before a run, start over + resume at step 1 when paused; paused notice stop (secondary-rule) + resume (outline); stop opens the confirm dialog ("keep it" / "stop the guide").
- #749 /today renders the Levi card with the body-placed starter-motion link, no styling loss in both themes.
- Not exercised live: /plan/rules hero OOB after a saved rule (covered by tests/e2e/journeys/test_rules_hero_refresh.py), held-back toast.
FINDINGS:
  - RETURN handoff /ledger, /plan/rules, /accounts [page tour] @ 1440/1024/375 light+dark: the lone `got it` sits centred in the card; the tours boards (tours/accounts.html, tours/new-entry.html) and the rule's own comment put it at the right. Two auto margins split the free space: the new `.rd-guide-card__actions:not(...) > .rd-btn { margin-inline-start: auto }` plus the empty `.rd-guide-card__nav { margin-inline-start: auto }` (tour_ledger__1440-dark.png, tour_ledger__375-light.png; src/budget_planner/web/static/rd/css/components/guide.css:113, :128)
  - RETURN UX /settings?tab=prefs [guide step 1, Starter keep-clear] @ 1024 and 375 light+dark: keepClear scrolls the ringed theme switch flush to the viewport top (box top 0); the 2 px ring, drawn 4 px outside it, loses its top edge, at 375 the "theme" label is off screen, and the phone toast stack (now from the top) lands on the control just used. The focal ring of the step is cut. scrollIntoView({block: 'nearest'}) after the region scroll ignores the ring offset; a scroll-margin-top on the target (ring offset + width + a space step) keeps it whole (step1__1024-light.png, step1__375-dark.png, zoom_step1__1024-light.png, zoom_step1__375-light.png, toasts__375-light.png; src/budget_planner/web/static/rd/js/guide.js:71-74, guide.css:472)
  - Accepted (brief, a9698aef): "take the guide" only in the ⋮ menu; Starter on phone, ringed control wins; /accounts 1024 card over table pins = follow-up #755. Intent kept for each.
SUGGESTIONS:
  - Overlay tour card (#599, pre-existing): header reads SEND FEEDBACK where the boards draw TOUR · SEND FEEDBACK, and its `got it` is a quiet link where the boards draw outline-sm; align with the page-tour card or name it in the PR deviations (overlay__1440-light.png).
  - Tab pin now sits inside the tab's start and the tab widens by space-6 + space-3 during a tour; the board draws it on the outer corner. Worth one line under PR #734 "Design deviations".
  - skip / back render without the underline the boards draw on link buttons (step1__1440-light.png).
  - Passkey footnote on the step 1 card is upper-case caption style; the board sets it in sentence case (pre-existing).
First-pass verdict (aab232f9): RETURN; superseded by the re-review below.

### Re-review
Reviewed at 8b21b909 (docs-390 aab232f9 + feat/guide + wi/feat/guide/752 adbf8fa6; fix d1d6784b: guide.css:131-132 empty nav hidden, guide.css:480-495 target scroll-margin-block-start, guide.js:71-76 keepClear honours it) on a fresh scratch copy of data/demo.sqlite, Chromium, under the orch-390 heavy lock. Screenshots: /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/4120e2e7-fe07-4da3-a0cc-5aa72884aebd/scratchpad/uir/re/shots/
LAYERS design-system=on: base-ui=on handoff=docs/design/guide,docs/design/guide/,docs/design/specs/guide.md
CHECK-UI: PASS (colours, lengths, tokens)
ROUTES: /ledger[page tour, tab pin], /plan/rules[page tour], /accounts[page tour], /settings?tab=prefs[guide step 1, Starter keep-clear, one toast, two quick toasts] x 1440/1024/375 x light/dark
Diagnostics: horizontalScroll false, duplicateIds 0, consoleErrors 0, requestFailures 0 on every row.
Checks:
- Finding 1 (lone `got it`) FIXED: on /ledger, /plan/rules, /accounts the empty nav computes display none and `got it` ends flush with the actions row's end (1440: 1318-1395 of 1057-1395; 1024: 902-979 of 641-979; 375: 273-350 of 25-350), both themes, matching tours/accounts.html and tours/new-entry.html (tour_accounts__1440-light.png, tour_ledger__375-dark.png, tour_plan_rules__1024-dark.png). Step-card nav unchanged: step 1 keeps `skip` + `keep these` at the end, nav display flex (step1__1440-light.png).
- Finding 2 (ring cut at the top) FIXED: /settings?tab=prefs step 1 ringed theme switch box top 14 at 1024 (ring top 8) and 66 at 375 (ring top 60), scroll-margin-top 14px / 66px; full ring visible in both themes; the THEME label at 375 is on screen (38-54) (step1__1024-dark.png, step1__375-light.png). The theme switch itself emits no toast; a Starter save shows one phone toast at 8-40, clear of the label and the ring (starter_toast1__375-dark.png). 1024 toasts stay bottom-left, clear of the card and the switch (starter_toast2__1024-light.png).
- Regression: tab pin on /ledger 375 badge 40-64 vs label 69-147, overlap 0 (6/6 widths x themes). Starter keep-clear at 1440: 0 of 3 Starter controls under the card, ring not under the card (step1__1440-light.png); 1024 0 of 3; 375 1 of 3 (accepted, ringed control wins).
FINDINGS:
  - Earlier RETURN findings 1 and 2: fixed (above).
  - Accepted (brief, a9698aef): unchanged from the first pass.
SUGGESTIONS:
  - Two quick Starter saves at 375: the second phone toast (48-80) sits over the ring's top edge and the top 14 px of the theme switch (66-112) for its dwell time; the label stays clear and it auto-dismisses. The scroll margin reserves one toast by design; reserving two, or stacking later toasts under the first, would keep it whole (starter_toast2__375-light.png, synth2__375-dark.png; guide.css:493-495).
  - First-pass suggestions stand (overlay card header and `got it` style, tab pin deviation line, link-button underline, passkey footnote case).
VERDICT: PASS
