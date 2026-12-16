# Visual audit: Levi in the guide card (#349)

Skill sweep at 7e4005f0, scratch DB (demo copy, empty user: welcome, account step done). `/accounts`, `/ledger`, fed line and starter hidden, light and dark, 1440, 1024, 375: horizontalScroll, overflowingElements, duplicateIds, consoleErrors, requestFailures all 0.

Step 3b: card jar and header badge `bubbly`, both `data-fed`; text "Jar on the counter · Levi's fed"; hidden: no fed row, no Levi; no template logic.

Finding: first page load leaves `announced_at` unstamped (stamped on badge refetch only).

## UI review
