# ADR triage B: ADRs 0078..0154 (T-DD11, proposal)

PROPOSAL for operator approval; no ADR has been moved or edited. Rule (T-DD11): an ADR is warranted only for structure, stack, cross-cutting policy, infra or security model, or development process.

Counts (79 rows, one per file; `ls docs/adr | awk -F- '$1>=78 && $1<=154' | wc -l` = 79; per class from this table: `rg -c '^\| 0.*\| KEEP \|' docs/plans/docs-diet/adr-triage-b.md`, same for each class): KEEP 36, REQ 14, CONFIG 12, REF 13, HIST 4.

Classes: KEEP = decision still in force. REQ = product rule, goes to `docs/requirements.md`. CONFIG = ops/config choice, goes to a comment at the config. REF = living policy, current rules go to `docs/reference/<name>.md`, the ADR is frozen. HIST = superseded, one-off or outdated, goes to `adr/historical/`. REQ, CONFIG and REF rows move to `adr/historical/` too once their rules are copied out (nothing deleted).

Notes: (1) Stale statuses seen: 0147, 0148, 0151 say "implementation pending" though the redesign is released; 0127 text still says proposed in one line. (2) 0079..0083 are Proposed (v4 encryption), kept as design of record because requirements §7 depends on them; operator may prefer to park them as HIST until v4 is scheduled. (3) Gaps ADRs named in T-DD11 (observability, testing strategy) could absorb 0119/0146 and 0131/0152. (4) Targets name requirements sections as of this commit; the exact § is confirmed at extraction.

## Duplicate numbers

- 0105: keep `0105-committed-includes-all-overdue-items` (4 inbound files; `src/budget_planner/services/budget.py`, `budget_batch.py`, `recurring.py`, `forecast_events.py` cite "ADR-0105" meaning it). Renumber `0105-ci-principals-in-durability-bucket-policies` (2 inbound files).
- 0121: keep `0121-drill-gate-skip-for-non-deploy-prs` (cited by slug in `docs/adr/0099` (status), `docs/adr/0149`, `docs/adr/0154`, `docs/adr/README.md`, `docs/plans/quality-audit/tracks/G-drift.md`; CLAUDE.md cites it only as "ADR-0121", which the number keeps valid). Renumber `0121-path-filtered-workflows-are-not-required-checks` (cited by slug in `docs/adr/0099` (status), `docs/adr/0132`, `docs/adr/README.md`, `docs/plans/ci-speed/README.md`, `docs/plans/v3/runbooks/github-settings.md`, `docs/plans/quality-audit/tracks/G-drift.md`: needs a link rewrite). Verified: `rg -l '0121-path-filtered' docs CLAUDE.md`, `rg -l '0121-drill-gate' docs CLAUDE.md` (this file excluded as the self-reference).
- Both renumbers use the next free numbers at merge (T-DD11 numbering step).

## Table

