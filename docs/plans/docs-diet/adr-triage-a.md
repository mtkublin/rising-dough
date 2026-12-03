# ADR triage A: ADRs 0001..0077 (proposal, T-DD11)

Proposal for operator approval. Nothing is moved or edited. Rule: an ADR is warranted only for structure, stack, cross-cutting policy, infra or security model, or development process. Classes: KEEP, REQ (to `docs/requirements.md`), CONFIG (comment at the config), REF (living policy, current rules to `docs/reference/`), HIST (superseded or outdated, to `adr/historical/`).

Counts (76 rows): KEEP 24, REQ 31, CONFIG 5, REF 2, HIST 14. Derived with `awk -F'|' '/^\| 00/{gsub(/ /,"",$4);print $4}' docs/plans/docs-diet/adr-triage-a.md | sort | uniq -c`.

Notes for the operator:
- 0044 does not exist (numbering gap), so 76 files.
- Borderline calls: 0006/0008 (KEEP as cross-cutting money policy, could be REQ), 0051 (REQ: product structure, though a Context/Decision-style IA), 0062 and 0056 (REQ but low value; check against Sourdough, ADR-0107, before copying rules), 0028 (HIST on the strength of its premise, verify the ledger tabs first), 0068 (KEEP, may fold into the guards reference with ADR-0130).
- T-DD11 listed 0023, 0030, 0031, 0050, 0051 as outdated. Here 0051 is REQ because the IA it describes is still the app (`templates/pages/{today,ledger,plan,accounts,settings}`); 0050 is HIST for its visual direction only. 0147 and 0134/0151 are out of this range.
- Test follow-up seen on the way: `tests/integration/web/test_fab.py` references a FAB that `src` no longer has (`rg fab_target_for src` has no hits). Not for this item.

