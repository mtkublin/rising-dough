# Frontend visual audit: guide overlay tour header, got it, link-button underline, peek lines, toasts (#756)

Change: `components/guide.css` (underline on the link buttons, the collapsed peek's `now on` line in its own grid
row, the phone ring margin reserves two toasts), `fragments/guide/card.html` (`got it` outline class for the overlay
tour, a test id on the top line), `guide_copy_overlay.py` (`tour · ...` headers), `guide_card.py` and
`guide_view.py` (one `outline` flag on the overlay `got it`). Branch `wi/feat/guide-rework/756`.

Scope of this record: the implementer ran the e2e and contract checks below; the ui-reviewer ran the viewport sweep
(849bb083, scratch DB in the session scratchpad, port 8756, never `data/budget.sqlite`).

## Routes and states to sweep

| State | Route | Setup |
|---|---|---|
| feedback tour | `/today` | press `f`, `tour` |
| new-entry tour over the ledger | `/ledger` | press `n`, `tour` |
| collapsed peek with `now on` | `/accounts` | guide on step 2, 375 |
| categories step | `/settings?tab=categories` | guide on step 3, two toasts |

## Behaviour contract (Step 3b)

1. Header and button: the overlay card header reads `tour · send feedback` and `got it` is the outline `rd-btn`
   (not quiet, not primary) with a border, at 1440, 1024 and 375, light and dark (e2e
   `test_overlay_card_header_and_got_it_match_the_boards`; contract `test_guide_tour_overlays.py`).
2. Opaque dialog: on `/ledger`, with the spotlight up over the new-entry dialog, every filter label whose centre
   lies inside the dialog's box is covered by the dialog (`elementFromPoint`) at 1440 and 375 (e2e
   `test_the_new_entry_dialog_is_opaque_under_the_tour_spotlight`). The dialog panel is `--color-panel`, opaque;
   the capture at both widths shows no label through it. It did not reproduce on this base, so no CSS change.
3. Peek: at 375 the collapsed card's step line and `now on Accounts` sit one above the other (e2e
   `test_the_collapsed_peek_keeps_the_step_line_and_now_on_line_apart`) and the card stays within the peek height.
4. Link buttons: `skip` (and `back` when offered) compute `text-decoration-line: underline` (e2e
   `test_link_buttons_skip_and_back_are_underlined`, 1440 and 375).
5. Passkey hint: one string (`STEP1_PASSKEY_HINT`, "Signing in on your phone too? Add a passkey in Settings
   › Security and skip the password.") on `p.rd-muted`; `.rd-muted` sets colour only, no `text-transform`, so it
   renders in sentence case wherever it shows (the finish card without a passkey).
6. Toasts: two toasts at 375 during the categories step do not intersect the ringed control's box (e2e
   `test_two_toasts_at_375_never_cover_the_ringed_control`); the ring's scroll margin now reserves two toasts.
7. No arithmetic or `float` in the template diff; swap targets unchanged (`#guide-card`).

## Viewport sweep (ui-reviewer, 849bb083)

Every row ran at 1440, 1024 and 375, light and dark (Playwright `color_scheme`, reduced motion). Signals are
`horizontalScroll / overflowingElements / duplicateIds / consoleErrors / requestFailures`; every row of the 13 states
x 3 widths x 2 themes read `false / 0 / 0 / 0 / 0`.

