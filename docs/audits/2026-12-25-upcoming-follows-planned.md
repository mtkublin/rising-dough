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
