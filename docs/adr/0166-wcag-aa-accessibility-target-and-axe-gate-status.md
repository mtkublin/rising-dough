# ADR-0166: WCAG 2.1 AA as the Accessibility Target: Which Axe Gate Setting Holds

- **Status**: Proposed
- **Date**: 2026-12-03
- **Relates to**: [ADR-0027](0027-frontend-toolchain-hardening.md), `docs/requirements.md` §10.2

Retrospective with an open conflict; the operator decides.

## Context

- `docs/requirements.md:561` states: WCAG 2.1 AA, axe 0 serious or critical on every page at 375 and 1440, in both themes, 44 px touch targets, reduced motion.
- `docs/requirements.md:266` repeats WCAG 2.1 AA for the redesign.
- The ADR-0027 amendment of 2026-11-23 made the axe sweep advisory.
- `tests/e2e/test_axe_sweep.py:33` skips unless `A11Y_SWEEP=1` (`a11y-perf.yml`). It scans at 1440 only and fails on serious and critical impact when run.

## Decision

The target is WCAG 2.1 AA. The enforcement is in conflict:

- **What the code does:** advisory, 1440 only, opt-in run, not a required check.
- **What the requirement says:** blocking, 375 and 1440, both themes.

Options:

1. **Make the requirement true.** Extend the sweep to 375 and both themes, run it in the e2e workflow and make it required. Cost: more CI time and triage of existing violations (the first run found `color-contrast` and `link-in-text-block`).
2. **Make the docs true.** Amend the requirement to the advisory 1440 sweep and keep AA as the design target checked by review and the visual audit.

Until the operator chooses, the code behaviour (advisory) is what holds.

## Consequences

- Option 1 raises quality and CI cost; option 2 keeps cost but weakens the stated guarantee.
- Either way, one of the two documents changes.

## Alternatives Considered

- **Leave both unreconciled.** Rejected: two sources of truth disagree.
