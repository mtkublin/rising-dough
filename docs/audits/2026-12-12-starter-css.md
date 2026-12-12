# Visual audit: starter CSS and Levi art (T-GS17a, #296)

Re-audit at dbd7bd52 (after the motion fix), skill frontend-visual-audit, scratch copy of demo.sqlite, route `/dev/components`.

| Viewport | Light | Dark |
|----------|-------|------|
| 1440, 1024, 375 | pass | pass |

Each cell: horizontalScroll=0, overflowingElements=0, duplicateIds=0, consoleErrors=0, requestFailures=0, 10 `.rd-starter` elements.

| Motion check | no-preference | reduce (1440, both themes) |
|--------------|---------------|----------------------------|
| `--n` set on 114 sleep-bubble and trail cells | 114 of 114, animated | 114 of 114, none animated |
| Idle loops (fringe, erode, blink, sheen) | 40, 39, 3, 38 elements animate | 0 |
| Running animations | 251 | 0 |

- Step 3b: no arithmetic, `float` or `set` in the starter partials or section; no form and no `hx-*` on the page, so no swap targets or saves to force.
- Screenshots checked: 5 cards and 5 badges in both themes, no clipping at 375; sleepy, bubbly and overflowing badges now carry their card palettes; rest of the page unchanged.
- Package (`docs/design/goals-starter/`) draws only the rising state; it matches. Accepted: derived badges (#605), `rd-starter__*` names.

Findings: none.

## UI review
LAYERS design-system=on: base-ui=on handoff=docs/design/goals-starter/components.html
CHECK-UI: PASS
ROUTES: /dev/components[5 cards, 5 badges, idle motion, reduced motion] x 1440/1024/375 x light/dark, at 261125af
FINDINGS:
  - Closed: the RETURN for the `--n` rules (starter-motion.css). Every trail and sleep-bubble cell animates; none do with reduced motion.
  - Closed: the ESCALATE for badges copied from rising. The orchestrator accepted them as placeholders under the no-stop rule; #605 stays open for the operator.
SUGGESTIONS:
  - At 30 px, bubbly and rising badges barely differ; give the #605 round a state cue beyond palette.
VERDICT: PASS
