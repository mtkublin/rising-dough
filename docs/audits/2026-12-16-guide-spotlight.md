# Visual audit: guide spotlight (#339)

Skill run at 60697a6d, scratch DB: `/dev/components` and `/accounts` (accounts_tour step, two injected `data-guide-pin` slots as the e2e), dark and light at 1440, 1024, 375. Five signals 0 on all 12 rows. Aria-hidden, no focus trap, hole/slot alignment after scroll and resize, line 2 ring and veil, click-outside clear, reduced motion: ok. Step 3b: no hx, form, money or arithmetic added.

Finding: the specimen box has no CSS, so its svg renders nothing.

Screenshots: scratchpad `a339/`.

## UI review
