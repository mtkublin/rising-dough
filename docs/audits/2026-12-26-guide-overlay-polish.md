# Frontend visual audit: guide overlay tour header, got it, link-button underline, peek lines, toasts (#756)

Change: `components/guide.css` (underline on the link buttons, the collapsed peek's `now on` line in its own grid
row, the phone ring margin reserves two toasts), `fragments/guide/card.html` (`got it` outline class for the overlay
tour, a test id on the top line), `guide_copy_overlay.py` (`tour · ...` headers), `guide_card.py` and
`guide_view.py` (one `outline` flag on the overlay `got it`). Branch `wi/feat/guide-rework/756`.

Scope of this record: the implementer ran the e2e and contract checks below. The viewport sweep (signals per
route at 1440, 1024 and 375) is filled in by the visual-auditor the orchestrator sends; none is claimed here.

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

## UI review
(filled by the ui-reviewer)
