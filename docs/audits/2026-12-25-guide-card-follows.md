# Frontend visual audit: the guide card follows the user, pause leaves a pill (#777, #761)

Change: a card action that moves the run (`next`, `back`, `skip`, `resume`, `anchor-skip`) answers `HX-Location` to the
step's page when the request came from another page; a paused run answers `/guide/pause` with the resume pill
(`fragments/guide/pill.html`, id `guide-pill`) and every full-page render of a paused run carries exactly one pill
through `layouts/base.html`. The pill reuses the existing `rd-guide-pill` classes; no CSS or token is added. Spec:
`docs/design/specs/guide-rework.md` (D6).

## Evidence so far

- Contract (`tests/contract/test_guide_forward.py`): `next` from `/accounts` at `accounts_tour` answers `HX-Location:
  /settings?tab=categories` with an empty body; the same step on the same page swaps the card; no-JS answers 303; the
  pause answer holds the button `guide · 3/15` (`Resume the guide, guide · 3/15`); `/today`, `/ledger`, `/accounts`,
  `/settings` each hold exactly one pill while paused and none while running; a second user's state row is unchanged.
- E2E (`tests/e2e/test_guide_card.py::test_pause_leaves_a_pill_that_resumes_the_step`) at 1440x900 and 375x800: pause
  on `/settings?tab=categories`, the pill is in the viewport with text `guide · 3/15`, `status = paused`; clicking it
  restores the card of step `categories` and `status = in_progress`. 3 passed.

## Round 2 (the card follows to the next step's page)

- Header: the card on its step's page reads `now on <page>` (`data-testid="guide-where"`); away from it, the one link
  reads `continue: <page>` (no card text contains `take me back`). The paused notice reads `resume: <page>`.
- Step 6 without an income category is the prerequisite card (`add an income category`, one forward action). Step 7
  `POST /guide/anchor` sets the anchor and moves on like `anchor-skip`; `guide_page` passes `anchor_preview` on step 7.
- `start`, `start over` and the welcome's start follow the `HX-Location` rule of `next`. `add an account`, `add your
  pay` open their dialogs (`hx-get` into `#modal-root`). `keep calendar months` is a secondary `rd-btn rd-btn--sm`.
  `guide.js` unhides the failed line when a card-offer post answers 4xx or 5xx. The card stays before the header nav.
- Contract (`test_guide_forward.py`, 13 passed): header, off-path link, prerequisite, start rule, anchor advance, card
  order, dialog links, a second user's state unchanged. E2E (`test_guide_card.py`): next from Accounts lands on
  `/settings?tab=categories` with `now on Categories`; wandering to Today shows `continue: Categories`; pause then the
  pill on Today returns to the step's page. 4 passed at 1440 and 375.

## Round 3 (UI review RETURN fixes)

- Forward actions (`continue: X`, `next: X`, `add an income category`) draw `rd-btn--primary`. Arriving on a done step
  shows `now on <page>`. A chapter's last `next` answers the chapter-done card (the transient state now reaches
  `build_card`); its `continue: <page>` navigates. Off-path body uses the long name (`Settings › categories`).
- Pill: step badge plus `guide · 11 of 15 · resume`, above the tab bar at < 48rem. Focus: the pill after pause
  (`autofocus`), the card title after resume (`autofocus` plus `guide.js` after the refetch; JS 6784 B gzip).
- Step 7: the window box `On payday: A – B, then C – D` and a muted `Calendar months:` line
  (`AnchorPreview.next_window`). Recorded deviation: `now on` keeps the short page name; not moved to its own line.

## Visual sweep (ui-reviewer, 1b492dea)

Scratch copy of `data/demo.sqlite`, migrated; user 1 = demo data (anchor preference cleared for step 7), users 2
and 3 fresh (no accounts, no categories). Today 2026-12-25. Guide state set per capture; light and dark through
`color_scheme`. Captures in the reviewer scratchpad `ur777/shots/<state>-<width>-<theme>.png` (100, all viewed).

| Route [state] | 1440 | 1024 | 375 |
|---|---|---|---|
| /accounts [step 1 do, step 2 tour `next: Categories`, pill] | 0 | 0 | 0 |
| /settings?tab=categories [arrival do, arrival done, pill] | 0 | 0 | 0 |
| /ledger [off-path, step 4 arrival, step 5 `add an account`, pill] | 0 | 0 | 0 |
| /ledger?view=upcoming [step 6, step 6 prerequisite, step 7, step 7 how open, pill] | 0 | 0 | 0 |
| /today [off-path, pill, paused notice] | 0 | 0 | 0 |