| ADR | title | class | target / replaced-by | evidence or one-line reason |
|---|---|---|---|---|
| 0078 | v3 data-protection quick wins | KEEP | - | Security model: copy bounds, age-encrypted backups; cited by requirements §6.11 |
| 0079 | v4 threat model | KEEP | - | Security model; Proposed, v4 not built (requirements §7); design of record |
| 0080 | v4 envelope encryption key hierarchy | KEEP | - | Security model; Proposed, not implemented (no key hierarchy in src/) |
| 0081 | v4 field-level encryption scope | KEEP | - | Security model; Proposed, not implemented |
| 0082 | v4 account lifecycle under encryption | KEEP | - | Security model; Proposed, not implemented |
| 0083 | v4 right to be forgotten, retention | KEEP | - | Security model; Proposed, not implemented (requirements §7.4 points here) |
| 0084 | v3 compute zone pl-waw-2, Ubuntu noble slug | CONFIG | terraform/ zone and image variables (comment at the variable) | Provider zone and image slug choice, no architecture |
| 0085 | Budget Left counts only budgeted commitments | REQ | requirements §2.4: "Left counts only commitments in budgeted categories" | Behaviour rule |
| 0086 | Formula sources honour overrides in chains | REQ | requirements §2.3: "a formula source follows per-occurrence overrides through a chain" | Behaviour rule (1 amendment) |
| 0087 | Forecast honours recurring next_due | REQ | requirements §2.5: "forecast does not re-project promoted occurrences; it starts at next_due" | Behaviour rule |
| 0088 | DNS zone not owned by env state | KEEP | - | Infra ownership boundary between Terraform states |
| 0089 | Accounts tab planned net per account | REQ | requirements §2.2: "accounts tab shows planned net and projected end-of-period balance" | UI/behaviour rule |
| 0090 | Terraform >= 1.10, CI pin 1.17.1 | CONFIG | terraform/ `required_version` and the pinned version in .github/workflows/terraform.yml (comment) | Version pin |
| 0091 | Bucket policy allow-list, per-env isolation | KEEP | - | Security model; shared-project assumption superseded by 0092 (its status says so) |
| 0092 | Drill in its own Scaleway project | KEEP | - | Infra and security boundary; 2 amendments |
| 0093 | CI Terraform inputs via TF_VAR_ secrets, no tfvars in git | KEEP | - | Cross-cutting secrets policy |
| 0094 | SSH only over Tailscale, port 22 closed | REF | reference/prod-access.md | 5 amendments; living access policy |
| 0095 | Budget committed converts to base currency | REQ | requirements §2.7: "committed is converted to base_currency via the FX owner" | Behaviour rule |
| 0096 | Terraform state bootstrap stack | KEEP | - | Infra structure; cited by CLAUDE.md |
| 0097 | Per-batch CI, fast pre-commit pytest | REF | reference/local-gate-and-ci.md | 3 amendments, further amended by 0108 and 0120 |
| 0098 | Keep rendered user-data secrets out of plan output | CONFIG | terraform/ `sensitive` on the user-data resource (comment) | One resource-level choice |
| 0099 | Release and environment policy | REF | reference/release-and-environments.md | 12 amendments; cited by CLAUDE.md |
| 0100 | Least-privilege CI credentials per env | KEEP | - | Security model; 2 amendments; cited by CLAUDE.md |
| 0101 | Drill environment tailnet-only, apply human-gated | KEEP | - | Security model; 2 amendments |
| 0102 | Debian 13 trixie base image | CONFIG | Dockerfile `FROM` (comment) | Base image choice |
| 0103 | Image scan ignores unfixed OS CVEs | CONFIG | .github/workflows/security.yml trivy `ignore-unfixed` (comment); Dockerfile upgrade step | Scanner setting |
| 0104 | Env-stack IAM in local bootstrap, no IAMManager for CI | KEEP | - | Security/infra model |
| 0105-ci-principals | CI identities in durability bucket policies | KEEP | - | Security model. RENUMBER this one (2 inbound files vs 4 for 0105-committed; src/services/budget*.py cite ADR-0105 meaning committed) |
| 0105-committed | Committed includes every overdue item | REQ | requirements §2.4: "committed includes every overdue unpromoted item" | Behaviour rule; keeps number 0105 (src/services/budget.py, budget_batch.py, recurring.py, forecast_events.py cite it) |
| 0106 | UI behaviour test harness | REF | reference/ui-testing-and-visual-regression.md | 4 amendments; cited by 0147 and 0154 |
| 0107 | Sourdough redesign from the designer handoff | KEEP | - | CSS stack (no Tailwind §4) and tokens (§5) cited by CLAUDE.md; status says UI accepted 2026-11-27 |
| 0108 | Faster CI, parallel tests, change-based loop | REF | reference/local-gate-and-ci.md | Amended by 0120 §4; one gate doc |
| 0109 | Prod releases from GitHub releases on main | REF | reference/release-and-environments.md | Release mechanism, same living doc as 0099 |
| 0110 | One prod approval per release | REF | reference/release-and-environments.md | Same living doc as 0099 |
| 0111 | Terraform-declared host state, host agent | KEEP | - | Infra structure; cited by CLAUDE.md |
| 0112 | Prod-gated cleanup of plaintext Litestream objects | HIST | - | One-off operation; mechanics live in .github/workflows/litestream-plaintext-cleanup.yml |
| 0113 | CSP-compatible frontend | KEEP | - | Security model, cross-cutting (no inline script) |
| 0114 | Litestream replicate identity, one forced generation | CONFIG | comment at the litestream replicate config (the identities rule) + entrypoint script header (`terraform/cloud-init/compose/litestream-entrypoint.sh`) | ADR-0114 Decision 1-2 (Decision 1 adds `identities` to the replicate config; Decision 2 is the one-off forced generation) |
| 0115 | Drill VM exclusive, drill lock | KEEP | - | Infra process rule; CLAUDE.md "drill concurrency group" |
| 0116 | Drill tailnet name unique per run | CONFIG | .github/workflows/drill.yml (comment where the name is built) | Workflow detail, 1 amendment |
| 0117 | One source for shared workflow logic | KEEP | - | Development-process policy (DRY workflows) |
| 0118 | VM root volume local SSD | CONFIG | terraform/ root volume type (comment) | Resource choice; "implemented, was Proposed" |
| 0119 | Replication freshness health path | CONFIG | health route docstring in src/ plus a requirements §6.6 line | Ops endpoint; could fold into the planned observability ADR (T-DD11 gaps) |
| 0120 | Pre-commit is the local gate | REF | reference/local-gate-and-ci.md | 6 amendments; cited by CLAUDE.md |
| 0121-drill-gate-skip | Drill-gate skip for non-deploy PRs | KEEP | - | Amends 0099; gate policy (rule also copied into reference/release-and-environments.md). Keeps number 0121 (cited by slug in 0149, 0154, 0099; CLAUDE.md cites "ADR-0121") |
| 0121-path-filtered | Path-filtered workflows are not required checks | KEEP | - | CI merge-gate policy. RENUMBER this one (cited by 0099 status and 0132; renumber needs a link rewrite) |
| 0122 | Domain audit rows record owner and actor | KEEP | - | Cross-cutting audit policy |
| 0123 | Frontend server-rendered, no SPA | KEEP | - | Stack; cited by CLAUDE.md |
| 0124 | Savings goals envelopes and net-worth goals | REQ | requirements §12.1 | Product rules; §12.1 already cites it |
| 0125 | Sourdough starter rules | REQ | requirements §12.2 | Product rules, 1 amendment |
| 0126 | Gamification design handoff | HIST | replaced by 0129 (its status says amended) | Handoff delivered; evidence docs/design/rising-dough-goals-starter exists |
| 0127 | Safe prod VM replacement | KEEP | - | Infra safety policy; implemented |
| 0128 | Starter tuning from simulation | REQ | requirements §12.2 (the tuned constants) | Product constants, 1 amendment |
| 0129 | Goals/starter handoff vendored standalone | HIST | - | Delivery record; vendored at docs/design/rising-dough-goals-starter |
| 0130 | Prevention regime and full architectural compliance | REF | reference/guards.md | 15 amendments; cited by CLAUDE.md |
| 0131 | Mutation testing policy | KEEP | - | Testing policy (feeds the planned testing-strategy ADR) |
| 0132 | CI environments split by data sensitivity | KEEP | - | Security model; 3 amendments |
| 0133 | Proxy-set client identity, bounded audit text | KEEP | - | Security model |
| 0134 | Redesign scope decisions from designer change request | REQ | requirements §10.1 and §10.4 (per decision) | Meeting record (T-DD11 spec); copy rules out, then historical. Amended by 0148 |
| 0135 | Per-drill age key pair in Terraform | CONFIG | terraform/ drill stack (comment on the key resource) | Resource choice (T-Q277) |
| 0136 | Soft-deleted accounts excluded from balances | REQ | requirements §2.2: "soft-deleted accounts are excluded from balances, stats and converters" | Behaviour rule, 4 amendments |
| 0137 | BEGIN IMMEDIATE, guard reads inside transaction | KEEP | - | Cross-cutting data-access policy |
| 0138 | Half-open budget period window | REQ | requirements §3.7: "period is [start, end), owned by domain/periods.py" | Behaviour rule; canonical-module row stays in CLAUDE.md |
| 0139 | Canonical FX converter, cache-only | KEEP | - | Cross-cutting structure; CLAUDE.md row |
| 0140 | One clock, today dependency, rounding module | KEEP | - | Cross-cutting structure; CLAUDE.md row |
| 0141 | One amount parser, bounded request parameters | KEEP | - | Cross-cutting policy; requirements §3.10 mirrors it |
| 0142 | CRUD service entry points, routers never import repositories | KEEP | - | Structure |
| 0143 | One HTMX event and toast contract | KEEP | - | Cross-cutting UI transport contract; CLAUDE.md row |
| 0144 | Pure-ASGI middleware, framework class allowlist | KEEP | - | Structure |
| 0145 | NBP Table A FX source, in-app daily task | REQ | requirements §2.7: "FX source is NBP Table A, refreshed daily in-app" | Product/ops rule, 2 amendments |
| 0146 | FX freshness health path | CONFIG | health route docstring in src/ plus a requirements §6.6 line | Ops endpoint; same as 0119 |
| 0147 | Handoff parity, CI-rendered references, data overlay | REF | reference/ui-testing-and-visual-regression.md | Status stale ("implementation pending"); superseded in part by 0154; only render tool and cluster cap remain |
| 0148 | Redesign backend preconditions released first | HIST | - | One-off release ordering; status stale ("implementation pending, T-UR29..35"); redesign is released (tests/ui_map and src/budget_planner/web/static/rd exist) |
| 0149 | Drill gate upgrades from the prod version | REF | reference/release-and-environments.md | Drill-gate mechanism, living with 0099 |
| 0150 | Orchestrator v2: role agents, executable DoD, wave testing | REF | reference/orchestration.md | 4 amendments; cited by CLAUDE.md |
| 0151 | Designer follow-up answers 2026-11-23 | REQ | requirements §10.1 and §12 (per answer) | Meeting record (T-DD11 spec); status stale ("implementation pending, T-UR36"); copy rules out, then historical |
| 0152 | Contract tests pin behaviour, not dialog transport | KEEP | - | Testing policy (feeds the planned testing-strategy ADR) |
| 0153 | Pillow dev-only dependency for visual decode | CONFIG | pyproject.toml dev group (comment) | Dependency choice |
| 0154 | Accepted UI screenshots replace the handoff references | REF | reference/ui-testing-and-visual-regression.md | Current visual baseline rule; replaces 0147 §1 |

