# ADR-0176: The Payday Period Boundary Is the Planned Anchor Date, Resolved in One Place

- **Status**: Accepted
- **Date**: 2026-12-07
- **Supersedes**: the window rule of [ADR-0041](historical/0041-budget-period-anchor-window.md) ("only money that has actually landed resets the window") and the payday-only exception of [ADR-0138](historical/0138-half-open-budget-period-window.md) §4
- **Related**: ADR-0138 (half-open `[start, end)` window, unchanged), ADR-0064, ADR-0087
- **Task**: T-MT11 (issue #402; this ADR is the docs-first item T-MT11a)

## Context

On prod on 2026-12-07 (the payday of the income-anchor category) the salary occurrence was due today and not yet promoted. Three resolvers answered "which period is it?" differently:

- `services/budget.fiscal_month_for` started the period at the last **landed** anchor transaction, so it was still November.
- `services/budget._resolve_period_start` treated an anchor **due today** as the new period start, so the budget summary showed an empty new period with the full budget left.
- `services/budget._resolve_anchor` called `income.next_anchor_date(after=today, next_only=True)`, which looks only at each rule's single `next_due` and strictly after today. The pending occurrence of today dropped out and another anchor-category rule (profit share, 2027-03-07) won: Today showed 90 days to next income instead of 31, and the forecast's first row summed about three months of expenses (~60k PLN against a normal ~17k) that the calendar-month rows then counted again.

ADR-0138 §4 patched this for the payday only ("payday opens the new period, promoted or not"). ADR-0041 still says only landed money moves the window. The two rules contradict each other on every day between the planned payday and the day the salary lands, and neither says what an early salary does.

## Decision

1. **Boundary of one anchor occurrence.** Each occurrence of an anchor-category rule contributes at most one period boundary:
   - promoted: `min(planned date, landed date)` (early salary: planned 11-07, landed 11-06, boundary 11-06; late salary: boundary stays the planned date);
   - pending or overdue (not promoted): the planned date;
   - skipped: **no boundary** (provisional, see Consequences).

   A landed anchor-category transaction with no rule occurrence (a one-off income) is a boundary at its own date.
2. **Period window.** `start` = the latest boundary `<= today`, else the first of the month. `end` = the first boundary strictly after `start`, else `clamp_day(start + 1 month)`. The window stays half-open `[start, end)` (ADR-0138 §1). **The period resets on the planned payday whether or not the salary has landed, and stays reset until it lands.** Nothing falls back to the previous period because a salary is late.
3. **One resolver.** `services/budget.current_period(conn, user_id, today) -> PeriodWindow` is the only place that answers "which period is it". The pure date maths (boundary choice, `start`, `end`, `clamp_day`) stays in `domain/periods.py`. `fiscal_month_for`, `_resolve_period_start` and `_resolve_anchor` are rebuilt on it; the Today hero, Plan budget, the forecast first row and `days_until_next_income` read its result.
4. **Anchor occurrences are the full expansion.** Boundaries come from every occurrence of every active anchor-category rule (overrides applied, skipped dropped) plus planned anchor rows and landed anchor transactions. No anchor path uses a single `next_due` or `next_only`: `income.next_anchor_date(after=D)` with `next_due == D` unpromoted returns the next occurrence, never `None` and never another rule's far-future `next_due`. The Today upcoming list may keep `next_only` for display only.
5. **Registered owner.** "Fiscal / paycheck period" is registered in `tests/architecture/canonical_modules.toml` with `current_period` as owner, so a second resolver fails the canonical-module guard.

## Consequences

- **Late salary.** Planned for D, still pending at D+3: the period still starts D, and spent and left-per-day are for `[D, next)`. When it lands at D+3 the start stays D (boundary `min(D, D+3)`).
- **Early salary.** Planned D, promoted with operation date D-1: the period starts D-1, from D-1 on.
- **Skipped payday (provisional).** A skipped occurrence is no boundary, so the previous period continues to the next unskipped payday and committed and left-per-day are computed over that longer window. The operator may revisit whether a skip should still reset the period; the rule lives in one place in the resolver (a one-line change).
- The closed period contributes nothing to the forecast (its planned budget is 0) and each expense occurrence counts in exactly one row; the forecast first row's committed window is capped at its own period end. Pay-period forecast rows are T-MT14.
- ADR-0041 and ADR-0138 stay frozen; only their status lines change. ADR-0138's half-open window, no-anchor fallback and `domain/periods.py` ownership stand.
- Requirements: F4.6a is amended with the rule above; the "last landed anchor" wording in F4.6, F5.2 and F5.5 follows in T-MT11 / T-MT14.

## Alternatives considered

- **Keep ADR-0041 (landed money only) and fix just the payday.** Rejected: every day between planned payday and landing keeps the previous period, with days-left 1 or negative and a stale budget.
- **Reset only when the salary lands.** Same defect, and an early salary would still start late.
- **A skipped payday still resets.** Plausible; deferred as an operator choice, kept as a one-line change.
