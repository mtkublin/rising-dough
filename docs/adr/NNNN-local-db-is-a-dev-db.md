# ADR-NNNN: The Local `data/budget.sqlite` Is a Dev DB; Prod Data on the Instance Stays Untouchable

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-13
- **Supersedes**: the local-file parts of [ADR-0099](0099-release-and-environment-policy.md) §1d ("the CLAUDE.md prod-DB rule still applies") and the CLAUDE.md rule "`data/budget.sqlite` = prod. Hands off."
- **Amends**: [ADR-0187](0187-no-stop-goal-runs.md) §1 (the precedence rule's data exception)
- **Relates to**: [ADR-0034](0034-v3-sqlite-replication-litestream.md) (Litestream to the bucket), [ADR-0111](0111-terraform-declared-host-state.md) (releases converge the host), [ADR-0130](0130-prevention-regime-and-full-architectural-compliance.md) (G10)
- **Task**: T-MT94 #719

## Context

Until v3 the only real data was the operator's laptop file `data/budget.sqlite`, so CLAUDE.md made it "prod, hands off": no agent writes, migrations, resets or seeds without an in-session go. The prod instance went live in v3. The laptop file was copied there once (ADR-0099 §1d, `prod-db-seed` runbook). Since then the canonical data is `/data/budget.db` on the prod VM, replicated continuously to the bucket by Litestream (ADR-0034).

The rule kept protecting the wrong file. On 2026-12-13 an agent ran `python -m budget_planner.db.migrate --help`; the module ignores its arguments and migrated the local file from 0015 to 0022. The operator decided to keep it migrated: the local file is a dev DB now, and the rule should guard the prod instance instead.

## Decision

1. **Prod data is the instance DB and its bucket backups.** `/data/budget.db` on the prod VM and the Litestream generations in the prod bucket change only through the release pipeline (GitHub Actions from `main`, ADR-0099, ADR-0111) and the logged runbooks (break-glass, restore, rollback, demo-user seed), each with the operator go its runbook names. No agent connects to, copies, restores, queries or edits them any other way. This is the data exception of the no-stop precedence rule (ADR-0187 §1) and of every agent and skill prompt.
2. **`data/budget.sqlite` is the local dev DB.** It stays the default of `just dev`, `just migrate`, `just seed` and `just db-reset`, and agents may migrate, reset or seed it without asking. It may still hold a copy of real data from before the seed, so it is never committed, copied off the laptop, or quoted in issues, PRs or artifacts.
3. **Experiments still default to scratch DBs.** Repros, audits and design rounds run on `--db=<scratch>` or a copy of `data/demo.sqlite`, so a dev-DB reset never loses someone's work.
4. **G10 stays.** Tests never name a real DB file: the autouse tripwire still refuses `<repo>/data/budget.sqlite` and the allowlist ratchet is unchanged; only its wording moves from "production" to "the local dev DB".
5. **History stays as written.** Frozen ADRs and dated requirement lines (§8, §9) that call the local file prod are not rewritten; this ADR is the pointer. The `prod-db-seed` runbook and recipe are kept as a record of a finished one-time step.

## Consequences

- Agents stop asking before routine local DB work; the operator is asked only about the prod instance.
- A destructive local command loses only dev data; the real data lives on the instance and in the bucket.
- The laptop copy's personal data is still covered by the data inventory (U13) until the operator deletes it.

## Alternatives

- **Keep the old rule.** Rejected: it guards a file that is no longer canonical, and it costs a confirmation on every local migration.
- **Delete `data/budget.sqlite` and make `--db` mandatory.** Rejected for now: the default dev DB is convenient, and the file is the operator's to delete.