## REF documents and the rules they would hold

### reference/prod-access.md (ADR-0094; relates 0101)

- Port 22 is closed to the internet in prod; operator SSH only over Tailscale.
- Tailscale OAuth client owns `tag:automation`, which owns the minted tags.
- Break-glass is drill-only (`break_glass_ssh_cidrs`); prod forbids it by validation.
- Drill gets a serial-console password for `operator`; `docker` group is created before `users`.
- Boot log is uploaded for diagnosis (T-D86).

### reference/local-gate-and-ci.md (ADR-0097, 0108, 0120)

- Pre-commit is the local gate; the full suite with the 90% coverage gate runs only in PR CI.
- CI also runs `pre-commit run --all-files` with `SKIP=pytest-fast` (0130 amendment).
- No local full `just ci` before a PR; item agents run `just lint-changed` / test-changed selections.
- Tests run in parallel (xdist); inner loop is change-based (testmon); full suite at the gates.
- `tests/e2e` is excluded from the hook and runs in `e2e.yml` on every PR (required check, T-Q297).
- Orchestrated item agents commit with `SKIP=pytest-fast`; one tester pass per wave (0150).

### reference/release-and-environments.md (ADR-0099, 0109, 0110, 0121-drill-gate-skip, 0149)

- Prod is released only by GitHub Actions from `main`, triggered by a GitHub Release.
- One prod approval per release (terraform apply with environment approval).
- Every PR to `main` needs a passing `drill-gate` status on its head SHA; auto-satisfied for non-deploy PRs.
- Drill workflows are `workflow_dispatch` only (`mode=gate` default, `mode=explore` with ttl) and share the `drill` concurrency group.
- The drill gate upgrades a running host from the prod version.
- Prod-write credentials live only in the GitHub `prod` environment; no SSH deploy path.
- Path-filtered workflows are not required checks (0121-path-filtered stays a KEEP ADR).

