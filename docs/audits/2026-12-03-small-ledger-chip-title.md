# Frontend audit: SMALL ledger category chip title (2026-12-03)

Change: SMALL (T-UR104; T-UR102 is test-only). `fragments/rows/transaction-row.html` gets `title="{{ row.category_name }}"` on the `.rd-chip` category chip. No CSS, no forms, no HTMX targets changed. Branch wi/docs/post-v3.3.0-handoff/SMALL, sha 44732938.

Run: frontend-visual-audit skill, `DIAGNOSTIC_JS` from scripts/audit_frontend.py, logged in through the real login form. Scratch DB: migrated copy of data/demo.sqlite at /tmp/small-audit.sqlite (never data/budget.sqlite); category 7 (66 transactions) renamed "Reconciliation and household utilities". Screenshots: /tmp/small-shots/ledger_{1440,1024,375}.png (and _320 via res.json at /tmp/small-shots/res.json); ledger_375.png viewed.

| Route | Viewport | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /ledger | 1440 | false | 0 | 0 | 0 | 0 |
| /ledger | 1024 | false | 0 | 0 | 0 | 0 |
| /ledger | 375 | false | 1 (known, below) | 0 | 0 | 0 |
| /ledger | 320 | false | 1 (known, below) | 0 | 0 | 0 |

Known: the 1 element at 375/320 is `a.rd-tabs__tab` (right=380), clipped inside its `overflow-x:auto` tab strip; already listed as known in docs/audits/2026-11-28-sweepcss.md. A title attribute cannot affect layout.

Chip evidence (long-named chip, computed): title equals the text "Reconciliation and household utilities" at all widths; 1440 and 1024 the chip fits (scrollWidth = clientWidth, 292 and 248); at 375 and 320 it truncates (scrollWidth 292 > clientWidth 98, text-overflow ellipsis), as designed below 48rem. All 50 chips on the page carry a title equal to their text (0 mismatches). The 375 screenshot shows truncated chips ("RECONCILI...", "ENTERTAIN...") with no row overflow.

Step 3b: no forms or hx-target changed. `rg` for float, `/ 100`, `* 100`, `{% set` in transaction-row.html: no match; the diff is one attribute printing the existing view-model value `row.category_name` (same value as the chip text). Failing-save, money-format and rendered-number checks: not applicable (no number or form touched).

Findings: none.
