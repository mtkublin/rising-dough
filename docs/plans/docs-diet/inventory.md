# Docs inventory (2026-12-03, `origin/main` 73f05c55)

Words: `wc -w` over tracked text files. Code refs: non-doc files (src, tests, scripts, `.github`, `.claude`, justfile, CLAUDE.md) naming the path. Doc refs: other docs naming it (links break on delete; fix or drop).

Actions: **keep**, **compress**, **move** (to new home), **issue** (backlog to GitHub, then delete), **delete** (git keeps it), **decouple** (a test reads it; fix the test first).

| Path | Files | Words | Code refs | Doc refs | Action | Notes |
|---|---:|---:|---:|---:|---|---|
| `requirements.md` | 1 | 14k | 4 | 48 | keep | living spec |
| `adr/` | 156 | 144k | 11 | 126 | keep, normalize | 10 ADRs have a status line no simple parser reads; 5 superseded stay in place (126 inbound links) |
| `CHANGELOG.md` | 1 | 51k | 7 | 53 | compress | to one line per release (~1k). Refs: scribe, implementer, `check_item.py`, 2 deploy tests |
| `audits/` | 111 | 95k | 9 | 8 | delete (all pre-v3.3.0) | G31 needs a record only in the PR that changes frontend; test refs are synthetic fixture names |
| `runs/` | 7 | 12k | 4 | 5 | delete | replaced by `STATUS.md`; refs: scribe, orchestrator skill, CLAUDE.md, `tests/visual/README.md` |
| `initial_reqirements.txt` | 1 | 0.7k | 0 | 1 | delete | superseded by requirements.md |
| `application_redesign_handoff/` | 61 | 7k (3.6 MB) | 2 | 24 | delete | pre-sourdough handoff (v2, superseded by ADR-0107); refs: `.pre-commit-config.yaml` exclude, `.claude/plans/todo/` |
| `design/rising-dough-frontend/` | 173 | ~10k (3.4 MB, HTML/CSS/JS) | 9 | 28 | keep, hide from search (D2) | sourdough handoff, fixture of the mockup harness (`tests/e2e/mockup_target.py`, `tests/ui_map/mockup_routes.py`, `tests/visual/handoff*.py`, `visual.yml`) |
| `design/rising-dough-goals-starter/` | 95 | 216k (3.1 MB) | 0 | few | keep, hide from search (D3) | gamification handoff, work starts soon |
| `design/README.md`, `gamification-brief.md` | 2 | small | - | - | keep | |
| `plans/quality-audit/` | 273 | 237k | 7 | 17 | move `prevention.md` to `reference/guards.md`; decouple; delete rest | complete 2026-11-22. `tests/architecture/_scan/_common.py` reads `inventory/*.txt` and names `repro/inventory/run_all.sh`; test comments cite repro paths |
| `plans/v1/` | 92 | 103k | 0 | 7 | delete | done |
| `plans/v2/` | 62 | 37k | 0 | 6 | issue, delete | closed (ADR-0107); 60 ◻ rows, of which open decisions T-R71..T-R73 survive as issues |
| `plans/v3/runbooks/` | 19 | 28k | 16 | many | move to `reference/runbooks/` | workflows, justfile, `check_github_settings.py`, drill gate script link here |
| `plans/v3/` (rest) | 44 | 45k | 3 | 23 | delete | done; `tasks.md` and `operator-checklist.md` named by scripts: repoint |
| `plans/ui-redesign/` | 30 | 53k | 5 | 41 | decouple, issue, delete | released v3.3.0. `test_closing_gate.py` parses `tasks.md` headings, `test_old_frontend_removed.py` reads `removal.md`, `setup.html` comment cites `derived.md`. 11 ◻ rows (T-UR99..) to issues |
| `plans/ui-test-harness/` | 3 | 10k | 2 | 8 | move `parity.md` facts to `reference/ui-harness.md`; delete rest | done; the harness stays (D2), so how to use it becomes reference; `tests/ui_map` repointed |
| `plans/ci-speed/` | 3 | 4k | 0 | 5 | delete | done; facts already in ADR-0108, ADR-0120 |
| `plans/gamification/` | 18 | 3k | 0 | 9 | issue | 22 ◻ rows, future |
| `plans/v4/` | 4 | 5k | 0 | 8 | issue | 27 ◻ rows, future |
| `.claude/plans/todo/frontend-visual-fixes.md` | 1 | 3k | - | - | delete | 2026-10-29 fix list against the v2 handoff |
| `CLAUDE.md` | 1 | 3.3k | - | - | compress | loaded every session |

Not on `main` yet: `plans/post-v3.3.0/` (active, on `docs/post-v3.3.0-handoff`); PR #59 (designer handoff, stays a PR); draft PRs #60..#65 each adding a plan or ADR (become issues, D4).

## Expected result

| | Words now | Words after (est.) |
|---|---:|---:|
| `docs/` searchable | ~817k | ~200k: ADRs 144k, runbooks 28k, requirements 14k, guards ~11k, active plans |
| `docs/design/` (kept, hidden from search) | ~226k | ~226k |
| Always-loaded (`CLAUDE.md`) | 3.3k | ~2k |

ADRs then make up most of what remains. Trimming them (long amendment chains) is a later, separate pass if graphify (T-DD09) or search still struggles.
