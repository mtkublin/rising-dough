# ADR-0185: Project Dashboard on GitHub Pages and README Badges

- **Status**: Proposed 2026-12-12
- **Date**: 2026-12-12
- **Relates to**: [ADR-0156](0156-docs-structure-lean-generators-and-issue-harness.md), [ADR-0181](0181-waiting-flag-and-due-date-reminders.md), [ADR-0177](0177-ci-shape-release-drill-and-single-pr-gate.md), [ADR-0175](0175-ui-reviewer-layered-design-references.md)
- **Tasks**: T-PD01 ([#624](https://github.com/mtkublin/rising-dough/issues/624)), Feature [#623](https://github.com/mtkublin/rising-dough/issues/623)

## Context

The operator tracks state through four saved issue views and ad-hoc `gh` queries; no single place shows what needs action, milestones, waiting items, and `main`, prod and drill health. The repo is public today and goes private with 3.21.1.

## Decision

1. **A static dashboard on GitHub Pages plus a README badge row.** `https://mtkublin.github.io/rising-dough/`. A generator (`scripts/dashboard/`) writes one HTML page; `dashboard.yml` builds and deploys it. Read-only. Badges are shields.io URLs in `README.md` (prod version, CI, open bugs, operator, triage), each linking to its issue list.
2. **Triggers**: `schedule` (hourly), `issues`, `push` to `main` and `workflow_dispatch`. `push` to `main` replaces `pull_request: closed`, because a fork PR token cannot deploy. No commit to `main` is made: the page is an artifact deployed through the `github-pages` environment.
3. **Deploy only on `main`**; on any other ref the workflow builds and uploads the artifact without deploying. The environment is declared in `tests/architecture/ci_environments.toml`: `gated = false`, `main_only = true`, `prod_grade = false`, no secrets, `only_workflows = ["dashboard.yml"]`. Pages source is GitHub Actions; the branch policy is `main`.
4. **Data sources**: GitHub GraphQL and REST with the run's `GITHUB_TOKEN` (read permissions on issues, pull requests, actions; `pages: write` and `id-token: write` only on the deploy job); the prod deploy-status JSON `https://budget.rising-dough.eu/.well-known/bp-deploy-status.json`, whose `desired_ref` is the version live on prod; the `waiting` line parsed by the same code as `due-dates.yml` (ADR-0181); the architecture allowlists in the checkout for guard debt. No new secret.
5. **Public-repo exposure.** The page shows only what the public repo already shows (issue titles, labels, milestones, PR and run states) plus the prod version, which the deploy-status endpoint already serves publicly. It shows no body text beyond the `waiting` line and no user data. Anyone can open an issue, so **all GitHub-sourced text is HTML-escaped** by the renderer and tested with hostile titles.
6. **Badge URLs are checked by a script** (a `curl` loop over the README badge URLs expecting 200 and an image content type), not by hand.
7. **Exit before 3.21.1 (private repo).** Only the **publish step moves**: to the repo wiki (a generated markdown page pushed by the workflow) or to a private workflow artifact the operator opens. The generator is unchanged (it can emit markdown or HTML from the same data). The shields.io badges are dropped, as they cannot read a private repo; the README keeps plain links. The `github-pages` environment is then removed with its `ci_environments.toml` entry.
8. **Design gate does not apply.** This is operator tooling, not product UI (ADR-0175 scopes the gate to what app users see). The page follows the design tokens' spirit (light and dark, usable at 375 px) without a handoff or `ui-reviewer` run.

## Consequences

- One place shows operator actions, milestones, waiting items, release state, PRs, stuck work, health and guard debt, rebuilt at most an hour stale.
- Public page: the escaping rule and the field list in §5 are the security boundary; the workflow holds no secret.
- A new environment and workflow to maintain, until the exit in §7.
- The page shows "unknown" prod version when the endpoint is down.

## Alternatives considered

- **Pinned issue.** Rejected: the operator prefers a page; a pinned issue is one bot-rewritten body with no layout.
- **GitHub Projects v2.** Rejected: views filter and group items but cannot show prod version, CI health, guard debt or parsed `waiting` dates, and its API needs more token scope than `GITHUB_TOKEN`.
- **Wiki.** Rejected for now: no deploy gate, pushes are commits to a separate repo, and it needs a token with write access; kept as the exit target (§7).
- **claude.ai artifact.** Rejected: not rebuilt by CI, not versioned with the repo, depends on a session and a personal account.
- **Self-hosting on the prod instance.** Rejected: a new service, more attack surface, and a GitHub token on the prod host (CLAUDE.md keeps prod-write and extra credentials away from it).
