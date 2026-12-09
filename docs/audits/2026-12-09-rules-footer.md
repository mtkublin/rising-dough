# Frontend audit: Plan > Rules sort footer note removed (T-MT50, issue #546)

Date 2026-12-09. Branch wi/fix/post-341/T-MT50. Skill: frontend-visual-audit (Playwright Chromium against uvicorn on a scratch copy of data/demo.sqlite, migrated, never data/budget.sqlite). Screenshots and script in the session scratchpad `mt50/` (`<light|dark>-<1440|1024|375>.png`, `audit.py`).

## Routes and states

/plan/rules at 1440 / 1024 / 375, light and dark (6 captures), 34 rules in the demo copy, "ended rules" disclosure present.

## Diagnostics

| Route | Viewports x themes | horizontalScroll | overflowingElements | duplicateIds | consoleErrors | requestFailures |
|---|---|---|---|---|---|---|
| /plan/rules | 6 | false x 6 | 0 | 0 | 0 | 0 |

## Behaviour

- The footer line "sorted by day of month inside each cadence . rows don't move when a payment is promoted" is gone: page text contains neither "rows don" nor "each cadence", and `.rd-rules__note` matches 0 elements, in all 6 captures.
- The `.rd-rules__note` rule is removed from plan.css (no other user); the bundle is rebuilt with `just css`.
- The ended-rules disclosure and the rule groups render as before.

## Step 3b

Template change is a deletion only; no arithmetic, float or new swap target. No HTMX contract touched. Rendered numbers unchanged (no figure in the removed note).

## Findings

No blocking finding.

## UI review
LAYERS design-system=on: base-ui=on handoff=none (deletion of one muted line)
