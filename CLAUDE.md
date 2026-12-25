# Budget Planner — Claude Guide

Local-first personal budget and fortune tracking web app; multi-account, multi-currency.

## Change policy: issue first, docs when the threshold says so

Policy: [ADR-0156](docs/adr/0156-docs-structure-lean-generators-and-issue-harness.md).

1. **Work starts from a GitHub issue** (forms: `.github/ISSUE_TEMPLATE/`); `just issue-check <n>`, `just issue-move`. The PR says `Closes #n`; items close on their trunk merge. Labels and flags: `docs/reference/issue-taxonomy.md`. Plans are `plan:*` issues.
2. **Docs are written when the ADR's threshold table says so**, decided in the issue's docs-impact field: an ADR (costly-to-reverse choice, stack/tooling/process/policy change, superseding an ADR), `docs/requirements.md` (user-visible behaviour, scope, a constraint to keep), `docs/reference/` (a repeatable procedure), or issue only (bug fixes, refactors, polish inside existing decisions).
3. **ADRs only for** structure, stack, cross-cutting policy, infra, security model, process. Product rules go to `requirements.md`; config choices to a comment plus the commit message. Frozen ADRs change only in the status line; supersede, never delete.
4. **New ADRs are numberless drafts** `docs/adr/NNNN-<slug>.md`; `just adr-number` numbers them before the PR is marked ready.
5. Stack or tooling change: ADR, then `docs/requirements.md` section 3, then code. Later-scope work (Phase 6) needs an ADR flipping it into scope.

Read the relevant ADR before changing an area it covers.

## Where to look

| Need | Path |
|------|------|
| Backlog, plans, tasks, bugs | GitHub issues (native type and status, label `plan:<name>`) |
| Requirements | `docs/requirements.md` |
| Decisions (and *why*) | `docs/adr/README.md` |
| Guards, allowlists, zero-violation policy | `docs/reference/guards.md`, [ADR-0130](docs/adr/0130-prevention-regime-and-full-architectural-compliance.md), `docs/requirements.md` §3.3 |
| Runbooks (deploy, restore, rollback, drill, keys) | `docs/reference/runbooks/` |
| UI test harness | `docs/reference/ui-harness.md` |
| Design workflow, design system, UI review | `docs/reference/design-workflow.md`, `docs/design/system/`, `/designer`, `/ui-review` |
| Plan notes (rare) | `docs/plans/<plan>/` |

## Stack

- Python 3.12, FastAPI, Jinja2, HTMX, plain `@layer` CSS bundled by `just css` (Python, no Tailwind: ADR-0107 §4), server-rendered SVG charts (no CDN, no Plotly, no SPA framework: ADR-0123).
- SQLite only in v1 (DuckDB deferred).
- `uv` for deps, `just` for recipes.
- Pre-commit: ruff, mypy --strict, import-linter, pytest (testmon), sqlfluff, djlint, stylelint, bandit, detect-secrets. CI runs the same plus the full suite (ADR-0130 §8).

## Reuse the owner of a concept

One module owns each shared concept (FX conversion, money, periods, clock, signs, fortune, aggregates, param parsing, HTMX responses, invites, mail, and more). The list, with owner module, symbol, search terms and banned copy names, is `tests/architecture/canonical_modules.toml`. Before you write a helper: (1) find the concept there; (2) run its `search` terms over `src/`; (3) call or extend the owner. A new shared concept is registered in that file in the same change, and a row is `exists` only at zero copies (`test_canonical_modules.py`); `target` rows name an `interim` copy to call or a migration task. Never import another module's private `_name` (G30). Report `Searched / Reused / New helper (why, registered)`.

## Code conventions

Enforced by `tests/architecture/` and lint; a failing guard names the rule. Guard ids (`G<n>`), allowlists and the canonical-module checks: `docs/reference/guards.md`, [ADR-0130](docs/adr/0130-prevention-regime-and-full-architectural-compliance.md). Run `just guards` before committing.

