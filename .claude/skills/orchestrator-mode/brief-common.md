# Item brief template (ADR-0150 §3, §4; generated header: T-OR17)

The role's standing rules live in its agent file (`.claude/agents/<role>.md`). The item's goal,
owned files and acceptance criteria live in the Task issue: the agent reads them with
`gh issue view <n>`, so the brief does not copy them. Do not paste repo rules into briefs: the agent file and CLAUDE.md hold them. The brief is the header printed by
`just orch-brief <issue> --run <run> [--model M] [--base SHA] [--role R]` plus the steps below.
`orch-brief` runs the DoR check and prints nothing (exit 1) when it fails: do not dispatch then.

## Definition of Ready (all must hold before dispatch)

- [ ] The issue passes `just issue-check N`, is in Todo, and names goal, owned files (exact paths or narrow globs), acceptance criteria as commands (single test files, `rg` expectations, `just check-item <ID> <globs> --issue N`; no suites, no `tests/e2e` directory, no `just test*`: the guard denies them), docs impact and an estimate of at most 60 minutes. `just issue-move N in-progress` is the dispatch gate (refuses `operator` issues and `ideation` Features).
- [ ] Steps below: numbered, each with its file and function and a check command with the expected result; ADR / migration numbers pre-assigned or `none`; files it must not touch.
- [ ] E2e evidence is the e2e job of the `pr.yml` run on the pushed `wi/<MAIN>/<ID>` sha (PR run, or `gh workflow run pr.yml --ref <branch>`).
- [ ] Frontend item: one page or at most two dialogs, plus the audit expectations (routes, the failing save per form and its visible error, states to seed).
- [ ] Hotspots (parent-issue Status, `CHANGELOG.md`, ADR index) stay with the scribe unless owned.
- [ ] Implementer: the pre-push checklist below is referenced. Reviewer: the brief names the CI run to read (`gh run list --workflow pr.yml --branch wi/<MAIN>/<ID>`); reviewers cannot run tests here.

## Pre-push checklist (every implementer brief)

Source: the ui-sourdough run, where CI found these after merges ([ADR-0150 amendment 2026-11-26](../../../docs/adr/0150-orchestrator-role-agents-executable-dod-and-wave-testing.md), §1). Run each step in the item worktree before the final push; report the results in `STEPS`.

- [ ] `uv run ruff check src tests` and `uv run ruff format --check src tests` pass (CI failed on import order and format after merges).
- [ ] `npm ci --ignore-scripts` first, then `uv run pre-commit run --all-files`. No hook is skipped (the pytest hook is a no-op on wi/* by itself); `--no-verify` is banned.
- [ ] `just guards`, `uv run lint-imports` and `uv run mypy` pass.
- [ ] Routes changed: `uv run python -m tests.contract.routes_md` and commit the regenerated `tests/contract/routes.md`.
- [ ] Routes or controls changed: update `tests/e2e/crawl_inventory.json` and the classification in `tests/e2e/test_crawl.py` (`NOT_PAGES`) for the new routes.
- [ ] No real-clock expectations: four CI jobs run the suite under shifted frozen clocks. Use the clock pattern the nearby tests use (`rg -n "frozen|clock" tests/<area>`), and seed dates inside the window the test checks.
- [ ] Strings you change: `grep` `tests/` (e2e, `ui_map`, visual) for the old text and update every hit. A 422 that now renders differently: tests assert the rendered field error, not the raw field key.
- [ ] Single test files only (`uv run pytest tests/<path>.py -p no:xdist`). No directory runs, no suites, no `just test*`, no `2>&1`, pipes or `&&` chains before pytest (the guard reads them as directory runs).
- [ ] Push the `wi/<MAIN>/<ID>` branch. The e2e run for your sha is the `pr.yml` run (a push runs no CI: the PR run, or the dispatch below); the reviewer reads it. Orchestrator dispatches it with `gh workflow run pr.yml --ref <branch>` once `pr.yml` exists on `main`. Do not wait for it in the foreground.
- [ ] Never push with a hook skipped. If a hook fails, fix the cause and commit again.


## Template

```text
<header: output of `just orch-brief <issue> --run <run>`: Role, Item, Task/Issue, MAIN/BASE/LOCK,
branch name, worktree, autonomous line, model>

Read the issue first: `gh issue view <n>` is the spec (goal, owned files, acceptance criteria).
Spec (only what the issue lacks): <ADR sections; what was already ruled out>
Must not touch: <paths owned by parallel items, hotspots>
Numbers: ADR draft NNNN-<slug>.md | migration <NNNN> | none

Steps (do in order; run each check, report its result):
1. <file>::<function>: <change>. Pattern to copy: <path:line>. Check: `<command>` -> <expected>
2. ...

Local e2e files you may run (at most 4 runs, under the lock): <tests/e2e/test_x.py | none>
Audit expectations (frontend items): <routes; failing save and visible error per form; states> | none
Out of scope: <what not to do>
```

## Handover addition (stuck agent or semantic conflict)

```text
Handover: cd <worktree path>; branch wi/<MAIN>/<ID>. No new worktree, reset, stash or checkout.
Done so far: <git log --oneline MAIN..HEAD>; <git status --short>
Remains: <steps n..m> | Conflict: merge MAIN into the branch, resolve <files>, keep both intents: <each side>
```