### reference/guards.md (ADR-0130)

- Zero-violation policy: every guard (G1..Gn) fails the build; allowlists only shrink (exact ratchet, both directions).
- No new allowlist entry or suppression without an ADR-0130 amendment naming it and the reason.
- Every suppression (`noqa`, `type: ignore`, `nosec`, `pragma: no cover`) carries a reason on the same line.
- A shared concept is registered in `tests/architecture/canonical_modules.toml`; a row is `exists` only at zero copies.
- Fix the cause, never the guard (no call-form tricks or renames to dodge a scan).
- Guard ids and their owning test files are listed in one table (replaces `prevention.md` §2 pointers).
- `just guards` runs before every commit; CI runs the same hooks.

### reference/orchestration.md (ADR-0150; supersedes parts of 0066)

- Orchestrator plans, dispatches, merges and reads verdicts only; work goes to role agents (explorer, implementer, scribe, reviewer, tester, visual-auditor).
- Each item has its own worktree and branch `wi/<MAIN>/<ID>`; conflicts are resolved by merging MAIN into the item branch.
- Definition of Done is executable: `just check-item`; merge through `just merge-item`.
- One tester run per wave; item agents run only their named test files, never suites.
- Hooks in `.claude/settings.json` (`agent_guard.py`) deny out-of-scope runs, foreground waits and over-budget work.
- Item agents are sized under 1 h; each run ends with a run log in `docs/runs/`.
- Scribe owns `tasks.md` marks, CHANGELOG and ADR index (hotspots).

### reference/ui-testing-and-visual-regression.md (ADR-0106, 0147, 0154)

- UI behaviour tests assert through `tests/ui_map` / `db_probe`, not raw markup substrings.
- Visual baselines are the accepted-UI screenshots rendered in the pinned Playwright container (0154), not the handoff.
- Tolerance is a 0.1% pixel ratio plus a cluster cap so a localised defect cannot hide (0147 §2).
- Data overlay and xfails of the handoff method are retired; the render tool stays for manual designer comparisons.
- Local visual runs use the same pinned container, never the host.
- Pillow is a dev-only dependency for the compare decode (0153, CONFIG).

Rules above are drawn from the ADR headings, CLAUDE.md and the current code; the extraction task re-reads each ADR's Decision and amendments to confirm wording before the reference doc is written.
