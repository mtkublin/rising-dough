# Frontend audit: Plan > Rules ended-rules link (T-MT52, issue #548)

Date 2026-12-09. Branch wi/fix/post-341/T-MT52. Skill: frontend-visual-audit (Playwright Chromium against uvicorn on scratch copies of a migrated demo DB, never data/budget.sqlite). Screenshots and script in the session scratchpad `mt52/`.

## Routes and states

/plan/rules at 1440 / 1024 / 375, light and dark, with rules (27 live) and empty (no rules): 12 captures.

## Diagnostics

| Route | Viewports x themes | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /plan/rules (with rules) | 6 | false x 6 | 0 | 0 | 0 | 0 |
| /plan/rules (empty) | 6 | false x 6 | 0 | 0 | 0 | 0 |

## Behaviour

- The "ended rules" disclosure is gone (0 `details.rd-disclosure` on the page, 12 of 12 captures).
- Exactly one link "ended and deleted rules →" with href `/ledger/recently-deleted#deleted-rules`, below the table (16 px below it via `.rd-rules__ended`, `--space-4`) and below the empty state; uses `rd-link rd-pagination__aside`, the Ledger > Actual aside classes; ink colour in light (rgb 18,16,16) and dark (rgb 237,237,230).
- Not changed: the empty-state CTA "[ new entry ]" lives in the shared `fragments/states/recurring-empty.html` (also the Ledger upcoming empty state, pinned by an e2e test); left for a separate item.

## Step 3b

No arithmetic, float or new swap target; the link is static text inside the existing `#rules-results` region. No rendered number changed.

## Findings

No blocking finding.

## UI review
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS (base fix/post-341, sha c6d00607)
ROUTES: /plan/rules[with rules], /plan/rules[empty], /ledger[actual, reference aside] x 1440/1024/375 x light/dark (18 captures at c6d00607; horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0 on all; 0 disclosures in #rules-results; one link "ended and deleted rules →", href /ledger/recently-deleted#deleted-rules, in both states)
FINDINGS:
  - Closed: the earlier RETURN (link at 13px vs the Ledger aside at 12px) is fixed in c6d00607; the link now computes 12px (--font-size-data), ink colour in light (18,16,16) and dark (237,237,230), as the reference (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir/shots2/rules_1440_light_link.png vs /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir/shots2/ledger_1440_light_link.png).
  - No open RETURN or ESCALATE. Keyboard: the link is reached by Tab in both states with the 2px focus outline; at 375 scrolled to the end it sits above the fixed bottom nav and is the hit target (elementFromPoint).
SUGGESTIONS:
  - Tap height: padding-block sits on the p.rd-rules__ended wrapper, so the link's own box is still 16px tall at 375 (the Ledger aside is 20px). Moving the padding onto the link (or inline-block on it) would enlarge the tap target.
  - Shell (pre-existing, app-wide): on /plan/rules[empty] @ 375, focusing the link by keyboard scrolls it to y 785-801, behind the fixed bottom nav (top 740); no scroll-padding-bottom exists in rd/css. Separate shell item: scroll-padding-block-end equal to the bottom nav height (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir/shots2/empty_375_dark_focus.png).
  - Placement: the Ledger aside sits right-aligned in a bar with a rule above; the rules link is left-aligned under the table. Left is fine without a pager.
  - .rd-pagination__aside is a pagination element used outside its block; a shared aside-link class would keep both in sync.
  - Wording "ended and deleted rules →" is clear and matches the Ledger aside tone; keep it.
  - The rules empty state CTA "[ new entry ]" (shared recurring-empty fragment) is pre-existing; "+ new rule" would fit this tab (separate item).
VERDICT: PASS
