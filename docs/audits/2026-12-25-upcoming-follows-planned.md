# Visual audit: Upcoming follows a saved planned entry (#773)

Scratch copy of `data/demo.sqlite`, uvicorn on 127.0.0.1:8123, Chromium, under the heavy lock. Template change: `data-focus-id` on the planned row.

## Routes and diagnostics
| Route | Viewports | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /ledger?view=upcoming after a next-period save and an in-range save | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |

The one console error per viewport is the 422 of the failing save.

## Cases
- Next period (2027-01-10): `HX-Location: /ledger?view=upcoming&step=1&focus=p-3`; page shows `jan 07 jan - 06 feb`, row `-321.45 PLN`, `data-focus-id="p-3"`; 375 screenshot viewed.
- Inside the range (2026-12-25): no `HX-Location`, range stays `dec 07 dec - 06 jan`, row `-12.00 PLN`.
- Failing save (empty amount): 422 dialog with "Enter an amount above 0.00".

## Step 3b
No arithmetic in the template; rendered amounts equal the saved values. Not verified: htmx following `HX-Location` in the browser (the script navigated to the header's URL); dark theme.

## Round 2 (toast and focus)
htmx followed `HX-Location` (swap of `#main` only): URL `...&step=1&focus=p-3`, toast "planned · browser next saved for wed 20 jan" visible 1 s later, saved row inside the viewport, at 1440 and 375.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[next-period save, in-range save, filtered move, Back/Forward, dialog reopen, 422, forced 500/409] x 1440/1024/375 x light/dark (round 3, 37d0ad34; Chromium followed HX-Location; scratch demo copy, port 8035)
FINDINGS:
  - Round 1 RETURN (toast lost) closed: the toast stays 3 s; #main matches a full load (label, hero, counts, tabs, nav, title); filters kept.
  - Round 2 RETURN (scroll back on every settle) closed: the row is centred once and `focus` leaves the URL; at the top, opening and closing new entry keeps scrollY 0. Back and Forward restore range and account filter (1440-light-7-forward.png).
SUGGESTIONS:
  - After a move the closed dialog stays in #modal-root (hidden); an in-range save empties it.
VERDICT: PASS
