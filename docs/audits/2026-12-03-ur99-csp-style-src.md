# Audit: UR99 nonce-only style-src (T-UR99)

Item branch tip audited: `8e88f8c1` (first pass on `60f6c669`, redone on the new tip). Baseline: MAIN `e404d48b` (ancestor of the tip; it contains UR100). Chromium via Playwright, the `frontend-visual-audit` diagnostics, scratch DB (copy of `data/demo.sqlite` plus a preset category #ff9f43 (Groceries) and custom ones, #123456 (Takeaway), #00b7db, #b611e4, #dbb700, #3f16d4). Never `data/budget.sqlite`.

Change: `style-src 'self' 'nonce-..'` without `'unsafe-inline'`; custom colour rules moved to `<span hidden data-color-rules>`, loaded by `static/rd/app/color-rules.js` into one constructed stylesheet at load and on `htmx:load`; htmx `attributesToSettle` = class, width, height.

## Routes x viewports (1440 / 1024 / 375)

/today, /ledger, /ledger?view=planned, /ledger?view=recurring, /ledger/recently-deleted, /plan?tab=budget|year|forecast|analytics, /accounts, /settings?tab=categories|fx|prefs, /settings/security, /auth/login (unauthenticated). 16 routes x 3 viewports = 48 rows on the item and 48 on MAIN.

| Diagnostic | Result (all 48 rows) |
|---|---|
| horizontalScroll | 0 |
| overflowingElements | 0 |
| duplicateIds | 0 |
| consoleErrors | 0 (CSP violations: 0, also via a `securitypolicyviolation` listener) |
| requestFailures | 0 (no 4xx or failed static request) |

Harness note: my first route list used `/ledger?view=deleted`, which is not a view (422, console line "Failed to load resource ... 422"); the deleted panel is `/ledger/recently-deleted` (clean). Excluded, not an app defect.

Side by side with MAIN: the computed `--cat` and `--cat-edge` of every `[data-color]` element is identical in all 48 pairs (for example `c-123456` #123456/#123456, `orange` #ff9f43/#c77c34, `c-dbb700` #dbb700/#a98d00). Diagnostics are identical to MAIN. The item has 0 `<style>` elements where MAIN has 1. Rendered pages checked in screenshots: /ledger @1440 (custom and preset chips coloured, filter bar, tabs), /today @375 (hero intact, UR100 padding, no overlap; the missing-FX note is absent because the scratch data has no account without a rate).

Screenshots: `/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/508e007f-34ba-4968-8f9c-4044398cfcc0/scratchpad/shots/item_chromium_{desktop,tablet,mobile}_<route>.png`, MAIN in `main_chromium_*`, swaps in `*_int_*.png`.

## Swaps (expectations 3 and 4)

Constructed-sheet rule count (item): /ledger 4 on load, 4 after each of 5 category-filter swaps and after clearing it (bounded, no accumulation); tab switches are page loads (planned 0, recurring 4, actual 4). Ledger edit-dialog save: 4. Today quick-add (dialog save plus today refresh): 4. Settings category colour edit x5: 5 (stays flat).
No `securitypolicyviolation` and no console error in any flow. No flash-of-grey on swapped ledger rows (grey count at `htmx:afterSettle` is 0 on all 24 filter-swap settles).

Settle: no template or CSS uses `htmx-added`, `htmx-settling` or `htmx-swapping`, and no template has an inline `style=` attribute, so dropping `style` from `attributesToSettle` removes nothing. The dialog still opens with `rd-pop-in` 0.32s on both builds; no stuck `htmx-*` classes after a swap.

## Findings (pre-existing, same on MAIN, not caused by UR99)

1. Settings > categories, edit a category to a NEW custom colour: the saved row fragment (`fragments/rows/category-row.html`, from `saved_response`) carries no `data-color-rules`, and the save fires `budget-stale` only, not the settings-categories refetch. The chip stays grey (computed `--cat` empty) until reload. Same on MAIN (there the nonce'd rule was never delivered either). Rules sheet count stays flat. Fix: have the row fragment emit the rule span for `row.color_name` (the loader now handles it on `htmx:load`). Severity low.
2. Category picker inside the transaction dialogs (`catpick-*`): chips of custom-colour categories that have no row on the page (Bank Fees #00b7db in the ledger edit dialog; Takeaway on Today quick-add) have an empty `--cat` at settle (grey). Identical on MAIN. Severity low.

No finding is caused by UR99.

## Step 3b

- Template logic: `rg` of the changed templates for `float`, `/ 100`, `* 100`, `set`: none. The diff only replaces the `<style nonce>` blocks with the data span, adds the script tag and htmx config, and adds the UR100 `rate_note` paragraph (service value).
- Rendered numbers: the diff touches no number; item and MAIN pages render the same figures (Today -19.17 per day; ledger spent 19,417.18 PLN, matching MAIN).
- Swap targets: the tested swaps (`#ledger-table`, `#modal-root`, `#settings-categories`) matched one element; no duplicate ids after any swap (0 on all 48 rows).
- Failing saves: no form or handler changed; not re-forced here. One failed request (the 422 on my bad route) rendered the app's error page.
- IDs and listeners: unchanged by this item.

## WebKit (expectation 5)

Playwright WebKit (27.2, `webkit_mac14_arm64_special-2251`) launches, but `new_page`/`goto` hangs in this headless session (two attempts, killed after 20 s and 3 min). No WebKit CSP line could be recorded for /ledger or /today; WebKit remains unverified (the constructed-stylesheet path and `adoptedStyleSheets` need Safari 16.4 or later).

## Verdict

Item matches MAIN on colours and diagnostics with 0 CSP violations; no UR99 finding. Two pre-existing colour-on-swap gaps are reported for a follow-up.
