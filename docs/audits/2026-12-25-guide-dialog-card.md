# Frontend visual audit: the step card stays usable while its dialog is open (#780)

Change: `src/budget_planner/web/static/rd/js/guide.js` only (spec `docs/design/specs/guide-rework.md` D4). While a
`<dialog>` is open the step card moves into it (a manual popover, top layer: left of the dialog from 1200 px, the corner or
phone sheet below). Below 1200 px the dialog gets bottom padding of the card's measured height. When the dialog closes the
card goes back to `#guide-root` with its cancelled line. A dialog tour card replaces the step card while it shows. No
template, CSS or token change. Design reference: `docs/design/specs/guide-rework.md` D4.

## Run

Visual-auditor run on 7299c17b, scratch copy of `data/demo.sqlite` (migrated), Chromium, fresh guide on the pay step (step 6),
the entry step (step 4) and the planned step (step 9), route `/ledger?view=upcoming` (entry: `/ledger`), new-entry dialog
opened from the header link (the tab bar + at 375). Light and dark, 1440x900, 1024x800, 375x800: 18 sweeps. Screenshots
(viewed: card, dialog, ring, tour card): `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780/{light,dark}-{1440,1024,375}-{pay,entry,planned}-{open,tour}.png`.

## Diagnostics (dialog open, after settle; identical in light and dark)

The two 1024 entry sweeps (light, dark) stopped at the tour click (F1): their five signals were not captured; the
other 16 sweeps are measured.

| Route | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /ledger?view=upcoming, new entry open (pay, planned) | 1440 | false | 0 | 0 | 0 | 0 |
| /ledger, new entry open (entry) | 1440 | false | 0 | 0 | 0 | 0 |
| /ledger?view=upcoming, new entry open (pay, planned) | 1024 | false | 0 | 0 | 0 | 0 |
| /ledger, new entry open (entry) | 1024 | not captured | not captured | not captured | not captured | not captured |
| /ledger?view=upcoming, new entry open (pay, planned) | 375 | false | 0 | 0 | 0 | 0 |
| /ledger, new entry open (entry) | 375 | false | 0 | 0 | 0 | 0 |

The tour card state and the state after closing are also 0/0/0 on every completed sweep. A first pass logged one 422
console line per sweep from my own incomplete save (no category); with a category there were no console errors.

## Card measures (elementFromPoint at the card centre hits the card; opacity 1; exactly one `[data-guide-card]`, all 16 completed sweeps; the 1024 entry boxes are from the screenshot)

| Viewport | Step | Card box (l,t,r,b) | Dialog box | Over first field (amount) | Over dialog | Ring lit |
|---|---|---|---|---|---|---|
| 1440 | pay | 24,568,404,876 | 460,24,980,876 | no | no | kind-repeats |
| 1440 | entry | 24,0,404,424 | 460,24,980,876 | no | no | kind-happened |
| 1440 | planned | 24,486,404,876 | 460,24,980,876 | no | no | kind-planned |
| 1024 | pay | 620,468,1000,776 | 252,24,772,776 | no | yes (corner) | kind-repeats |
| 1024 | entry | 620,0,1000,424 | 252,24,772,776 | no | yes (corner) | kind-happened |
| 1024 | planned | 0,386,380,776 | 252,24,772,776 | no | yes (corner) | kind-planned |
| 375 | all three | 8,654,367,720 (peek, one row) | 0,24,375,800 | no | yes (sheet) | repeats / happened / planned |

(1024 entry: box read from the screenshot, the card sits top right over the dialog's header.)
Ring: the ringed tab is visible and not covered (hit test true) on every completed sweep; on 1024 entry the repeats tab is covered (F1).

## Behaviour

- Esc and the close button, every completed sweep (16): card back in `#guide-root`, one card, the step's own line shown ("Closed without
  saving. Press [ new entry ] when you're ready." on pay, entry and planned), the page marker set before opening survived
  (no reload; one main-frame navigation per sweep), no dialog open.
- Save (1440 entry, 375 pay, both succeeded): dialog closes, card back in `#guide-root`, one card, marker survived, no
  reload. The 375 save needed the dialog scrolled (F2).
- 375: card is the one-row peek (`data-guide-peek=closed`, 359x66) while the dialog is open; after the dialog closes the
  earlier state returns (peek stays closed on entry and planned, where it started closed; unset, i.e. open, on pay,
  where it started unset).
- Dialog tour (tour link, 16 of 18; 1024 entry could not click it, F1): exactly one card, the `overlay_new_entry` tour card replaces the step card, on top at
  its centre; "close" on it brings the step card back inside the dialog (adopted, one card, same step, same peek state).
- Failing save (422 from an incomplete form) leaves the dialog open with the card in it; the dialog's own error text was
  not examined.

## Step 3b

No template touched (guide.js only): no arithmetic or float in templates; rendered numbers unchanged. Swap targets:
one `[data-guide-card]` in the document before, during and after open, tour, close and save (no duplicate ids after those
swaps). Failing save: the dialog stays open with the card in it (error text not examined). Not run: forced 404/409/500
(no state-changing form was added or changed).

## Findings

- F1 (major, 1024, entry step only): the card is placed top right over the dialog header and covers the dialog's tour link
  and close button, and the "repeats" tab (hit tests false for close, tour and kind-repeats; a real click on tour timed out,
  light and dark). Esc still closes it. Cards on pay and planned do not cover those controls. Screenshots:
  `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780/light-1024-entry-open.png`, `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780/dark-1024-entry-open.png`.
- F2 (minor, 375): the peek card sits over the dialog's last rows; the Save button is hit-test false at scroll top and the
  centre click lands on the card. A scrolled, normal click saved (bottom padding works). `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780/dark-375-pay-open.png`.
- F3 (minor, 1024 pay): the card covers Save and the right end of the due date field (Save hit test false at scroll top;
  reachable with the reserved bottom padding). `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/698ee046-b29d-4139-8ced-76f0f8fec171/scratchpad/a780/light-1024-pay-open.png`.
- F4 (note): `a[data-guide-overlay-tour]` matches 2 elements in the open dialog; not examined further.
