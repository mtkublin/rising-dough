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
LAYERS design-system=on: base-ui=on handoff=none
CHECK-UI: PASS
ROUTES: /plan/rules[with rules, ended-rules disclosure closed and open], /plan/rules[empty] x 1440/1024/375 x light/dark; base ref main captured at 1440/375 light/dark for comparison
FINDINGS:
  - none. The note is gone (0 `.rd-rules__note`, text absent) in all 12 captures; no horizontal scroll, overflow, duplicate ids, console errors or failed requests. The table now ends on the "ended rules" disclosure with the panel's own 40px bottom padding, the same gap as /ledger's panel (measured), so the bottom spacing reads as intended at every width and theme; the opened disclosure keeps the same 40px. Empty state unchanged (the note was gated on rules.groups). Deletion only: no new token, component or template; nothing to route to /designer.
SUGGESTIONS:
  - The empty state's CTA reads "[ new entry ]" while the toolbar offers "+ new rule"; a "new rule" CTA would match the surface (pre-existing, outside this change).
  - Screenshots: scratchpad uir50/shots/ (rules-<theme>-<w>.png, empty-<theme>-<w>.png, base-<theme>-<w>.png, rules-light-1440-ended-open-vp.png).
VERDICT: PASS