- **Pure layers.** `domain/` and pure services do no I/O, read no clock/env/randomness, hold no global mutable state, mutate no argument. Network only through an injected port; clock and settings come in as arguments. Effects live at the edges (repositories, `clock`, adapters, routers). (G22; ADR-0021)
- **Thin web.** Routers parse, call one service, return a view model. No SQL, no repository import, no arithmetic on money or dates in routers or templates. (G9, G23)
- **Repository-only SQL**, user-scoped (never a literal user id), soft delete and audit via repository helpers; a service calling 2+ mutators uses one `db_transaction`. (G2, G7b, G8; ADR-0019, ADR-0022)
- **Single clock.** `budget_planner.clock` only; never `date.today()`, `datetime.now()`, `datetime.utcnow()`, `time.time()`. (ruff TID251, G3; ADR-0007, ADR-0140)
- **Money.** Positive integer minor units, direction from `category.direction` (reconciliation: only signed exception). Format, parse and round only via `domain.money`; no `/ 100`, `* 100`, `float`, `Decimal("100")` on money. Convert only via the FX owner; aggregates use `base_currency` (PLN) with cached historical rates. (G6, G27; ADR-0006, ADR-0008)
- **Immutable by default.** Frozen dataclasses, no classes beyond DTOs/Protocols, no module-level mutable state. (G20)
- **Suppressions.** Every `noqa` / `type: ignore` / `nosec` / `pragma: no cover` carries a reason on the same line. (G4)
- **Allowlists only shrink.** `tests/architecture/allowlists/*.toml` and `per-file-ignores` are the debt inventory. No new entry or suppression without an ADR-0130 amendment naming it; fixed a violation: delete its entry in the same commit. Runs: precedence rule. (`_ratchet.py`)
- **Tests assert values:** exact amounts, the audit row and stored sign, a second user's rows absent; HTTP tests assert body or DB state. (ADR-0131)

Timestamps are UTC in the DB, transaction dates are naive `DATE`, display timezone defaults to `Europe/Warsaw` (ADR-0007).

## Developer commands

```sh
just dev          # FastAPI with hot reload on 127.0.0.1:8000
just guards       # tests/architecture/ + import-linter (run before every commit)
just lint | format | typecheck   # ruff, sqlfluff, djlint | ruff format | mypy --strict
just test-fast    # testmon-selected tests, e2e excluded (the pre-commit hook)
just test-e2e     # optional locally; e2e runs on GitHub (e2e.yml) on every PR
just issue-check <n> | issue-move <n> <state>   # issue DoR and lifecycle
just adr-number   # number NNNN ADR drafts
just check-item <n> <globs>    # executable DoD for wi/<work>/<n>, n = issue (ADR-0150)
just check-ui [base] | check-handoff <dir> | design-system   # UI review, handoff DoD, tokens.json (ADR-0155, ADR-0175)
just worktree-init | merge-item | mutate | dev-demo | set-password   # see the justfile
just db-reset | migrate | seed   # destructive by default on prod: see Databases
```

The pre-commit hooks are the local gate (`docs/reference/local-gate-and-ci.md`); orchestrated item agents skip the pytest hook (`docs/reference/orchestration.md`).

## Multi-agent work

For work split across parallel subagents use the `orchestrator-mode` skill (`.claude/skills/orchestrator-mode/SKILL.md`, `docs/reference/orchestration.md`): the main agent plans, dispatches only Todo issues, merges and reads verdicts. Role agents (`.claude/agents/`) work one item per worktree and branch `wi/<work>/<n>` (issue number); conflicts are resolved by merging the main work branch into the item branch (no rebase); `scripts/ci/agent_guard.py` enforces role limits. In a no-stop goal run the skill's precedence rule outranks every other gate except the `prod` approval, prod instance data and a harness denial.

## Design gate (MANDATORY)