`0` = horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0, in light
and in dark (96 sweep rows plus 4 arrival-done rows).

Step 3b: every `hx-target` matches one element, before and after the swaps; no duplicate id after next, continue,
pause, resume, anchor save or the dialog open. Failing saves: `POST /guide/anchor` forced 404, 409 and 500 shows the
flash and unhides the card's failed line; `POST /guide/skip` forced 404, 409 and 500 shows the flash, the card stays.
No arithmetic, `float` or literal in `card.html`, `pill.html`, `disclosure.html`, `base.html`. Step 7 dates equal
`guide_facts.anchor_preview` (payday window 2026-12-10 to 2027-01-10 exclusive = `10 dec – 9 jan`; calendar
2026-12-01 to 2027-01-01 = `1 dec – 31 dec`). The card prints no money. `start on payday` stores the anchor and
moves to step 8 (`bill`). `add an account` opens the new-account dialog in `#modal-root`. Tab order: skip link,
then the card, then the header nav.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS (HINT new-template `fragments/guide/pill.html`: drawn by the handoff, D10 State-paused)
ROUTES: /accounts[do, tour, pill], /settings?tab=categories[arrival do, arrival done, pill], /ledger[off-path, arrival, add an account dialog, pill], /ledger?view=upcoming[step 6, prerequisite, step 7, how it works, forced 404/409/500, pill], /today[off-path, pill, notice], chapter end x 1440/1024/375 x light/dark
Recorded deviations: `now on` with the short page name, and the header as a second `rd-guide-card__step` span,
keep D6's intent (the page is named on arrival): accepted.
FINDINGS:
  - RETURN handoff /today[off-path], /accounts[tour], /settings?tab=categories[done] @ 1440/1024/375 light, dark: the forward action (`continue: Categories`, `next: Categories`, `next: Ledger`, `add an income category`) is an outline `rd-btn rd-btn--sm`; Follow-off and Follow-done draw it as the filled primary (offpath-today-1440-light.png, follow-done-1440-light.png; card.html:127 ignores `action.primary` on links, card.html:140 gives the nav primary no `rd-btn--primary`)
  - RETURN handoff /settings?tab=categories[arrival on a done step] @ 1440, 375 light, dark: `next: Categories` from Accounts lands with no `now on` line (D6, AC 5); only the do card sets `where` (arrive-done-categories-1440-light.png; guide_view.py:618)
  - RETURN UX /accounts -> /settings?tab=categories[chapter end] @ 1440 light: `next` on the last step of a chapter run answers `HX-Location`, so the transient chapter-done card (`continue: Categories`) never shows; the user lands on Categories with only the pill (beh-chapter-done-1440-light.png; guide_flow.py:69)
  - RETURN UX all routes[pause, pill resume] @ 1440 light: focus drops to `<body>` after pause and after the pill's resume; D10 and AC 11 want the pill, then the card title (beh.json `pause.focus`, `pill_resume.focus`; pill.html:5, guide_flow.py:69)
  - RETURN UX all routes[pill] @ 375 light, dark: the pill (127 x 44 at y 744 of 812) sits on the tab bar and covers the `accounts` tab; D10 puts it above the tab bar (pill-ledger-375-light.png; pill.html:11)
  - RETURN handoff all routes[pill] @ 1440/1024/375: the pill reads `guide · 3/15`; State-paused draws the step badge and `guide · 11 of 15 · resume`; not a recorded deviation (pill-today-1440-dark.png; guide_page.py:71)
  - RETURN handoff /ledger?view=upcoming[step 7] @ 1440/1024/375 light, dark: the D9 window box is not drawn: no `On payday: … then …` line with the next window; `Calendar months` is an uppercase meta line under the disclosure (anchor-1440-light.png, anchor-how-375-dark.png; card.html:77)
  - RETURN handoff /today, /ledger[off-path] @ all widths: the body names the step page short (`This step is on Categories.`); the copy doc and Follow-off use {step_page} (`Settings › categories`); the recorded deviation covers `now on` only (offpath-today-1440-light.png; guide_view.py:562)
SUGGESTIONS:
  - The `now on` span shares the top row, so `3 OF 15 · GIVE IT A SHAPE` wraps to two lines at 1440 and 1024 (arrive-categories-1440-light.png); its own line, as drawn, reads better.
  - The step 6 prerequisite has neither the board's `▲` line nor `add category`; it links to Categories without coming back. That card is #805's.
  - The card's failed line says `Try again when you're back online` on a 500 too.
  - Follow-off also draws `pause` in the action row.
VERDICT: RETURN
