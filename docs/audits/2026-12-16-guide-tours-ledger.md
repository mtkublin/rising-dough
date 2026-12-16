# Visual audit: Ledger page tours (#350)

Skill run at 75c6bb69, scratch DB `/tmp/scratch-350.sqlite` (demo copy, migrated, 3 transactions soft-deleted by SQL, 43 overdue planned rows): `/ledger?view=upcoming`, `/ledger/recently-deleted` x 1440/1024/375 x light/dark, 90 rows, five signals 0. Card copy, help-menu row, no layout shift (also row geometry vs the parent commit, so `.rd-up-menu` shifts nothing), pins out of flow: ok. Step 3b: no hx, form or arithmetic added.

Re-sweep at 94da7b9c (#344 reveal() merged, `span[data-guide-pin]` inline-block nowrap), upcoming tour only: rest + lines 1-6 focused x 1440/1024/375 x light/dark, plus the deleted tour at 1440 light (60 captures, five signals 0 in all). Each focused slot: fully visible, clear of the card/sheet, below the header and above the tab bar (35/35), spotlight hole hugs the slot (35/35); slot 5 hole is one line (112x42 around an 88x18 tag) at all widths. No layout shift versus the no-tour baseline (all widths, both tours). Deleted tour: capture identical to the earlier one (rows, restore buttons, geometry); a comparison against the parent-commit server differed only because that server is a stale copy, tour vs no-tour is unchanged. Not findings (decided): slot 3 promote is 0x0 at 375 (text-only line), slot 6 is 0x0 at 375. No slot needed a scroll that the page could not give.

Findings: none (earlier findings 1-3 fixed).

Screenshots: scratchpad `a350/`.

## UI review
