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

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /ledger?view=upcoming[dialog open, next-period save, in-range save, 422, forced 500/409] x 1440/1024/375 x light/dark (Chromium, htmx followed HX-Location; scratch demo copy, port 8035)
FINDINGS:
  - RETURN base-ui /ledger?view=upcoming[next-period save] @ 1440/1024/375 light+dark: the success toast vanishes within 450 ms. The HX-Trigger toast lands in #toast-root, then HX-Location swaps body (layouts/base.html:168) and drops it; the row sits below the fold, so the save has no visible confirmation. An in-range save keeps its toast (r2-1440-dark-2-moved-600ms.png, r2-375-dark-2-moved-600ms.png, form_responses.py:503)
SUGGESTIONS:
  - After the move focus is on body and the row is off screen; scroll to or focus `focus=p-<id>` once a consumer exists.
  - The moved URL drops active filters (form_responses.py:468).
VERDICT: RETURN

## Round 2 (toast and focus)
htmx followed `HX-Location` (swap of `#main` only): URL `...&step=1&focus=p-3`, toast "planned · browser next saved for wed 20 jan" visible 1 s later, saved row inside the viewport, at 1440 and 375.
