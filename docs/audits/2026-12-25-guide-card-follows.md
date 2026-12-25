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
CHECK-UI: PASS (HINT new-template `fragments/guide/pill.html`: D10 State-paused; HINT new-component `.rd-guide-window`: D9 `.gr-window`; both drawn by the handoff)
ROUTES: /today[off-path, pill], /ledger[off-path, pill], /settings?tab=categories[arrival on a covered step, pill], /accounts[chapter end, pill], /ledger?view=upcoming[step 6 prerequisite, step 7, how it works, pill] x 1440/1024/375 x light/dark
Round 3 at c7e0106a: the 8 round-1 states re-checked (60 captures in the reviewer scratchpad `ur777r3/shots/`, all
viewed; horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures 0 on every row) plus
focus and flow probes. Closed: forward actions are `rd-btn--primary` (1); the chapter-done card shows and its
`continue: Categories` goes to Categories with focus on the card title (3); focus moves to the pill after pause (4,
half); the 375 pill sits at y 688-732, above the tab bar (5); the pill reads `3 guide · 3 of 15 · resume` (6); step 7
draws the window box, `On payday: 10 dec – 9 jan, then 10 jan – 9 feb` and the muted `Calendar months: 1 dec – 31 dec`,
equal to `anchor_preview` (7); off-path reads `This step is on Settings › categories.` (8). Recorded deviation (`now
on` stays in the top row): intent kept, accepted.
FINDINGS:
  - RETURN handoff /settings?tab=categories[arrival on a step the data already covers] @ 1440/1024/375 light, dark: still no `now on Categories` (round-1 finding 2). The fix sets `where` on `step_status == done` only; the card shown is the `already_done` variant, which has none. Reached by `next: Categories` from Accounts and by the chapter's `continue` (arrive-done-categories-1440-light.png, beh-chapter-continue-1440-light.png; guide_view.py:553)
  - RETURN UX all routes[pill resume] @ 1440 light: after the pill's resume focus stays on `<body>`, on the step's page and from Today, by click and by Enter, at 0.5, 1.5 and 3 s (round-1 finding 4, resume half; D10, AC 11). The chapter's `continue` does focus the title (beh2 probe; guide.js:230, pill.html:5)
  - RETURN UX all routes[paused, any page load] @ 1440/1024/375: the pill's `autofocus` takes focus on every full-page load while paused, so keyboard and screen-reader users start at the bottom-corner pill and the skip link is passed over; D10 moves focus to the pill only on collapse (pill-ledger-375-light.png shows the ring on load; pill.html:13)
SUGGESTIONS:
  - Step 7 with `how it works` open is 774 px tall: at 1024 x 768 and 375 x 812 its top edge sits above the viewport (y −30, −22); the title stays visible (anchor-how-1024-light.png).
  - The step 6 prerequisite (#805), the failed line's `back online` text on a 500, and the off-path `pause` in the action row stand from round 1.
VERDICT: RETURN