Every UI-facing change (anything a user sees or interacts with) gets a UI review; new design goes through `/designer` first ([ADR-0175](docs/adr/0175-ui-reviewer-layered-design-references.md), [ADR-0155](docs/adr/0155-designer-skill-handoff-builder-and-package-template.md); mechanics: `docs/reference/design-workflow.md`).

- **New design** (screen, flow, dialog, component, pattern, token, visible redesign): agreed `/designer` spec or package page, named in the issue and the PR (or a `Design-Ref: <path>` trailer). Anything else uses existing components and tokens only.
- New pages, tabs, views, overlays ship with tour boards (G37/G38).
- **Comply** with the design system (`docs/design/system/`, tokens only, both themes), the app's design and the reference; departures under `## Design deviations` in the PR.
- **Before merge**: `just check-ui` and the `ui-reviewer` (`/ui-review`) record `VERDICT: PASS` (G33). `ESCALATE` goes to the operator (during a no-stop orchestrator run: the orchestrator's recorded decision plus follow-up issue closes it, see the skill).

## Frontend validation (MANDATORY)

Any change that touches templates (`src/budget_planner/web/templates/**`), CSS (`src/budget_planner/web/static/*.css`), responsive breakpoints, or HTMX swap targets **must** be verified with the `frontend-visual-audit` skill before the task is marked done.

- Skill location: `.claude/skills/frontend-visual-audit/SKILL.md`.
- Do **not** infer layout, overflow, responsive behavior or HTMX render correctness from reading templates and CSS.
- Minimum sweep: affected routes at desktop (1440) + tablet (1024) + mobile (375) viewports.
- Treat non-zero `horizontalScroll`, `overflowingElements`, `duplicateIds`, `consoleErrors`, or `requestFailures` as blocking signals.
- Also run Step 3b (behaviour contract and template logic): no arithmetic/`float` in templates, rendered numbers equal the service value, every failing save shows a visible error.
- Reference the audit result (routes checked + findings summary) in the handoff / PR description, and commit it as `docs/audits/<date>-<slug>.md` (skill Step 6; guard G31 `test_frontend_audit_record.py` fails a templates/CSS change without it).

Toolchain: [frontend-toolchain](docs/reference/frontend-toolchain.md).

## Releases & environments (MANDATORY)

Policy: `docs/reference/release-and-environments.md`.

- Prod is released **only** by GitHub Actions from `main` (ci, build, drill, terraform apply prod with approval, smoke). Never run `terraform apply`/`destroy` against prod, and never build or push images for prod from a laptop or another branch.
- Drill deploys go through the drill pipeline, `workflow_dispatch` only (no push/PR trigger): `mode=explore` (`ttl_minutes`, default 60). The drill gate runs once per release inside `release.yml`, not per PR; the required PR check is `pr-gate` ([ADR-0177](docs/adr/0177-ci-shape-release-drill-and-single-pr-gate.md), ADR-0099). Agent-driven local drill work only with explicit user go.
- All drill workflows share the `drill` concurrency group (queued, not cancelled).
- Allowed non-GitHub exceptions: bootstrap stack (`terraform/bootstrap`, ADR-0096), logged break-glass runbook, one-time prod DB seed (done; historical).
- Enforcement is by credentials: prod-write keys live only in the GitHub `prod` environment (ADR-0100); keep none in `terraform/.env`.
- GitHub environment, branch-policy and secret settings are checked repo-side by `tests/architecture/test_workflow_secrets.py` (declared in `ci_environments.toml`) and by the operator-run `scripts/check_github_settings.py` (G17b). Never widen an environment's branch policy or add a secret to an environment without a `ci_environments.toml` entry and an operator go.
- Releases are one approved `terraform apply` that sets the image ref in instance metadata; the host agent converges ([ADR-0111](docs/adr/0111-terraform-declared-host-state.md)). There is no SSH deploy path; do not add one.

## Rules & scope

- **Scope guard**: `docs/requirements.md` section 3.8 lists what is **out of scope** for v1. Do not add later-scope features without first writing a new ADR and updating `docs/requirements.md`.
- **Server binds to `127.0.0.1` only** in v1. No LAN or public exposure.
- **No secrets committed.** `detect-secrets` is in the pre-commit stack.
- **Timestamps are UTC in DB**, dates on transactions are naive `DATE`, display timezone defaults to `Europe/Warsaw`. See ADR-0007.
- **Prod data lives on the prod instance. Hands off.** The prod DB on the prod VM and its bucket backups change only through the release pipeline and the logged runbooks. `data/budget.sqlite` is the local dev DB. See the "Databases" section below.

## Databases

### Prod data is on the prod instance — HANDS OFF (MANDATORY)

The only canonical user data is the prod DB on the prod VM (`/data/budget.db`), replicated continuously to the prod bucket by Litestream (ADR-0034). Treat it like a live customer database ([ADR-0188](docs/adr/0188-local-db-is-a-dev-db.md)).

- **No agent — human-driven or autonomous — connects to, copies, restores, queries or edits the prod DB or its bucket backups** outside the release pipeline (GitHub Actions from `main`) and the logged runbooks (`docs/reference/runbooks/`), each with the operator go its runbook names. There is no SSH path; do not add one.
- The no-stop precedence rule's data exception is this prod instance data.

### `data/budget.sqlite` is the local dev DB

- It is the default DB of `just dev`, `just migrate`, `just seed`, `just db-reset` and the CSV import script. Agents may migrate, reset or seed it without asking.
- It may still hold a copy of real data from before the prod seed: never commit it, copy it off the laptop, or quote its rows in issues, PRs or artifacts.
- **Experiments run on a scratch DB**, so a reset of the dev DB never loses anyone's work:

  ```sh
  just dev --db=/tmp/scratch.sqlite        # throwaway for ad-hoc work / repros
  just dev --db=data/demo.sqlite           # anonymized demo (safe to abuse)
  just dev-demo                            # same, shorthand
  ```

- Tests never name a real DB file: the pytest suite uses isolated temp DBs and the G10 tripwire refuses `data/budget.sqlite`.
- The `--db=<path>` flag on `just dev` sets `BUDGET_DATABASE_URL=sqlite:///<path>`; app code is unchanged.

### Files at a glance

| File | Role | Policy |
|------|------|--------|
| prod VM `/data/budget.db` + bucket backups | **Prod** (canonical user data). | **Hands off.** Release pipeline and logged runbooks only. |
| `data/budget.sqlite` | Local dev DB. Gitignored. | Agents may migrate, reset, seed. Never commit or copy off the laptop. |
| `data/demo.sqlite` | Demo DB — anonymized, scaled copy of real data for feature walkthroughs. Tracked in git. | No recipe regenerates it (`build_demo_db.py` removed). |
| `/tmp/*.sqlite` or any path via `--db=` | Scratch / testing. | Default target for any agent-driven DB experiment. Create, abuse, delete freely. |

## Handoff checklist (before marking a task done)

1. **Docs** per the threshold table: the declared docs impact (ADR, requirements, reference) is in the PR; ADRs the change touches are re-read and still true.
2. **Reuse check** done and reported (see "Reuse the owner of a concept").
3. Code and tests committed with the hooks green (ADR-0120).
4. `just guards` green; allowlist counts only went down; no new suppression; fixes remove the cause, never satisfy a guard by syntax only.
5. Frontend changes: `frontend-visual-audit` run, record committed as `docs/audits/<date>-<slug>.md` (G31); `just check-ui` passes and the `ui-reviewer` recorded `VERDICT: PASS` in that record (G33); new design names its `/designer` reference.
6. Conventional commit naming the issue (`feat(#123): ...`; T-ids stay valid in history); the PR body says `Closes #n`. No per-item CHANGELOG line and no `tasks.md` mark for issue-tracked work: the CHANGELOG gets one line per release, the issue closes with the PR.
