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
CHECK-UI: PASS (base fix/post-341)
ROUTES: /plan/rules[with rules], /plan/rules[empty], /ledger[actual, reference aside] x 1440/1024/375 x light/dark (18 captures; horizontalScroll false, overflowingElements 0, duplicateIds 0, consoleErrors 0, requestFailures 0 on all; 0 disclosures in #rules-results; one link "ended and deleted rules →", href /ledger/recently-deleted#deleted-rules, in both states)
FINDINGS:
  - RETURN base-ui /plan/rules[with rules, empty] @ 1440/1024/375 light+dark: the link is asked to be styled like the Ledger > Actual "recently deleted →" aside, but it renders at 13px (--font-size-body) while the reference renders at 12px (--font-size-data): .rd-pagination__aside sets only the colour and takes its size from .rd-pagination, which the new .rd-rules__ended wrapper does not reproduce. No reason stated. Fix: font-size: var(--font-size-data) on .rd-rules__ended (/private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir/shots/rules_1440_light_link.png vs /private/tmp/claude-501/-Users-mikolajkublin-workspace-budget-budget-planner/b56d9e42-3896-4b91-bd54-a8fbb0379ba1/scratchpad/uir/shots/ledger_1440_light_link.png; src/budget_planner/web/static/rd/css/pages/plan.css:619, fragments/plan/rules-results.html:18)
SUGGESTIONS:
  - Placement: the Ledger aside sits right-aligned in a bar with a rule above (space-6 + space-4 padding); the rules link is left-aligned 16px under the table with no rule. Left is fine without a pager; a right-aligned link above a rule would match the Ledger more closely if the operator wants it identical.
  - .rd-pagination__aside is a pagination element used outside its block; a shared "aside link" class (or the same nav wrapper) would keep the two in sync.
  - Touch target at 375 is 17px tall (the Ledger aside is 20px); the same as the base, but padding-block on the link would help thumbs.
  - Wording "ended and deleted rules →" is clear and matches the lower-case arrow tone of the Ledger aside; keep it.
  - Empty state CTA "[ new entry ]" on the rules empty state (shared recurring-empty fragment) is pre-existing; "+ new rule" would fit this tab (separate item, as the record notes).
VERDICT: RETURN