| Route [state] | 1440 | 1024 | 375 | Checked in the shots |
|---|---|---|---|---|
| `/accounts` [page tour] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | header `tour · accounts`; `got it` is `rd-btn--primary` (finding) |
| `/settings?tab=categories` [page tour] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | header `tour · settings › categories`; `got it` primary |
| `/plan/rules` [page tour] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | header `tour · plan › rules`; `got it` primary |
| `/today` [feedback overlay tour] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | `tour · send feedback`; `got it` `rd-btn rd-btn--sm`, 1px border, both themes |
| `/ledger` [new-entry dialog, spotlight] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | `tour · new entry`, outline `got it`; every filter label under the dialog box hit-tests to the dialog (`elementFromPoint`); no label or wash shows through in either theme |
| `/accounts` [step 2 peek] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | 375 closed: step line y 657-677, `now on Accounts` y 677-697, apart; expand opens and closes; stepper, expand, pause hit-test to themselves |
| `/plan?tab=forecast` [step 13 peek] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | 375 closed: `13 of 15 · plan…` over `now on Forecast`, no overprint, both themes |
| `/ledger` [step 2 off its page] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | card with `continue: Accounts`, no now-on line |
| `/today` [step 13 off its page] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | 375 closed peek: one step line, controls usable |
| `/settings?tab=categories` [step 3 ringed, two toasts] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | 375: ring y 242-286, toasts y 8-40 and 48-80, no overlap, at rest and scrolled to the top |
| `/settings?tab=categories` [ring forced to the viewport top, two toasts] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | 375: `scrollIntoView` honours the new scroll margin, ring at y 118, under the second toast (80) |
| `/settings?tab=categories` [step 3 done, link buttons] | false/0/0/0/0 | false/0/0/0/0 | false/0/0/0/0 | `back`, `skip` compute `underline`, offset 3px (`--underline-offset`) |
| `/today` [finish card, no passkey] | false/0/0/0/0 | - | false/0/0/0/0 | hint in sentence case, `text-transform: none`, muted ink legible in dark (375 light, 1440 dark) |

Step 3b by the reviewer: forced 404, 409 and 500 on the overlay `got it` post each showed the error toast with
`retry`; Tab from the new-entry dialog reaches the card's `close`, the three lines and `got it`; the template diff adds
only a class branch and a test id (no arithmetic, no literals); `#guide-card` is the only swap target touched and stays
unique. Shots: session scratchpad `ur756/shots/<state>__<width>__<theme>.png` (plus `__closed`/`__open` for the peeks,
`gotit-fail-<code>__1440__light.png`, `finish__375__light.png`, `finish__1440__dark.png`).

## UI review
LAYERS design-system=on: base-ui=on handoff=none (brief: docs/design/guide-rework/ boards, docs/design/specs/guide-rework-copy.md)
CHECK-UI: PASS
ROUTES: /accounts[page tour, step 2 peek], /settings?tab=categories[page tour, step 3 two toasts at rest / at top / ring at viewport top, link buttons], /plan/rules[page tour], /today[feedback overlay tour, step 13 off-page peek, finish card], /ledger[new-entry spotlight, step 2 off-page], /plan?tab=forecast[step 13 peek] x 1440/1024/375 x light/dark
FINDINGS:
  - RETURN handoff /accounts, /settings?tab=categories, /plan/rules [page tour] @ 1440, 1024 (375 once expanded) light and dark: `got it` renders as the filled primary button (`rd-btn rd-btn--sm rd-btn--primary`); the tour boards draw it as the outline `rd-btn` (rework `pages/tours/plan-year--first.html`, guide package `pages/tours/accounts.html`: `b-btn--outline`), the same fix this item made for the overlay tours; not listed as a deviation (shots `tour-accounts__1440__light.png`, `tour-rules__1024__dark.png`; `src/budget_planner/web/guide_view.py:736` passes `primary=True`, `fragments/guide/card.html:134`)
SUGGESTIONS:
  - The open card (desktop and the expanded peek) still sets `now on …` beside the step line, so `3 of 15 · give it a shape` wraps to two lines and at 375 to three; the step boards draw `now on` on its own row under the step line (`steps/03-categories.html`). Same fix as the peek, for the open state; follow-up if not here.
  - Closed peek at 375: the pin line truncates to `The…` on step 13; a wider pin column or the title instead would carry more.
  - A failed `got it` post closes the overlay card even though the tour is not recorded (the error toast shows); keeping the card open would let `retry` make sense.
VERDICT: RETURN
