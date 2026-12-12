# Goals-release acceptance: axe findings in the canvas boards

- Date: 2026-12-12 · Status: findings 1-2 fixed, 3 kept as drawn
- Canvas: https://claude.ai/artifact/8Rco6ZmtZy9zgYZ53JAQrg version `1797018415-8412` (artboards: `goal-allocation-edit`, `goal-allocation-edit-error`, `goal-allocate` (account list open), the goal detail boards `goal-*` at 390)

## Problem
Acceptance of the goals-release pages (T-GS00a, #271) ran axe-core 4.10.3 over 31 pages at 1440 and 390, light and dark (124 scans). The pages match the canvas within the parity limits, so the findings below are the canvas markup, carried over unchanged. They are serious or critical (acceptance: 0, or each listed with a decision).

| Rule | Impact | Pages | Cause |
|------|--------|-------|-------|
| `label` | critical | `goals/allocation-edit`, `goals/allocation-edit--error` (all four theme and viewport runs) | The read-only `event` input `#e-kind` is named by `aria-labelledby` on its wrapping `span`, not on the input |
| `scrollable-region-focusable` | serious | `goals/detail--behind`, `--envelope`, `--networth`, `--no-deadline`, `--allocation-deleted`, `--history-menu` at 390 (light and dark) | `.rd-scroll` (held-in table, allocation history) scrolls sideways on the phone and has no `tabindex="0"` |
| `color-contrast` | serious | `goals/allocate` (1440 and 390, dark) | The `rd-muted` unit (`PLN free`) inside the selected account option |

## Proposal
Markup only, no visible change except a focus ring on the scroll regions:

1. `#e-kind`: put `aria-labelledby="e-kind-l"` on the input (drop it from the span).
2. `.rd-scroll` regions: `tabindex="0"`, `role="region"` and an `aria-label` (`held in accounts`, `allocation history`).
3. Selected option unit text: use a token that reaches 4.5:1 on the selected option background in dark (the same token the unselected option text already clears), or lighten the selected background.

The package fix follows the canvas fix; until then the pages keep parity with the canvas.

## Decision
Findings 1 and 2 are fixed in the package by T-GS35 (attribute only, parity unchanged). Finding 3 (`color-contrast`, dark `rd-muted` unit in the selected option of `goals/allocate`) stays as drawn: the package keeps parity with the canvas, and the app must meet AA when it implements the dialog. The canvas fix follows in a later designer round.
