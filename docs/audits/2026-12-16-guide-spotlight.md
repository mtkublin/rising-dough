# Visual audit: guide spotlight (#339)

Skill run at 60697a6d, scratch DB: `/dev/components` and `/accounts` (accounts_tour step, two injected `data-guide-pin` slots as the e2e), dark and light at 1440, 1024, 375. Five signals 0 on all 12 rows. Aria-hidden, no focus trap, hole/slot alignment after scroll and resize, line 2 ring and veil, click-outside clear, reduced motion: ok. Step 3b: no hx, form, money or arithmetic added.

Finding: the specimen box has no CSS, so its svg renders nothing.

Screenshots: scratchpad `a339/`.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (base `wi/feat/guide/338`; HINTs: specimen box, `--guide-fade`)
ROUTES: /dev/components[specimen], /accounts[tour rest, line 2, cleared] x 1440/1024/375 x light/dark
FINDINGS:
  - none. Re-sweep at d77987f8: five signals 0 on 12 rows; the specimen now draws dim, holes, veil and ring in both themes (scratchpad `r339/specel-*`). Spotlight matches the handoff. The 160 ms `--guide-fade` is accepted: the handoff names 160 ms, which matches no token, and it is used in one rule.
SUGGESTIONS:
  - Promote `--guide-fade` to tokens.css as `--duration-guide-fade` (like `--duration-shelf-band`) if a second rule uses it.
  - The focus outline on a line is square inside a rounded card (guide.css:281).
  - At 375 the sheet covers most of the screen: check in #347 that real slots scroll clear of it (`r339/acc-line2-light-375.png`).
VERDICT: PASS
