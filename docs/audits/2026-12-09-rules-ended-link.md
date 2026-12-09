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
