# ADR-0001: Record Architecture Decisions

- **Status**: Accepted
- **Date**: 2026-10-23

## Context

We need a lightweight way to capture meaningful architecture / product decisions so that future agents and contributors can pick up the project without re-deriving tradeoffs from scratch.

## Decision

Use Architecture Decision Records (ADRs) stored under `docs/adr/`, numbered sequentially, in Markdown. Each ADR has: Status, Date, Context, Decision, Consequences, Alternatives Considered.

An ADR is required when a decision has a meaningful tradeoff or constraints future work. Trivial choices (variable names, filenames) are not ADRs.

## Consequences

- Every meaningful decision is discoverable in one place.
- PRs that change a decision must update or supersede the relevant ADR.
- Agents handed a task can read the related ADR(s) linked from `docs/tasks.md`.

## Alternatives Considered

- No ADRs — rejected; context evaporates on handoffs.
- Confluence/Notion — rejected; local repo must be self-sufficient.

## Amendment 2026-12-03 (ADR-NNNN)

Takes effect as T-DD11 lands. An ADR is written only for structure, stack, cross-cutting policy, infra or security model, or development process, and only when the choice is costly to reverse or supersedes an ADR. Product rules go to `docs/requirements.md` with a one-line rationale; config choices go to a comment at the config plus the commit message. Draft ADRs are named `NNNN-<slug>.md` and numbered at merge. Supersede-not-delete still holds: folded ADRs move to `adr/historical/`.
