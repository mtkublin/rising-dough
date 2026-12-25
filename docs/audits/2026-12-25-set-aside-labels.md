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
