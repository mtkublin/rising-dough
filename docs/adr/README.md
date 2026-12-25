# Architecture Decision Records

Numbered, append-only. See [ADR-0001](0001-record-architecture-decisions.md) for the process.

Status line convention: `Accepted (amended by ADR-N ...)`; a dated addendum at the end of an ADR corrects drift without deleting prior text. Numbers 0105 and 0121 are each used twice and 0044 is unused; these are grandfathered (not renumbered, to keep references stable) and `tests/architecture/test_adr_index.py` fails on any other duplicate or gap. The next new ADR takes the next free number.

| # | Title |
|---|-------|
| 0001 | [Record Architecture Decisions](0001-record-architecture-decisions.md) |
| 0003 | [Database — SQLite Only in v1, DuckDB Attach Deferred](0003-database-sqlite-only-v1.md) |
| 0004 | [Package Manager — uv](0004-package-manager-uv.md) |
| 0006 | [Multi-Currency Model](0006-multi-currency-model.md) |
| 0007 | [Timezone Handling](0007-timezone-handling.md) |
| 0008 | [Transaction Amount Sign & Direction](0008-transaction-amount-sign-and-direction.md) |
| 0019 | [Soft Delete + Polymorphic Audit Log](0019-soft-delete-and-audit-log.md) |
| 0021 | [Functional Style, No Gratuitous OOP](0021-functional-style-no-oop.md) |
| 0022 | [Repository Layer: Soft-Delete + Audit Discipline](0022-repository-layer-soft-delete-audit-discipline.md) |
| 0027 | [Frontend Toolchain Hardening — Local Tailwind, Stylelint, Partials, Visual Regression](0027-frontend-toolchain-hardening.md) |
| 0032 | [v3 Remote Deployment — Scaleway Stardust Warsaw + Scaleway Object Storage](0032-v3-remote-deployment-scaleway-stardust-warsaw.md) (renumbered v2 → v3 on 2026-10-28) |
| 0033 | [v3 Authentication — Single-User Passkey (WebAuthn) + Fallback Password](0033-v3-auth-single-user-passkey.md) (renumbered v2 → v3 on 2026-10-28) |
| 0034 | [v3 SQLite Durability — Continuous Replication via Litestream to Scaleway Object Storage](0034-v3-sqlite-replication-litestream.md) (renumbered v2 → v3 on 2026-10-28) |
| 0035 | [v3 Infrastructure as Code — Terraform (Scaleway Provider) + Cloud-Init Bootstrap](0035-v3-infrastructure-as-code-terraform.md) (renumbered v2 → v3 on 2026-10-28) |
| 0036 | [v3 Reverse Proxy & TLS — Caddy with Automatic HTTPS](0036-v3-reverse-proxy-caddy-auto-tls.md) (renumbered v2 → v3 on 2026-10-28) | (Accepted; addendum 2026-11-21: stock caddy:2.8, rate limiting in the app per ADR-0072)
| 0054 | [v2 Rising Dough — Charts Move From Plotly to Server-Rendered SVG](0054-v2-charts-plotly-to-server-svg.md) (supersedes ADR-0002 §Plotly) |
| 0061 | [v3 Multi-User — Admin Bootstrap, User Admin Panel, Per-User Data Isolation](0061-v3-multi-user-admin-bootstrap-and-data-isolation.md) (supersedes ADR-0005; amends ADR-0033, ADR-0022, ADR-0019) |
| 0066 | [Orchestrator Mode Skill for Parallel Multi-Agent Work](0066-orchestrator-mode-skill.md) |
| 0067 | [Auth Backend — Opaque Server-Side Sessions, Caller-Held Passkey Challenges](0067-auth-backend-sessions-and-passkey-challenges.md) (amends ADR-0033 §1, §3, §6; amended 2026-11-21 T-Q253) |
| 0068 | [User-Scoping Static Check — Scope, Rules, and Allowlist Policy](0068-user-scoping-static-check-policy.md) (extends ADR-0022, ADR-0061 §5) |
| 0069 | [Admin Bootstrap — Per-Environment Policy, Legacy-Row Adoption, Operator Password CLI](0069-admin-bootstrap-env-policy-and-operator-cli.md) (amends ADR-0061 §3) |
| 0070 | [Auth Web Layer — Cookie Names, Unauthenticated Responses, Middleware Order](0070-auth-web-layer-cookies-middleware-order.md) (amends ADR-0033 §3, §5) |
| 0071 | [Production Startup Migrations — Container Entrypoint, Restore-Before-Start, N-1 Rollback Policy](0071-production-startup-migrations.md) (extends ADR-0069, ADR-0034, ADR-0037 §3) |
| 0072 | [Auth Rate Limiting — In-House Fixed-Window Counters on `auth_rate_limit`](0072-auth-rate-limit-sqlite-fixed-window.md) (amends ADR-0033 §2) |
| 0073 | [User Admin Panel — 404 Guard, One-Shot Password Delivery, Invariant Errors, Audit Attribution](0073-user-admin-panel-guard-and-one-shot-password.md) (amends ADR-0061 §4, §5) |
| 0076 | [Session Hardening — Absolute Lifetime Cap, Step-Up Re-Auth, Hashed Session Ids](0076-session-hardening-absolute-cap-step-up-hashed-ids.md) (amends ADR-0067 §2, ADR-0070 §2–§3) |
| 0078 | [v3 Data-Protection Quick Wins — Close Cross-User Leaks, Bound Copies, Encrypt Backups](0078-v3-data-protection-quick-wins.md) (amends ADR-0034 §3, ADR-0071) |
| 0079 | [v4 Threat Model and Data-Protection Approach](0079-v4-threat-model-and-data-protection-goals.md) (amends ADR-0061; lifts v3 non-goals "admin visibility" / "hard delete") |
| 0080 | [v4 Envelope Encryption — Key Hierarchy, Server Secrets, Session Binding](0080-v4-envelope-encryption-key-hierarchy-and-sessions.md) (amends ADR-0067, ADR-0070 §2, ADR-0076, ADR-0019) |
| 0081 | [v4 Field-Level Encryption — Column Scope, Query Model, Feature Preservation](0081-v4-field-level-encryption-scope-and-query-model.md) (amends ADR-0022, ADR-0068, ADR-0019, ADR-0071) |
| 0082 | [v4 Account Lifecycle Under Encryption — Onboarding, Credentials, Recovery, Migration](0082-v4-account-lifecycle-recovery-and-migration.md) (amends ADR-0061, ADR-0069, ADR-0073, ADR-0074, ADR-0075) |
| 0083 | [v4 Right to Be Forgotten, Data Portability, Retention Schedule, Keyless Operations](0083-v4-right-to-be-forgotten-portability-and-retention.md) (amends ADR-0019, ADR-0034, ADR-0061, ADR-0073, ADR-0078) |
| 0088 | [DNS Zone Is Not Owned by Any Env Terraform State](0088-dns-zone-not-owned-by-env-state.md) (amends ADR-0035) |
| 0091 | [Bucket Policy Is an Explicit Allow-List; Per-Env Isolation](0091-bucket-policy-allow-list-per-env-isolation.md) (amends ADR-0035, ADR-0032) |
| 0092 | [Drill in Its Own Scaleway Project; Stable Restore-Reader Principal](0092-drill-in-separate-scaleway-project.md) (supersedes ADR-0091 shared-project assumption; relates to ADR-0088, ADR-0035) |
| 0093 | [CI Terraform Inputs via TF_VAR_* from Environment Secrets](0093-ci-terraform-inputs-via-tf-var-environment-secrets.md) (amends ADR-0092 §4, ADR-0078 §3; amended 2026-11-19, T-D159: non-secret flags such as `MANAGED_DNS_ZONE` are variables) |
| 0094 | [SSH Only Over Tailscale; Port 22 Closed to the Internet](0094-ssh-only-over-tailscale-port-22-closed.md) (amends ADR-0035, ADR-0032; relates to ADR-0037, ADR-0069, ADR-0088) |
| 0096 | [Terraform State Bucket Bootstrapped by a Separate Terraform Root Stack](0096-terraform-state-bootstrap-stack.md) (amends ADR-0035 §4; relates to ADR-0091, ADR-0093) |
| 0097 | [Per-Batch CI in Orchestrator Mode; Fast Pre-commit Pytest](0097-per-batch-ci-policy-and-fast-precommit-pytest.md) (amends ADR-0066; relates to ADR-0027) |
| 0099 | [Release and Environment Policy](0099-release-and-environment-policy.md) (SemVer and milestone naming: reference/release-and-environments.md, T-MT02; drill gate amended by ADR-0149, 2026-11-23; amended 2026-12-09: operator-run demo-user seed on prod, exception (e), T-MT04; amended 2026-11-22: required status contexts incl. e2e, T-Q298; amended 2026-11-21: tamper-resistant merge gate, T-Q239; signed-image identity pinned to main and rollback ancestry, T-Q238; required merge checks amended by ADR-0121; relates to ADR-0035, ADR-0037, ADR-0094, ADR-0096, ADR-0097, ADR-0098) |
| 0100 | [Least-Privilege CI Credentials per Environment, Separate Drill State Bucket, Key-Expiry Monitor](0100-least-privilege-ci-credentials.md) (amends ADR-0096; amended 2026-11-21: image-signing identity, T-Q238; relates to ADR-0091, ADR-0093, ADR-0099) |
| 0101 | [Drill Environment Is Tailnet-Only; Drill Apply Is Human-Gated](0101-drill-environment-is-tailnet-only.md) (amends ADR-0092, ADR-0099, ADR-0100; relates to ADR-0036, ADR-0094) |
| 0104 | [Env-Stack IAM Moves to the Local Bootstrap; CI Loses IAMManager](0104-iam-in-local-bootstrap-no-iammanager-for-ci.md) (amends ADR-0100; relates to ADR-0091, ADR-0092, ADR-0098, ADR-0099) |
| 0106 | [UI Behaviour Test Harness Ahead of the Sourdough Redesign](0106-ui-behaviour-test-harness.md) (amends ADR-0027 §4; relates to ADR-0107, ADR-0066, ADR-0097); accepted 2026-11-21; amended 2026-11-22: pixel parity against the handoff (fixture seeded from handoff data, references from the pinned container, strict tolerance) |
| 0107 | [Sourdough Redesign Built Solely From the Designer Handoff](0107-sourdough-redesign-from-designer-handoff.md) (supersedes ADR-0052, ADR-0053, ADR-0055, ADR-0050 visual direction; amends ADR-0027 §1–§3, ADR-0054, ADR-0056; relates to ADR-0106, ADR-0099) |
| 0108 | [Faster CI — Parallel Tests, Change-Based Inner Loop, Full Suite at the Gates](0108-faster-ci-parallel-tests-and-change-based-inner-loop.md) (amends ADR-0097, ADR-0018; relates to ADR-0066, ADR-0099, ADR-0106) |
| 0109 | [Prod Releases Triggered by GitHub Releases on `main`](0109-release-from-github-release-tags.md) (amends ADR-0099) |
| 0110 | [One Prod Approval per Release](0110-single-prod-approval-per-release.md) (amends ADR-0099; relates to ADR-0100, ADR-0109) |
| 0111 | [Terraform-Declared Host State, Pulled by a Host Agent](0111-terraform-declared-host-state.md) (supersedes ADR-0037 deploy step and ADR-0110; amends ADR-0099) |
| 0113 | [CSP-Compatible Frontend — No Inline Script, Vendored Assets](0113-csp-compatible-frontend.md) (amends ADR-0036 `style-src`; relates to ADR-0027, ADR-0111; amended 2026-12-03 T-UR99: nonce-only `style-src`, `style-src-attr 'unsafe-inline'`) |
| 0115 | [A Drill VM Is Exclusive; Every Drill Workflow Starts With a Drill Lock](0115-drill-vm-is-exclusive-drill-lock.md) (amends ADR-0099; relates to ADR-0101, ADR-0092) |
| 0117 | [One Source for Shared GitHub Workflow Logic](0117-dry-github-workflows.md) (relates to ADR-0099, ADR-0111, ADR-0115, ADR-0116) |
| 0120 | [Pre-commit Is the Local Gate; the Full Suite Runs Only in PR CI](0120-pre-commit-is-the-local-gate.md) (amends ADR-0108 §4, ADR-0097; relates to ADR-0066, ADR-0099, ADR-0027) |
| 0121 | [Drill-Gate Skip for Non-Deploy PRs](0121-drill-gate-skip-for-non-deploy-prs.md) (superseded by ADR-0177, 2026-12-07; amends ADR-0099; amended 2026-11-21: docs-only allowlist, head-SHA-bound verdict, T-Q238; relates to ADR-0115) |
| 0122 | [Domain Audit Rows Record Owner and Actor](0122-domain-audit-rows-record-owner-and-actor.md) (amends ADR-0019, ADR-0022, ADR-0061, ADR-0073; relates to ADR-0078) |
| 0123 | [Frontend Stays Server-Rendered (Jinja + HTMX); No SPA Framework; Animation via CSS and Web APIs](0123-frontend-stays-server-rendered-no-spa-framework.md) (renumbered from 0112; relates to ADR-0107, ADR-0027, ADR-0080, ADR-0081) |
| 0127 | [A Prod VM Replacement Is Safe Unattended](0127-safe-prod-vm-replacement.md) (amended 2026-11-19: drain before the replacing apply, T-D157; the drain-capable agent ships before the first replacing release, T-D158; amends ADR-0071, ADR-0094, ADR-0111, ADR-0118; relates to ADR-0034, ADR-0099, ADR-0110, ADR-0114) |
| 0130 | [Prevention Regime and Full Architectural Compliance](0130-prevention-regime-and-full-architectural-compliance.md) (amends ADR-0007, ADR-0021, ADR-0022, ADR-0066, ADR-0120; relates to ADR-0120, ADR-0097, ADR-0108, ADR-0099, ADR-0107, ADR-0131) |
| 0131 | [Mutation Testing Policy](0131-mutation-testing-policy.md) (relates to ADR-0130, ADR-0120, ADR-0108) |
| 0132 | [CI Environments Are Split by Data Sensitivity; Prod Replica Read Material Lives in One Gated Environment](0132-ci-environments-split-by-data-sensitivity.md) (amends ADR-0099, ADR-0100; relates to ADR-0101, ADR-0093, ADR-0104, ADR-0111, ADR-0121, ADR-0130) |
| 0133 | [Proxy-Set Client Identity and Bounded Auth Audit Text](0133-proxy-set-client-identity-and-bounded-auth-audit-text.md) (amends ADR-0072; relates to ADR-0032, ADR-0036) |
| 0137 | [Write Transactions Begin IMMEDIATE and Guard Reads Live Inside Them](0137-begin-immediate-and-guard-reads-inside-the-transaction.md) (amends ADR-0019, ADR-0022; relates to ADR-0061, ADR-0073) |
| 0139 | [Canonical FX Converter: Cache-Only per Request, One Missing-Rate Policy, Explicit Live Refresh](0139-canonical-fx-converter-cache-only-one-missing-rate-policy.md) (amends ADR-0006; relates to ADR-0008, ADR-0021, ADR-0130; amended 2026-12-03 T-UR69, T-UR100: omission of unrated accounts) |
| 0140 | [One Clock, a `today` Dependency, and One Rounding Helper Module](0140-canonical-clock-and-today-dependency.md) (amends ADR-0007, ADR-0006; relates to ADR-0130, ADR-0139) |
| 0141 | [One Amount Parser and Bounded Request Parameters](0141-one-amount-parser-and-bounded-request-parameters.md) (relates to ADR-0006, ADR-0008, ADR-0130) |
| 0142 | [CRUD Service Entry Points; Routers Never Import Repositories](0142-crud-service-entry-points-routers-never-import-repositories.md) (amends ADR-0021; relates to ADR-0019, ADR-0022, ADR-0130, ADR-0107) |
| 0143 | [One HTMX Event and Toast Contract; Error Flashes Always Swap](0143-htmx-event-and-error-flash-contract.md) (relates to ADR-0002, ADR-0113, ADR-0130, ADR-0141) |
| 0144 | [Pure-ASGI Middleware; the `[[framework]]` Category Is What Starlette Forces](0144-pure-asgi-middleware-and-framework-class-allowlist.md) (amends ADR-0130; relates to ADR-0021, ADR-0033, ADR-0070) |
| 0147 | [Handoff Parity Method: CI-Rendered References, Cluster Cap and a Data Overlay](0147-handoff-parity-ci-rendered-references-and-data-overlay.md) (amends ADR-0106 amendment 2026-11-22, ADR-0107 §1; amended 2026-11-26: operator decisions (overlay op `insert_row`, `picker-handoff-list` modifier, intended differences); relates to ADR-0027, ADR-0134, ADR-0148) |
| 0149 | [The Drill Gate Upgrades a Running Host From the Prod Version](0149-drill-gate-is-an-upgrade-from-the-prod-version.md) (amends ADR-0099; relates to ADR-0071, ADR-0111, ADR-0115, ADR-0121, ADR-0127, ADR-0132, ADR-0135) |
| 0150 | [Orchestrator v2: Role Agents, an Executable Definition of Done and One Test Run per Wave](0150-orchestrator-role-agents-executable-dod-and-wave-testing.md) (amends ADR-0066, ADR-0120 §1 for orchestrated runs; amended 2026-11-25: no idle turns, hook-enforced rules; amended 2026-11-26: remote-session and CI lessons; relates to ADR-0097, ADR-0099, ADR-0108, ADR-0130) |
| 0152 | [Contract Tests Pin Behaviour, Not Dialog Transport](0152-contract-tests-pin-behaviour-not-dialog-transport.md) (amends ADR-0107 guardrail; relates to ADR-0143, ADR-0120) |
| 0154 | [Accepted UI Screenshots Replace the Handoff References](0154-accepted-ui-screenshots-replace-the-handoff-references.md) (accepted 2026-11-27 on operator UI acceptance, implementation T-UR65; supersedes in part ADR-0147; §2 amended by ADR-0179; relates to ADR-0027, ADR-0106, ADR-0121) |
| 0155 | [Design Work From the Repo: a Designer Skill, a Handoff Builder and One Package Template](0155-designer-skill-handoff-builder-and-package-template.md) (amends ADR-0107 §1, ADR-0129; §6 superseded by ADR-0175 §2; §4 amended by ADR-0179; relates to ADR-0106, ADR-0113, ADR-0123, ADR-0147, ADR-0150, ADR-0154) |
| 0156 | [Docs Structure, Lean Generators and the Issue Harness](0156-docs-structure-lean-generators-and-issue-harness.md) (amends ADR-0150 scribe duties and dispatch source, ADR-0001 when to write an ADR; relates to ADR-0066, ADR-0120, ADR-0130) |
| 0157 | [CI Identities in the Durability Bucket Policies](0157-ci-principals-in-durability-bucket-policies.md) (amends ADR-0091, ADR-0100; relates to ADR-0099, ADR-0104) |
| 0158 | [Path-Filtered Workflows Are Not Required Checks](0158-path-filtered-workflows-are-not-required-checks.md) (amends ADR-0099; relates to ADR-0115, ADR-0120) |
| 0159 | [FastAPI Depends as the Composition Root for Ports, Settings and DB Connections](0159-fastapi-depends-composition-root.md) (relates to ADR-0140, ADR-0021) |
| 0160 | [Numbered SQL Migrations: Frozen Checksums, FK-Off Rebuilds, No-DROP Rule](0160-numbered-sql-migrations-frozen-checksums-fk-off-no-drop.md) (relates to ADR-0071) |
| 0161 | [Parquet Export via pandas and pyarrow as Runtime Dependencies](0161-parquet-export-pandas-pyarrow-runtime-deps.md) (relates to ADR-0020) |
| 0162 | [Ports Are Protocols in domain/ports.py; Adapters Are Injected at the Web Edge](0162-ports-protocols-adapters-injected-at-web-edge.md) (relates to ADR-0021, ADR-0145) |
| 0163 | [pydantic-settings Settings with a BUDGET_ Prefix: Validation and Production Defaults](0163-pydantic-settings-budget-prefix-validation-defaults.md) (relates to ADR-0021, ADR-0069, ADR-0145) |
| 0164 | [Structured JSON Logging to journald with Request-ID Context (structlog)](0164-structured-json-logging-journald-request-id-structlog.md) (relates to ADR-0119, ADR-0146, ADR-0078) |
| 0165 | [Test Layers: What Each Layer Owns and What Gates It](0165-test-layers-what-each-layer-owns.md) (relates to ADR-0106, ADR-0120, ADR-0131) |
| 0166 | [WCAG 2.1 AA as the Accessibility Target: Which Axe Gate Setting Holds](0166-wcag-aa-accessibility-target-and-axe-gate-status.md) (relates to ADR-0027) |
| 0167 | [Capacity and Scaling Strategy per Distribution Stage](0167-capacity-and-scaling-strategy-per-distribution-stage.md) (relates to ADR-0003, ADR-0029, ADR-0034, ADR-0071, ADR-0081, ADR-0111, ADR-0118, ADR-0145) |
| 0168 | [Python Upgrade (3.15, Fallback 3.14) and a Native arm64 Dev Interpreter](0168-python-upgrade-and-native-arm64-dev-interpreter.md) (Proposed; amends ADR-0018, ADR-0067 once accepted; relates to ADR-0004, ADR-0167) |
| 0169 | [Native Hot Paths via PyO3, With the Python Implementation as the Oracle](0169-native-hot-paths-via-pyo3.md) (Proposed; relates to ADR-0021, ADR-0081, ADR-0123, ADR-0130, ADR-0131, ADR-0167) |
| 0170 | [A Public Landing Page on the Root Domain; the App Stays on a Subdomain](0170-public-landing-page-on-the-root-domain.md) (Proposed; relates to ADR-0067, ADR-0088, ADR-0092, ADR-0099, ADR-0101, ADR-0113, ADR-0155, ADR-0175) |
| 0171 | [Invite Email Through Scaleway TEM (Essential Plan, HTTPS API)](0171-invite-email-via-scaleway-tem-essential.md) (amends ADR-0134 §1; amended 2026-12-09: email rendering decisions (templates, renderer port, email-safe HTML, system font stacks); relates to ADR-0021, ADR-0088, ADR-0096, ADR-0099, ADR-0100, ADR-0101, ADR-0104, ADR-0111, ADR-0148) |
| 0172 | [The Mobile App Is the Installable Web App (PWA); No Native or Store App for Now](0172-installable-pwa-as-the-mobile-app.md) (Proposed; amends ADR-0134 §4; relates to ADR-0123, ADR-0113, ADR-0036, ADR-0107, ADR-0099) |
| 0173 | [Private Repository With a Self-Hosted CI Runner on Scaleway](0173-private-repository-with-self-hosted-ci-runner-on-scaleway.md) (Proposed; amends ADR-0099, ADR-0120; relates to ADR-0032, ADR-0100, ADR-0108, ADR-0111, ADR-0121, ADR-0132) |
| 0174 | [A Host Resource Health Path for the External Monitor](0174-host-resource-health-path.md) (Accepted; disk, memory and load thresholds on `/health/host` and `/health/host/warning`; relates to ADR-0032, ADR-0033, ADR-0111, ADR-0118, ADR-0119, ADR-0146) |
| 0175 | [A UI Reviewer That Checks Every UI Change Against Layered Design References](0175-ui-reviewer-layered-design-references.md) (amends ADR-0155 §6; §2 amended by ADR-0179; relates to ADR-0107, ADR-0130, ADR-0147, ADR-0150) |
| 0176 | [The Payday Period Boundary Is the Planned Anchor Date, Resolved in One Place](0176-payday-period-boundary-is-planned-anchor-date.md) (Accepted; supersedes the window rule of ADR-0041 and ADR-0138 §4) |
| 0177 | [CI Shape: Release-Only Drill, One PR Workflow, One Required Check](0177-ci-shape-release-drill-and-single-pr-gate.md) (supersedes ADR-0121; amends ADR-0099, ADR-0140) |
| 0178 | [Orchestrator Run Lifecycle: Ledger, Watcher, DONE Means Pushed, Tiered Review and `pr-green`](0178-orchestrator-run-lifecycle.md) (supersedes parts of ADR-0150; amends ADR-0120 §1, ADR-0066; relates to ADR-0099, ADR-0130) |
| 0179 | [Fewer Operator Stops: Agents Accept Parity-Passing Handoffs and Update Baselines; a Release Is Not a Task](0179-fewer-operator-stops-handoffs-baselines-releases.md) (amends ADR-0154 §2, ADR-0155 §4, ADR-0175 §2; relates to ADR-0096, ADR-0099, ADR-0104, ADR-0111, ADR-0147, ADR-0150, ADR-0156, ADR-0177) |
| 0180 | [Upgrade Drill Dispatch on a Work Branch](0180-upgrade-drill-dispatch-on-a-work-branch.md) (amends ADR-0177 §1; relates to ADR-0099, ADR-0115, ADR-0149) |
| 0181 | [Waiting Flag and Due-Date Email Reminders](0181-waiting-flag-and-due-date-reminders.md) (Proposed; amends ADR-0156; relates to ADR-0100, ADR-0104, ADR-0132, ADR-0171) |
| 0182 | [User Feedback Goes Straight to GitHub Issues; Nothing Is Stored on the Host](0182-feedback-to-github-issues.md) (Accepted; §4, §6 amended by ADR-0184; relates to ADR-0021, ADR-0072, ADR-0099, ADR-0156) |
| 0183 | [Feedback Page Snapshots Are Issue Comments, Not a Branch](0183-feedback-snapshots-as-issue-comments.md) (Accepted; supersedes ADR-0182 §8) |
| 0184 | [User Reports Stay Reports; Their Status Mirrors the Linked Work](0184-feedback-triage-and-report-status-mirror.md) (Proposed; amends ADR-0182 §4, §6; relates to ADR-0156) |
| 0185 | [Project Dashboard on Pages](0185-project-dashboard-on-pages.md) (Proposed) |
| 0186 | [Project Licence: Source-Available, Custom Text Based on PolyForm Strict 1.0.0](0186-project-licence.md) (Proposed; relates to ADR-0156, ADR-0130) |
| 0187 | [No-Stop Goal Runs: Precedence Rule, Fact-Based Stop Hook, Prework Entry Gate](0187-no-stop-goal-runs.md) (amends ADR-0150 §4, ADR-0178, ADR-0175 §2, ADR-0179; relates to ADR-0066, ADR-0099) |
| 0188 | [The Local `data/budget.sqlite` Is a Dev DB; Prod Data on the Instance Stays Untouchable](0188-local-db-is-a-dev-db.md) (supersedes ADR-0099 §1d local-file rule; amends ADR-0187 §1; relates to ADR-0034, ADR-0111, ADR-0130) |
| 0189 | [The Issue Number Is the Only Work Id](0189-issue-number-work-ids.md) (Proposed; supersedes in part ADR-0156 §4-5, ADR-0150 §4) |
| 0190 | [Starter Badge State Is a Persisted Snapshot Keyed by a Source Fingerprint](0190-starter-badge-state-cache.md) (Proposed; relates to ADR-0019, ADR-0022) |
| 0191 | [What's New: Release Notes in the Repo, a Per-User Seen Version, Tours Checked Into the Notes](0191-whats-new-release-notes.md) (relates to ADR-0109, ADR-0177, ADR-0021, ADR-0022, ADR-0160) |
| 0192 | [Guide State, Step Completion Derived From User Data, and the On-Demand Overlay Client](0192-guide-state-completion-and-overlay.md) (Accepted; relates to ADR-0123, ADR-0113, ADR-0143, ADR-0160) |
| 0193 | [Close Item Issues When They Merge Into Their Trunk Branch](0193-close-item-issues-on-trunk-merge.md) (Proposed; amends ADR-0156, ADR-0150, ADR-0178) |

## Historical

| # | Title |
|---|-------|
| 0002 | [Web Stack — FastAPI + HTMX + Jinja2 + Tailwind (CDN) + Plotly](historical/0002-web-stack-fastapi-htmx-jinja.md) | (addendum 2026-11-21: Tailwind is local, charts are server SVG; see ADR-0027, ADR-0123)
| 0005 | [Single User, No Auth, user_id Scaffolded](historical/0005-single-user-no-auth-user-id-scaffold.md) (superseded by ADR-0061) |
| 0009 | [Transit as a Single Row](historical/0009-transit-single-row-model.md) |
| 0010 | [Account Model — Free-Text Type](historical/0010-account-model-free-text-type.md) |
| 0011 | [Derived Balance, Manual Snapshots, Reconciliation](historical/0011-derived-balance-snapshots-reconciliation.md) |
| 0012 | [Planned → Actual Promotion is Manual](historical/0012-planned-manual-promotion.md) |
| 0013 | [Recurring Rules — Virtual Occurrences with Sparse Overrides](historical/0013-recurring-virtual-occurrences-and-overrides.md) |
| 0014 | [Budget Model — Flat Categories, No Rollover, Three-Tier Resolution](historical/0014-budget-flat-no-rollover-three-tier.md) |
| 0015 | [Forecasting — Deterministic Projection, Live via HTMX](historical/0015-forecast-deterministic-live-htmx.md) |
| 0016 | [Task Runner — just](historical/0016-task-runner-just.md) |
| 0017 | [Pre-commit Stack & Using Ruff Instead of Black](historical/0017-precommit-ruff-instead-of-black.md) |
| 0018 | [CI — Single Matrix Row (Python 3.12 + Ubuntu)](historical/0018-ci-single-matrix-row.md) |
| 0020 | [Import Deferred to a later version, Export in v1](historical/0020-import-deferred-export-v1.md) |
| 0023 | [UX Redesign — Information Architecture Consolidation + Interaction Model](historical/0023-ux-redesign-information-architecture.md) | (addendum 2026-11-21: shipped nav and no FAB)
| 0024 | [Liability Accounts and Credit Limit](historical/0024-liability-accounts-and-credit-limit.md) |
| 0025 | [User Preferences and Income Anchor](historical/0025-user-preferences-and-income-anchor.md) |
| 0026 | [Quick-add FAB Visibility Scope](historical/0026-fab-visibility-scope.md) | (addendum 2026-11-21: FAB removed)
| 0028 | [Ledger Segmented Control — Full Navigation, Not Partial Swap](historical/0028-ledger-segmented-full-nav.md) |
| 0029 | [SQLite Connection Threading — `check_same_thread=False`, Per-Request Connection](historical/0029-sqlite-connection-threading.md) |
| 0030 | [Shared Form Interaction Primitives](historical/0030-shared-form-interaction-primitives.md) |
| 0031 | [Budget Page Composition v2: Income Anchor to Settings, Explicit "+ Rule" Create Affordance](historical/0031-budget-page-composition-v2.md) |
| 0037 | [v3 Deployment Pipeline — GitHub Actions SSH Deploy with Immutable Image Tags](historical/0037-v3-github-actions-deploy-pipeline.md) (renumbered v2 → v3 on 2026-10-28) |
| 0038 | [Recurring Rules — Standalone Lifecycle with `next_due` + Direct Promotion](historical/0038-recurring-standalone-lifecycle.md) (supersedes ADR-0013; amends ADR-0012) |
| 0039 | [Budget "Left to Spend per Day" Includes Recurring Commitments](historical/0039-budget-daily-spend-includes-recurring.md) (amends ADR-0025 §F4.6, ADR-0038) |
| 0040 | [Modal Dismissal Fires on Form Submit Only, Not Side-Effect HTMX Requests](historical/0040-modal-dismissal-scope.md) (amends ADR-0030 §5) |
| 0041 | [Budget "Period" is Last-Anchor-Income to Next-Anchor-Income, Not Calendar Month](historical/0041-budget-period-anchor-window.md) (amends ADR-0025 §F4.6, ADR-0039) |
| 0042 | [Forecast — Budget Overlay for Unaccounted Expected Spend](historical/0042-forecast-budget-overlay.md) (supersedes ADR-0015 §Alternatives in part) |
| 0043 | [Forecast Surface — Monthly Horizon + Breakdown Table](historical/0043-forecast-tab-monthly-horizon-and-table.md) (amends ADR-0015) |
| 0045 | [Recurring Rules — Formula-Derived Amount (Percentage of Other Rules)](historical/0045-recurring-formula-amount.md) (amends ADR-0013, ADR-0038) |
| 0046 | [Recurring Overrides — Soft-Consume on Promotion (Not Delete)](historical/0046-recurring-override-soft-consume.md) (amends ADR-0038 §Promotion-flow step 6e) |
| 0047 | [Recurring Formula — Linear Combination of Terms + Chained Formulas](historical/0047-recurring-formula-linear-combination-and-chaining.md) (supersedes ADR-0045 §Decision) |
| 0048 | [Category Color Coding — Per-Category Override with Direction Default](historical/0048-category-color-coding.md) (amends ADR-0023; extends F1.6) |
| 0049 | [Budget Monthly Summary — Surface Analytics Columns (Avg/mo, YTD avg, Δ prev)](historical/0049-budget-monthly-summary-analytics-columns.md) (amends ADR-0031 §Monthly summary; surfaces F4.5) |
| 0050 | [v2 Rising Dough — Product Rename and Visual Direction](historical/0050-v2-rising-dough-rename-and-visual-direction.md) (supersedes ADR-0023 §Design direction; amends ADR-0048) | (visual direction superseded by ADR-0107, 2026-11-25) |
| 0051 | [v2 Rising Dough — Information Architecture (Today · Ledger · Plan · Accounts · Settings)](historical/0051-v2-information-architecture-rising-dough.md) (supersedes ADR-0023 §Information architecture) |
| 0052 | [v2 Rising Dough — Tailwind v4 Migration, `@theme` Tokens, and Self-Hosted Fonts](historical/0052-v2-tailwind-v4-tokens-and-font-hosting.md) (amends ADR-0027) | (Superseded by ADR-0107, 2026-11-25)
| 0053 | [v2 Rising Dough — Component System and Jinja Macro Inventory](historical/0053-v2-component-system-and-jinja-macros.md) (Superseded by ADR-0107, 2026-11-25) |
| 0055 | [v2 Rising Dough — Responsive Layer and Mobile Shell](historical/0055-v2-responsive-layer-mobile-first.md) (supersedes ADR-0023 §"no mobile adaptive nav"; Superseded by ADR-0107, 2026-11-25) |
| 0056 | [v2 Rising Dough — Inline Interactions, Live Previews, and Backend Additions](historical/0056-v2-inline-interactions-and-backend-additions.md) (amends ADR-0026) |
| 0057 | [v2 — Archived categories on recurring rules (allow, mute, block creation)](historical/0057-v2-archived-categories-on-recurring-rules.md) (amends ADR-0048) | (addendum 2026-11-21: archived-category validation not implemented)
| 0058 | [v2 — UI language: English chrome, user data as-typed](historical/0058-v2-ui-language-english-chrome.md) (amends ADR-0051) |
| 0059 | [v2 — Pace-tag rule for Today hero and pace_tag macro](historical/0059-v2-pace-tag-rule.md) (amends ADR-0041) |
| 0060 | [v2 — Unified Entry Modal (Happened / Planned / Repeats)](historical/0060-v2-unified-entry-modal.md) (supersedes ADR-0030 §4 per-mode chrome; amends ADR-0047 formula UI) |
| 0062 | [Recurring Override Overlay — Align With Plan/Budget `rd-override` Card](historical/0062-recurring-override-overlay-alignment.md) (amends ADR-0031, ADR-0030) |
| 0063 | [Recurring Rules — User-Facing Stop Date](historical/0063-recurring-stop-date.md) (amends ADR-0038) |
| 0064 | [Plan / Today / Overview Default Landing Month Follows the Fiscal Cycle](historical/0064-plan-default-fiscal-month.md) (amends ADR-0041; surfaces F4.6) |
| 0065 | [CSRF Cookie Name Is Env-Dependent; HTMX Reads the Token From a `<meta>` Tag](historical/0065-csrf-dev-cookie-name-and-meta-token.md) (amends ADR-0033 §4) |
| 0074 | [Password Change — Policy, Audit Shape, and Forced-Rotation Responses](historical/0074-password-change-policy-and-forced-rotation.md) (amends ADR-0061 §4) |
| 0075 | [Security Controls Live in Settings — Security Tab, Redirects, Forced-Rotation Page](historical/0075-security-controls-live-in-settings.md) (amends ADR-0070, ADR-0073, ADR-0074) |
| 0077 | [Retire Legacy Home Page; Today Is the Landing Page](historical/0077-retire-legacy-home-page.md) (amends ADR-0051, ADR-0023, ADR-0070 §4) |
| 0084 | [v3 Compute Zone `pl-waw-2` and Ubuntu 24.04 (`ubuntu_noble`) Image Slug](historical/0084-v3-compute-zone-pl-waw-2-and-ubuntu-noble-image.md) (amends ADR-0032) |
| 0085 | [Budget "Left" Counts Only Commitments in Budgeted Categories](historical/0085-budget-left-counts-only-budgeted-commitments.md) (amends ADR-0039, ADR-0041; amended by ADR-0092) |
| 0086 | [Formula Sources Honour Per-Occurrence Overrides in Chains](historical/0086-formula-source-overrides-honoured-in-chains.md) (clarifies ADR-0046, ADR-0047) |
| 0087 | [Forecast Honours Recurring `next_due`](historical/0087-forecast-honours-recurring-next-due.md) (amends ADR-0043) |
| 0089 | [Accounts Tab Planned Net per Account](historical/0089-accounts-planned-net-per-account.md) (relates to ADR-0085, ADR-0087) |
| 0090 | [Terraform >= 1.10 Minimum and CI Pin to 1.17.1](historical/0090-terraform-minimum-1-10-ci-pin.md) (amends ADR-0035) |
| 0095 | [Budget `committed` Converts to Base Currency](historical/0095-budget-committed-converts-to-base-currency.md) (amends ADR-0085) |
| 0098 | [Keep Rendered User-Data Secrets Out of Plan Output](historical/0098-keep-rendered-user-data-secrets-out-of-plan-output.md) (relates to ADR-0032, ADR-0094) |
| 0102 | [Debian 13 (trixie) Base Image](historical/0102-debian-13-trixie-base-image.md) (amends ADR-0032; relates to ADR-0099) |
| 0103 | [Image Scan Ignores Unfixed OS CVEs; Runtime Stage Applies Debian Upgrades](historical/0103-image-scan-ignores-unfixed-os-cves.md) (amends ADR-0102; relates to ADR-0032, ADR-0099) |
| 0105 | [Committed Includes Every Overdue Unpromoted Item](historical/0105-committed-includes-all-overdue-items.md) (amends ADR-0039; relates to ADR-0043, ADR-0085, ADR-0087, ADR-0089) |
| 0112 | [Prod-Gated Cleanup of Plaintext Litestream Objects](historical/0112-prod-gated-litestream-plaintext-cleanup.md) (amends ADR-0078 §3; relates to ADR-0099, ADR-0100) |
| 0114 | [Litestream Replicate Config Carries the Age Identity; One Forced New Generation](historical/0114-litestream-replicate-identity-and-forced-generation.md) (amends ADR-0078 §3; relates to ADR-0111, ADR-0112) |
| 0116 | [The Drill's Tailnet Name Is Unique Per Run](historical/0116-drill-tailnet-name-unique-per-run.md) (amends ADR-0101; relates to ADR-0094, ADR-0099) |
| 0118 | [The VM Root Volume Is Local SSD, Declared Explicitly](historical/0118-local-ssd-root-volume.md) (amends ADR-0032; relates to ADR-0035, ADR-0084, ADR-0099, ADR-0111, ADR-0114) |
| 0119 | [A Replication Freshness Health Path for the External Monitor](historical/0119-replication-freshness-health-path.md) (relates to ADR-0033, ADR-0034, ADR-0078, ADR-0111, ADR-0114) |
| 0124 | [Savings Goals — Envelope Allocations and Net-Worth Goals](historical/0124-savings-goals-envelopes-and-net-worth.md) (relates to ADR-0006, ADR-0019, ADR-0042, ADR-0056, ADR-0061, ADR-0081, ADR-0125) |
| 0125 | [The Sourdough Starter — Feed Signals, Health Score, Milestones, Shelf](historical/0125-sourdough-starter-rules.md) (amended by ADR-0128; amends ADR-0011; relates to ADR-0124, ADR-0123, ADR-0041, ADR-0081) |
| 0126 | [Goals and Starter UI Built From a Designer Handoff Extending the Redesign](historical/0126-gamification-design-handoff.md) (amended by ADR-0129; relates to ADR-0107, ADR-0123, ADR-0113, ADR-0106) |
| 0128 | [Starter Tuning From Simulation](historical/0128-starter-tuning-from-simulation.md) (amends ADR-0125; relates to ADR-0124, ADR-0014, ADR-0041) |
| 0129 | [The Goals and Starter Handoff Is Vendored as Its Own Folder, Delivered in One Drop](historical/0129-goals-starter-handoff-vendored-standalone.md) (amends ADR-0126; relates to ADR-0107, ADR-0113, ADR-0123, ADR-0124, ADR-0125, ADR-0106) |
| 0134 | [Redesign scope decisions from the T-UT06 designer change request](historical/0134-redesign-scope-decisions-from-the-designer-change-request.md) (relates to ADR-0061, ADR-0099, ADR-0107, ADR-0113, ADR-0123, ADR-0106) |
| 0135 | [Per-Drill Litestream Age Key Pair Generated in Terraform](historical/0135-per-drill-age-keypair-in-terraform.md) (amends ADR-0132, ADR-0078; relates to ADR-0093, ADR-0101, ADR-0111) |
| 0136 | [Soft-Deleted Accounts Are Excluded From Balances, Stats and Converters](historical/0136-soft-deleted-accounts-excluded-from-balances-stats-converters.md) (relates to ADR-0130, ADR-0008) |
| 0138 | [The Budget Period Is a Half-Open `[start, end)` Window Owned by `domain/periods.py`](historical/0138-half-open-budget-period-window.md) (amends ADR-0041, ADR-0064, ADR-0085; relates to ADR-0130) |
| 0145 | [NBP Table A as the FX Source, Refreshed by an In-App Daily Task](historical/0145-nbp-table-a-daily-fx-refresh-in-app-task.md) (amends ADR-0139; supersedes the frankfurter source of F7.4; relates to ADR-0021, ADR-0078, ADR-0099, ADR-0140) |
| 0146 | [An FX Freshness Health Path for the External Monitor](historical/0146-fx-freshness-health-path.md) (amends ADR-0145; relates to ADR-0119, ADR-0139, ADR-0033, ADR-0140) |
| 0148 | [Redesign Backend Preconditions Ship in Their Own Release, Before the Migration](historical/0148-redesign-backend-preconditions-released-first.md) (amends ADR-0134, ADR-0107 §8–§9; relates to ADR-0099, ADR-0061, ADR-0073, ADR-0106, ADR-0147) |
| 0151 | [Designer Follow-up Answers (2026-11-23) and Where Their Backend Deltas Land](historical/0151-designer-follow-up-answers-2026-11-23.md) (amends ADR-0148, ADR-0134; relates to ADR-0147, ADR-0008, ADR-0048, ADR-0025, ADR-0139) |
| 0153 | [Pillow as a Dev-Only Dependency for the Visual Compare Decode](historical/0153-pillow-dev-dependency-for-visual-compare-decode.md) (amends ADR-0107; relates to ADR-0130, ADR-0027) |
