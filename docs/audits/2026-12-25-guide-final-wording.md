# Visual audit: guide final wording v5 (#785)

Scope: copy only. `web/guide_copy.py`, `guide_copy_steps.py`, `guide_copy_tours.py`, `guide_copy_overlay.py`, `guide_copy_types.py`, `guide_view.py`, `guide_entry.py`, `routers/guide.py`; no template, CSS or JS change. Handoff: wording v5 (`04-wording-proposal.md`, approved in review round 5) and `docs/design/specs/guide-rework-copy.md` (its "Waiting for #799" table). Reviewed at 13a937dd.

## Browser sweep (frontend-visual-audit, Chromium, light and dark)
Scratch DB: migrated copy of `data/demo.sqlite`, fresh review users (never `data/budget.sqlite`), server on 127.0.0.1:8785, today 2026-12-25. Walker user: start the guide, then each step open, do it by POST, the done card, `next`. Pay rule monthly from 28 dec, start on payday, rent rule, planned item 29 dec, budget 900.00, goal Holiday 2,000.00 with 200.00 set aside. Menu user: never started, then paused at step 3. Every state at 1440 and 375 in light and dark (375 with the peek opened), 1024 light spot checks. 224 captures.

| State (route) | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
| --- | --- | --- | --- | --- | --- |
| ⋮ menu: never started, paused, finished (/today) | false | 0 | 0 | 0 | 0 |
| Paused notice (/today) | false | 0 | 0 | 0 | 0 |
| 1 account open, done (/accounts) | false | 0 | 0 | 0 | 0 |
| 2 accounts tour (/accounts) | false | 0 | 0 | 0 | 0 |
| 3 categories open, done (/settings?tab=categories) | false | 0 | 0 | 0 | 0 |
| 4 entry open, done (/ledger) | false | 0 | 0 | 0 | 0 |
| 5 transfer unavailable, open, done (/ledger) | false | 0 | 0 | 0 | 0 |
| 6 pay, 7 anchor, 8 bill, 9 planned: open and done (/ledger?view=upcoming) | false | 0 | 0 | 0 | 0 |
| 10 rules (/plan/rules) | false | 0 | 0 | 0 | 0 |
| 11 budget open, done; 12 one month; 13 ripple (/plan?tab=budget, forecast) | false | 0 | 0 | 0 | 0 |
| 14 goal open, done, done with set aside (/plan?tab=goals) | false | 0 | 0 | 0 | 0 |
| 15 today, finish card (/today) | false | 0 | 0 | 0 | 0 |
| Page tours: accounts, categories, ledger, upcoming, rules, budget, forecast, goals, today | false | 0 | 0 | 0 | 0 |
| Overlay tours: new entry, send feedback, starter drawer, paid by existing (opened from the dialog's tour link) | false | 0 | 0 | 0 | 0 |

No card leaves the viewport; no card text overflows its box. At 375 the peek's top line ends in an ellipsis (#776 design). Paid by existing was read at 375 and 1024 (at 1440 the running step card held the slot). Screenshots: `scratchpad/ur785/shots/<state>__<width>__<theme>.png` (`__open` = 375 peek opened); viewed: every 1440 light card's text, the 375 shots of steps 1, 2, 3, 4, 5, 15, the budget tour, the finish card and the new entry overlay, 1024 budget done, and the menu at 1440 and 375.

## Step 3b
No template changed, so no `hx-target`, arithmetic or `float` to check; the static guards cover the rest. Numbers on cards equal what was stored: `200.00 in Everyday is set aside for Holiday` (20000 minor posted), `How far you are toward 2,000.00 PLN` (target), finish row `a 900.00 budget` (default posted 900.00). Failed saves: not exercised (copy-only change).

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework-copy.md (wording v5 `04-wording-proposal.md`, r5 `04f`)
CHECK-UI: PASS (colours, lengths, tokens)
ROUTES: /accounts[1 open, done; 2 tour; page tour], /settings?tab=categories[3 open, done; page tour], /ledger[4 open, done; 5 unavailable, open, done; page tour], /ledger?view=upcoming[6, 7, 8, 9 open and done; page tour], /plan/rules[10; page tour], /plan?tab=budget[11 open, done; 12; 13; page tour], /plan?tab=forecast[13; page tour], /plan?tab=goals[14 open, done, set aside; page tour], /today[15; finish; page tour; menu never, paused, finished; paused notice; overlays new entry, feedback, starter drawer, paid by] x 1440/1024/375 x light/dark
Matches v5: every step title; bodies of steps 1, 3, 5, 6, 8, 9, 10, 13, 14, 15; every dialog line and cancelled line; done lines outside the waiting table; points of steps 2, 4, 10, 13, 14; budget step and tour points 1 to 3 read `The period.` / `The bar.` / `The ⋮ menu.`; page tours of ledger, upcoming, rules, forecast, goals and today; all four overlay tours; paused notice; menu rows `take the guide`, `resume the guide · step 3 of 15`, `take the guide again`; finish title and body.
FINDINGS:
  - RETURN handoff every route with a fed line [done cards] @ 1440/375 light/dark: renders `Jar on the counter · Levi's fed`; v5 decision 5 is `{fed} · {starter_name} is fed`, and the spec contradicts itself (line 132 `is fed`, line 180 `'s fed`) (s01-account-done__375__dark.png, s03-categories-done__1440__dark.png; guide_copy.py:56).
  - RETURN handoff /ledger[4 open] @ 1440 light, 375 light: body reads `Everything goes in through new entry; it opens on happened. On a phone, new entry is the + at the bottom.`; v5 is `Everything goes in through new entry. Press it; it opens on happened.` with the phone sentence as a separate line shown below 48rem only, so desktop now tells the user about a + it does not have. Not in the waiting table or the differences (s04-entry-open__1440__light.png; guide_copy.py:375-378).
  - RETURN handoff /settings?tab=categories[3 done] @ 1440 dark, 375 dark: the step still shows point 4 `Income anchor.`; v5 retires it from the step (Categories page tour only). The card says `The page has three groups:` and then lists four points, with the stepper at `1 of 3` (s03-categories-done__1440__dark.png, s03-categories-done__375__dark__open.png; guide_copy.py:203-209 via done_pins at :350).
  - RETURN handoff save-failed line (all step cards with a dialog): still the old `Not saved yet, so the step stays open. Try again when you're back online.`; v5 is `Not saved: the app couldn't reach the server. Try again; the step stays open.` (code; guide_copy.py:45).
  - RETURN handoff /today[15, page tour] @ 1440 light: point 3 reads `Type an amount for your new per-day figure. It warns you if it would use money...`; v5 is `...to see your new per-day figure. It warns you if paying it would use...`. The v5 point is 27 words, over the 25-word budget, so the cut is reasonable, but it is not listed under "Differences from v5" (s15-today__1440__light.png; guide_copy.py:133-134).
  - RETURN handoff /plan?tab=budget[page tour] @ 375 light: no `Scopes.` point; v5 is "Step 11 points, plus the scopes point" (`Edit budget can cover every month, every {month}, or this month only. The narrower one wins.`). Not listed (tour-budget__375__light__open.png; guide_copy.py:504-506).
  - RETURN handoff v5 states and points that render nowhere and are in neither the waiting table nor the differences: step 2 `Credit limit.` point; set aside · free and Over shown with nothing set aside and no account over (v5: absent until they apply; the list shows 6 points while the stepper says `1 of 4`, s02-accounts_tour__1440__light.png); the phone text-only lines (Reconcile, ⋮ menu, Promote); prerequisite cards for steps 6, 8 and 11 (`This step needs an income category...` + `add category`); step 6 point `Your pay's next date.`; step 7 `Which income is your pay?` and its already-done line; step 9 task `promote it · optional`, `✓ Promoted.`, the short-period date variant and the chapter 4 end line (after step 9, next goes straight to Rules); the step 11 bar and step 13 committed variants; the step 15 passkey hint; tour chrome `{n} things to know here.` and `Nothing to show here yet...`; Recently deleted empty state. Fix: build them, or list each in the spec with its owner issue (code: guide_copy.py, guide_copy_steps.py).
  - ESCALATE handoff /settings?tab=categories[3 open] @ 1440 light: v5 body says `Keep the starter categories below`, but the starter list is the `starter categories` button at the top right (#772) and nothing is below the card's target. Should the approved line change (for example `Press starter categories to start from a list, or add your own.`)? (s03-categories-open__1440__light.png; guide_copy.py:344-346)
  - Known, not counted (brief): step 7 shows the fallback body without the window or the how it works disclosure (#777); off-path `take me back` (#777); finish rows and passkey hint (#805, waiting table); welcome (#781); Settings guide controls (#784); placeholders (#799).
SUGGESTIONS:
  - Add the placeholder-only differences to the waiting table: budget tour body `Your budget for {period_month}.`, goal detail body `{goal}: how far...`, Year marks `↻ is every {month}.`, FX `count in {base_currency}`, Preferences `Base currency ({base_currency})`, unavailable `...here: {reason}.`, step 4 point `Your entry. {entry}, in Actual.`
  - The ⋮ menu row `resume the guide · step 3 of 15` wraps `of 15` onto a second line at 1440 (menu-paused__1440__light.png); fits at 375.
  - The spec's "Every string" table lists the budget step's and tour's `1. The period.` twice (pins plus done_pins); the render shows it once.
  - Pre-existing: step 9 done numbers its points 3 and 4, with no stepper count, when the planned item falls in the next period (s09-planned-done__1440__light.png).
  - `DIALOG_CANCELLED` is retired in v5 but stays as the fallback at guide_card.py:130; no step reaches it.
  - Pre-existing (#776/#783): at 375 the opened peek cuts a point mid-line above the fed line (s03-categories-done__375__dark__open.png).
VERDICT: RETURN
