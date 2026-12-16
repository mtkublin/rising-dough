# Visual audit: Ledger page tours (#350)

Skill run at 75c6bb69, scratch DB `/tmp/scratch-350.sqlite` (demo copy, migrated, 3 transactions soft-deleted by SQL, 43 overdue planned rows): `/ledger?view=upcoming`, `/ledger/recently-deleted` x 1440/1024/375 x light/dark, 90 rows, five signals 0. Card copy, help-menu row, no layout shift (also row geometry vs the parent commit, so `.rd-up-menu` shifts nothing), pins out of flow: ok. Step 3b: no hx, form or arithmetic added.

Findings: upcoming slots 1-4 lie under the card at 1440 and 1024 and after scroll at 375; slot 3 is 0x0 at 375. Deleted: clear.

Screenshots: scratchpad `a350/`.

## UI review
