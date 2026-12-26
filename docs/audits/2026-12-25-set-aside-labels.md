# Visual audit: allocate labels renamed to set aside (#774)

Scratch copy of `data/demo.sqlite` (migrated, password set on the copy), uvicorn on 127.0.0.1:8124, Chromium. Labels only: ids, routes and field names unchanged.

## Routes and diagnostics
| Route | Viewports | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /accounts | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |
| /goals/2 | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |
| /goals/2 set aside dialog | 1440, 1024, 375 | 0 | 0 | 0 | 0 | 0 |
| /goals/2 dialog, failing save | 1440, 1024, 375 | 0 | 0 | 0 | 1 (the 422) | 0 |

## Observed labels
- /accounts: column `SET ASIDE FOR GOALS`; rows `13,800.00 set aside · 3,191.29 free`.
- /goals/2: actions `[ set aside ]`, `release`, `edit`, `archive`; heading `History`; event `+ set aside`.
- Dialog title `set aside · Vacation`, submit `[ set aside ]`. Amount 999999999 shows `▲ Only 85.94 PLN is free in Cash Wallet.` at all three viewports; 375 screenshot viewed.

## Step 3b
No arithmetic in the templates; rendered numbers are the service values. Not verified: dark theme.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (reference: guide-rework wording, specs/guide-rework.md D10, AC 9)
CHECK-UI: PASS
ROUTES: /accounts[over notice], /plan?tab=goals[list, over status, empty goal, card menu], /goals/2[detail, history menu, set aside dialog, failing save 422, success toast, edit dialog, edit save toast, remove toast, undo], /goals/4[over], /goals/7[empty, long name] x 1440/1024/375 x light/dark
Round 2 at 38dd3893: scratch copy of data/demo.sqlite (migrated, password on the copy, Cash Wallet 500.00 set aside on 85.94), port 8036, Playwright Chromium. 66 captures: horizontalScroll false, overflowingElements 0, duplicateIds 0, requestFailures 0; consoleErrors 0 except the intended 422 on each failing save, which shows "▲ Only 3,685.81 PLN is free in Checking." No visible "allocat" in text, aria-label, title or placeholder anywhere reached.
FINDINGS:
  - Round 1 RETURNs closed: toasts now "Set aside 1.00 PLN for Vacation from Checking", "Saved", "Removed · +1.00 PLN back to Checking." at every width and theme.
  - Edit dialog title "edit money set aside · Vacation" fits one line at 375.
  - /accounts notice "Cash Wallet has 414.06 PLN more set aside than it holds. Release some from a goal or top up the account." reads well; wraps inside the notice at 375 and 1024.
  - The restore response sends the toast "Restored" (HX-Trigger, checked), but undo reloads the page (static/rd/js/app-toast.js:55-57), so it is never shown; unchanged behaviour.
SUGGESTIONS:
  - Guide copy still says "allocated" and "Allocate" (web/guide_copy.py:429,519,541,546) and the starter milestone "first allocation" (web/starter_view.py:121); the guide copy task #785 owns these.
  - Goals list over status wraps to 3 lines at 1024.
  - /accounts set-aside column clipping at 1024: #795.
VERDICT: PASS
