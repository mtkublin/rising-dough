# ADR-0188: The Issue Number Is the Only Work Id

- **Status**: Proposed (draft; numbered at merge with `just adr-number`)
- **Date**: 2026-12-13
- **Supersedes (in part)**: [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md) §4 (task title `T-<plan><n>`, "T-ids stay the cross-reference key") and §5 (branch `wi/<work>/<T-id>`); [ADR-0150](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) §4 (subjects `type(<ID>...):`)
- **Relates to**: [ADR-0066](0066-orchestrator-mode-skill.md), [ADR-0187](0187-no-stop-goal-runs.md)
- **Tasks**: #703 (T-MT91, parent #679)

## Context

Work starts from a GitHub issue (ADR-0156), but the tooling kept a second, hand-made id: `T-<plan><n>`. The `check_item` subject rule, the `wi/<work>/<ID>` branches, `merge-item`, the run ledger, briefs, metrics and the docs-budget `[growth]` keys all used it, and the task issue form required it in the title.

Two ids for one thing went wrong in the 3.8.0 run. Parallel sessions picked the same next number: T-MT83 named both main's PR #686 and #683, and T-MT85 named both #685 and #698. The 3.8.1 prework then renumbered #683 to T-MT89 and #685 to T-MT88. Two re-lands (T-GS46a, T-GS20a) existed only to satisfy the subject format. GitHub already gives each issue a unique number, so the operator asked (2026-12-13) why the custom ids remain.

## Decision

1. **The issue number is the work id.** One id per item, unique by construction, with no registry and no "next id" to agree on.

   | Where | Form | Example |
   |---|---|---|
   | commit subject | `<type>(#<n>): ...` | `feat(#703): accept issue ids` |
   | merge commit | `merge(#<n>): ...` | `merge(#703): issue-number work ids` |
   | item branch | `wi/<work>/<n>` (no `#` in branch names) | `wi/feat/x/703` |
   | ledger, brief, metrics key | `#<n>` | `just orch item add 703` |
   | docs-budget `[growth]` key | `"#<n>"` (quoted TOML key) | `"#703" = { words = 12, reason = "..." }` |
   | task issue title | an imperative, no id prefix | `Issue numbers replace custom work ids` |

2. **One owner for the forms.** `scripts/orch/ids.py` normalizes input (`703`, `#703`, `T-MT91`), builds the branch segment and checks subjects. `check_item`, `merge-item`, the ledger, brief and watcher load it. No other script parses ids.

3. **`T-` ids stay valid.** Git history, ADRs, issue titles and the ledgers of runs started before this ADR hold `T-XXnn` (and ad-hoc ids such as `MERGEMAIN` or `T-MT98-baselines`; any id that starts with a letter is a legacy id). Every tool accepts both forms: subject `<type>(T-XXnn): ...`, branch `wi/<work>/T-XXnn`, ledger key `T-XXnn`, docs-budget key `T-XXnn`. `check-item --issue <n>` accepts `(#<n>)` subjects next to the T-id, and the ledger finds a T-keyed item by its issue number. History is never rewritten or re-checked: the subject rule reads only the commits of the item branch being checked.

## Consequences

- No id collisions across sessions, and no renumbering in prework. A re-land is a new commit on the same issue, not a new id.
- References in prose use `#<n>`, which GitHub links. A title no longer says which plan an item belongs to: the parent issue and the `plan:<name>` label do.
- A branch name and a subject spell the number differently (`703` and `#703`), because `#` starts a shell comment. `ids.branch_segment` is the one place that maps them.
- Two forms are accepted for as long as T-keyed history and ledgers exist; nothing forces a migration. New work, new issue forms and the docs use the issue number only.

## Migration

- Dual-form acceptance ships first (this change), so a run that started with T-ids (run 381) finishes unchanged.
- Existing titles, branches, docs-budget rows and allowlist owners keep their T-ids; nothing is renamed.
- New issues, briefs and docs use `#<n>` from the merge of this ADR.
