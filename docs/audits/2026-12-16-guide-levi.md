# Visual audit: Levi in the guide card (#349)

Skill sweep at 7e4005f0, scratch DB (demo copy, empty user: welcome, account step done). `/accounts`, `/ledger`, fed line and starter hidden, light and dark, 1440, 1024, 375: horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures all 0.

Step 3b: card jar and header badge `bubbly`, both `data-fed`; text "Jar on the counter · Levi's fed"; hidden: no fed row, no Levi; no template logic.

Badge refetch (`starter-changed`): no `HX-Trigger`, no toast, `announced_at` stamped, no duplicate ids. Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/guide/
CHECK-UI: PASS (base 15d663fc; HINT new-component `.rd-guide-fed` = handoff `g-fed`)
ROUTES: /accounts, /ledger [fed, starter hidden] x 1440/1024/375 x light/dark (visual-auditor shots reused)
FINDINGS: none. `.rd-guide-fed` equals `g-fed` (guide.css:60, tokens only); jar is the badge art with the real state; fed line legible both themes; 375 sheet clean; hidden leaves no gap.
SUGGESTIONS:
  - The handoff labels the jar `role="img"`; `aria-hidden` here is fine (the text says it, the header badge is labelled).
VERDICT: PASS
