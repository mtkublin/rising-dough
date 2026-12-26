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

## Round 5 (ui-reviewer, 56dca1b6)

173326af: the pill's submit sets the sessionStorage key `guide-focus-card`; `guide.js` `focusCard()` runs on eval and on
every card `htmx:load` while it is set; the first keydown or pointerdown clears it. 56dca1b6 merges the #785 v5 wording.
Fresh scratch copy of `data/demo.sqlite`, migrated (user 1 demo data, anchor preference cleared; users 2 and 3 fresh).
Captures in the reviewer scratchpad `ur777r5/shots/` (viewed).

- Resume focus, user 3 paused at `categories`, focus sampled at 0.3, 0.8, 1.6 and 3 s after the press, light and
  dark alternating: same page (/settings?tab=categories) click 12 and Enter 12, from /today click 12 and Enter 12,
  from /ledger click 4 and Enter 4, at 1440 and at 375 (80 runs). Every sample of every run is `#guide-card-title`;
  0 runs end on `<body>`. At 375 the resumed card opens expanded (title visible), so the title, not the peek toggle,
  takes focus (focus-same-click-375-light-0.png). Console errors 0.
- The key clears: after resume, Tab moves focus on and removes the key; a reload then leaves focus on `<body>`
  (1440 and 375).
- Merge spot-check (78 rows, 13 states x 1440/1024/375 x light/dark; the five signals 0 on every row): `next:
  Categories` from Accounts and a direct load both show `now on Categories` with `next: Ledger` primary; the
  chapter-done card reads `where the money is: done.` / `Next: give it a shape.` with `continue: Categories` primary;
  the off-path line reads `You're on Today. This step is on Settings › categories.` with `continue: Categories`
  primary; step 6 prerequisite `Your pay needs an income category. Add one first.` with primary `add a category`
  (one line at 375); step 7 box `On payday: 10 dec – 9 jan, then 10 jan – 9 feb` plus `Calendar months: 1 dec – 31
  dec`; the pill reads `guide · 3 of 15 · resume`, above the tab bar at 375, on all five routes. Titles and the
  chapter-done strings match `docs/design/specs/guide-rework-copy.md` (`Your categories`, CHAPTER_DONE_TITLE/BODY).

| Route [state] | 1440 | 1024 | 375 |
|---|---|---|---|
| /today, /ledger [off-path, pill] | 0 | 0 | 0 |
| /accounts [arrive-next start, chapter-done, pill] | 0 | 0 | 0 |
| /settings?tab=categories [now on, pill, resume focus] | 0 | 0 | 0 |
| /ledger?view=upcoming [step 6 prerequisite, step 7, step 7 how open, pill] | 0 | 0 | 0 |

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/specs/guide-rework.md
CHECK-UI: PASS (HINT new-template `fragments/guide/pill.html`: D10 State-paused; HINT new-component `.rd-guide-window`: D9 `.gr-window`; both drawn by the handoff)
ROUTES: /settings?tab=categories[pill resume by click and Enter, now on, pause], /today[off-path, pill resume], /ledger[off-path, pill resume], /accounts[chapter-done, pill], /ledger?view=upcoming[step 6 prerequisite, step 7, pill] x 1440/1024/375 x light/dark
FINDINGS:
  - Closed (round 5): the round-4 RETURN on same-page pill resume focus. 80 of 80 runs (same page and other pages, click and Enter, 1440 and 375, light and dark) end on `#guide-card-title` (focus-same-click-1440-light-0.png, guide.js `focusCard`).
SUGGESTIONS:
  - The step 6 prerequisite strings (`Your pay needs an income category. Add one first.`, `add a category`) are not in `guide-rework-copy.md`; add them to the copy spec. The off-path `{step_page}` prints `Settings › categories`, the copy spec's `{page}` row shows `Settings › Categories`.
  - Step 7 with `how it works` open is taller than the viewport at 1024 x 768 and 375 x 812 (round 3).
  - The step 6 prerequisite (#805), the failed line's `back online` text on a 500, and the off-path `pause` in the action row stand from round 1.
VERDICT: PASS
