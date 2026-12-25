# Visual audit: Upcoming follows a saved planned entry (#773)

Skill run on wi/feat/guide-rework/773. Scratch copy of `data/demo.sqlite` (migrated, login user added), uvicorn on 127.0.0.1:8123, Chromium, under the orch-feat-guide-rework heavy lock. The template change is one attribute (`data-focus-id` on the planned row of `upcoming-row.html`); the behaviour change is the response of `POST /planned`.

## Routes and diagnostics
| Route | Viewports | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /ledger?view=upcoming (after a save into the next period: `step=1`) | 1440, 1024, 375 | 0 | not measured separately | 0 | 0 | 0 |
| /ledger?view=upcoming (after a save inside the shown range) | 1440, 1024, 375 | 0 | not measured separately | 0 | 0 | 0 |

The one console error per viewport is the 422 of the deliberately failing save (below).

## Per case (demo period 07 dec - 06 jan, run on 25 dec 2026)
- Save dated 2027-01-10 from Upcoming: response `HX-Location: /ledger?view=upcoming&step=1&focus=p-3`; the page at that URL shows `jan 07 jan - 06 feb`, the row `audit next` with `-321.45 PLN` and `data-focus-id="p-3"`. Same at 1024 and 375 (375 screenshot viewed: next_375.png, the period and rows render, no overflow).
- Save dated 2026-12-25 (inside the shown period): no `HX-Location`; toast url `/ledger?view=upcoming&focus=p-4`; range stays `dec 07 dec - 06 jan`; row `audit same` `-12.00 PLN`, `data-focus-id="p-4"`.
- Failing save (empty amount): 422, the dialog is returned with the visible error "Enter an amount above 0.00", no `HX-Location`.

## Step 3b
- Template: one attribute printed from a view-model string, no arithmetic, no `float`.
- Rendered amounts equal the saved values (-321.45, -12.00).
- Not verified: the `HX-Location` header driven by htmx in the browser (the script saved by fetch and navigated to the header's URL); dark theme (no visual change); the audit ran on the demo clock.

## Findings
None blocking.