| ADR | title | class | target / replaced-by | evidence or one-line reason |
|---|---|---|---|---|
| 0001 | Record architecture decisions | KEEP | - | development process: why ADRs exist |
| 0002 | Web stack FastAPI + HTMX + Jinja2 + Tailwind CDN + Plotly | HIST | ADR-0054 (charts), ADR-0107 §4 (no Tailwind); stack line already in CLAUDE.md "Stack" | `rg -i 'plotly' src` only hits "replaces Plotly" docstrings (`web/charts.py:3`); FastAPI/HTMX/Jinja survives in CLAUDE.md |
| 0003 | SQLite only in v1, DuckDB deferred | KEEP | - | stack decision, still in CLAUDE.md |
| 0004 | Package manager uv | KEEP | - | stack decision, still in CLAUDE.md |
| 0005 | Single user, no auth, user_id scaffold | HIST | ADR-0061 | Status line: "Superseded by ADR-0061 (2026-10-30)" |
| 0006 | Multi-currency model | KEEP | - | cross-cutting money/FX policy (3 amendments); owner `services/fx.py` |
| 0007 | Timezone handling | KEEP | - | cross-cutting clock/DB-UTC policy, cited in CLAUDE.md |
| 0008 | Transaction amount sign and direction | KEEP | - | cross-cutting money-sign policy (3 amendments); owner `domain/transactions.signed_legs` |
| 0009 | Transit as a single row | REQ | requirements §2.1/§2.2 | "a transfer is one row" is a data/behaviour rule; one line plus rationale |
| 0010 | Account model, free-text type | REQ | requirements §2.2 | "account type is free text" product rule |
| 0011 | Derived balance, snapshots, reconciliation | REQ | requirements §2.2 | "balance is derived; reconcile via snapshot" behaviour rule (2 amendments) |
| 0012 | Planned to actual promotion is manual | REQ | requirements §2.3 | product rule |
| 0013 | Recurring: virtual occurrences, sparse overrides | HIST | ADR-0038 | Status line: "Superseded by ADR-0038 (2026-10-27)" |
| 0014 | Budget: flat, no rollover, three-tier | REQ | requirements §2.4 | budget behaviour rule; `services/budget.pick_tier` implements it |
| 0015 | Forecast: deterministic, live via HTMX | REQ | requirements §2.5 | product behaviour rule |
| 0016 | Task runner just | CONFIG | `justfile` header comment | tooling choice, no ongoing policy |
| 0017 | Pre-commit stack, ruff instead of black | CONFIG | `.pre-commit-config.yaml` comment | tool choice; gate policy now lives in ADR-0120 |
| 0018 | CI single matrix row | CONFIG | `.github/workflows/ci.yml` comment | one OS/Python choice; the only matrix in ci.yml is now the frozen-clock list (`ci.yml:117-121`) |
| 0019 | Soft delete + polymorphic audit log | KEEP | - | cross-cutting data policy, enforced by guards |
| 0020 | Import deferred, export in v1 | REQ | requirements §3.8 (out of scope) | scope statement |
| 0021 | Functional style, no gratuitous OOP | KEEP | - | cross-cutting code policy (2 amendments), G20/G22 |
| 0022 | Repository layer: soft-delete + audit discipline | KEEP | - | structure policy, enforced by G2/G8 |
| 0023 | UX redesign: IA consolidation + interaction model | HIST | ADR-0051 (IA), ADR-0077 (Overview `/` removed) | ADR-0051 "Supersedes" line names 0023 §IA; Status "Accepted" is stale; 4-item nav + drawer and Overview no longer exist |
| 0024 | Liability accounts and credit limit | REQ | requirements §2.2 | account behaviour rule |
| 0025 | User preferences table, income anchor category | REQ | requirements §2.4 | product rule (anchor UI moved to Settings by 0031) |
| 0026 | Quick-add FAB visibility scope | HIST | ADR-0051 (+ Add moves to top bar / centre tab) | `rg fab_target_for src` no hits; ADR-0051 context: FAB removed |
| 0027 | Frontend toolchain hardening (Tailwind build, stylelint, partials, visual regression) | REF | `reference/frontend-toolchain.md` | 3 amendments; Tailwind parts superseded by ADR-0107 §4, stylelint and visual-regression parts live; extract the live rules |
| 0028 | Ledger segmented control: full navigation | HIST | ADR-0051 | premise is the FAB staleness bug (0026), FAB gone; ledger refetch is now `hx-get /ledger/table?view=` (`fragments/ledger/planned-table.html:9`); verify before moving |
| 0029 | SQLite connection threading | CONFIG | `db/connection.py` docstring | already commented at `db/connection.py:13`, set at `:78` |
| 0030 | Shared form interaction primitives | HIST | copy date-defaults-today and amount-input rules to requirements §3.9 first | `rg data-reset-on-submit src` no hits; listed outdated in T-DD11 |
| 0031 | Budget page composition v2 | HIST | ADR-0051 (Plan page), ADR-0064; anchor in Settings stays under 0025 | `/budget` page replaced by `templates/pages/plan/{budget,year,forecast}.html`; listed outdated in T-DD11 |
| 0032 | v3 remote deployment, Scaleway Stardust Warsaw | KEEP | - | infra decision; later tweaks 0084, 0118 |
| 0033 | v3 auth: single-user passkey + fallback password | KEEP | - | security model; multi-user widening is 0061 |
| 0034 | v3 SQLite durability via Litestream | KEEP | - | infra decision; `services/replication_health.py` |
| 0035 | v3 IaC Terraform + cloud-init | KEEP | - | infra decision; `terraform/` present |
| 0036 | v3 reverse proxy Caddy auto TLS | KEEP | - | infra decision (already amended: stock caddy image) |
| 0037 | v3 GitHub Actions SSH deploy, immutable tags | HIST | ADR-0111 (deploy step), ADR-0099 (release policy) | ADR-0111 line 6: "Supersedes ADR-0037 §deploy step"; CLAUDE.md: "There is no SSH deploy path" |
| 0038 | Recurring rules: standalone lifecycle, next_due, direct promotion | REQ | requirements §2.3 | already cited in the §2.3 heading; product rule |
| 0039 | Budget "left per day" includes recurring | REQ | requirements §2.4 | product rule, amended by ADR-0085 (fold both) |
| 0040 | Modal dismissal on form submit only | HIST | none (UI behaviour of a removed listener) | amends 0030 §5; `rg data-reset-on-submit src` no hits |
| 0041 | Budget period = anchor-to-anchor, not calendar month | REQ | requirements §2.4 | product rule |
| 0042 | Forecast budget overlay | REQ | requirements §2.5 | product rule; `services/forecast_overlay.py` |
| 0043 | Forecast monthly horizon + breakdown table | REQ | requirements §2.5 | product/UI rule |
| 0045 | Recurring formula amount (percentage of other rules) | REQ | requirements §2.3 | product rule |
| 0046 | Recurring overrides soft-consume on promotion | REQ | requirements §2.3 | product rule |
| 0047 | Recurring formula: linear combination and chaining | REQ | requirements §2.3 | product rule (fold with 0045); `services/recurring_formula*.py` |
| 0048 | Category colour coding | REQ | requirements §3.9 | product rule; owner `domain/category_colors.py`, details in ADR-0107 §5 |
| 0049 | Budget monthly summary analytics columns | REQ | requirements §2.4 | UI/product rule |
| 0050 | v2 Rising Dough rename and visual direction | HIST | ADR-0107 (visual direction) | Status line: superseded for visual direction by ADR-0107; rename fact to requirements §5 |
| 0051 | v2 information architecture (Today, Ledger, Plan, Accounts, Settings) | REQ | requirements §10.1 | IA is still the app (`templates/pages/{today,ledger,plan,accounts,settings}`); product structure, not an architecture decision |
| 0052 | v2 Tailwind v4 tokens and font hosting | HIST | ADR-0107 | Status line: Superseded by ADR-0107 (Tailwind and old fonts removed) |
| 0053 | v2 component system and Jinja macros | HIST | ADR-0107 | Status line: Superseded by ADR-0107 (old macro inventory deleted) |
| 0054 | v2 charts: Plotly to server-rendered SVG | KEEP | - | stack decision, in CLAUDE.md "Stack" and ADR-0123; `web/charts.py` |
| 0055 | v2 responsive layer, mobile-first | HIST | ADR-0107 | Status line: Superseded by ADR-0107 (old responsive layer deleted) |
| 0056 | v2 inline interactions, live previews, backend additions | REQ | requirements §5.4 | product/UI behaviour list (2 amendments); check each item against Sourdough before copying |
| 0057 | Archived categories on existing recurring rules | REQ | requirements §2.3 | product rule; relates to ADR-0136 |
| 0058 | UI language: English chrome, user data as typed | REQ | requirements §3.9 | product rule |
| 0059 | Pace-tag rule for Today hero | REQ | requirements §2.4 (Today) | product rule; `web/today_data.py` |
| 0060 | Unified entry modal (Happened / Planned / Repeats) | REQ | requirements §3.9 | UI behaviour rule |
| 0061 | v3 multi-user: admin bootstrap, per-user data isolation | KEEP | - | security/data-isolation model; supersedes 0005 |
| 0062 | Recurring override overlay alignment with `rd-override` card | REQ | requirements §2.3 | UI alignment rule, low value; HIST if Sourdough dropped `rd-override` |
| 0063 | Recurring rules: user-facing stop date | REQ | requirements §2.3 | product rule |
| 0064 | Plan/Today default month follows fiscal cycle | REQ | requirements §2.4 | product rule |
| 0065 | CSRF cookie name env-dependent; HTMX reads token from meta | CONFIG | `web/csrf_token.py` comment | config/implementation choice (2 amendments) |
| 0066 | Orchestrator mode skill | REF | `reference/orchestration.md` (with ADR-0150) | process policy, 3 amendments, extended by ADR-0150 (T-DD11 living-policy list) |
| 0067 | Auth backend: opaque sessions, caller-held passkey challenges | KEEP | - | security model |
| 0068 | User-scoping static check: scope, rules, allowlist policy | KEEP | - | cross-cutting policy enforced by `test_user_id_filter.py`; may fold into the guards reference with 0130 |
| 0069 | Admin bootstrap: per-env policy, legacy-row adoption, operator CLI | KEEP | - | security/ops model; `services/setup.py` and `just set-password` follow it |
| 0070 | Auth web layer: cookie names, unauth responses, middleware order | KEEP | - | security model (middleware order); ADR-0077 amends §4 |
| 0071 | Production startup migrations, restore-before-start, N-1 rollback | KEEP | - | infra/ops policy; also the migration-runner gap in T-DD11 |
| 0072 | Auth rate limiting, fixed-window counters in SQLite | KEEP | - | security model; `services/rate_limit.py` |
| 0073 | User admin panel: 404 guard, one-shot password, audit attribution | KEEP | - | security model |
| 0074 | Password change: policy, audit shape, forced rotation | REQ | requirements §6.7 | password policy is a product/security rule; 1 amendment |
| 0075 | Security controls live in Settings | REQ | requirements §6.7 | placement rule |
| 0076 | Session hardening: absolute cap, step-up re-auth, hashed ids | KEEP | - | security model; `services/reauth.py` |
| 0077 | Retire legacy home page; Today is the landing page | REQ | requirements §10.1 | `GET /` redirects to `/today`, `DEFAULT_LANDING` in `web/auth_cookies.py`; behaviour rule |
