# T-DD09 graphify evaluation (2026-12-04)

Verdict: **drop** (code graph only; doc arm BLOCKED, no `ANTHROPIC_API_KEY`).

## Method
- Tool: `graphifyy==0.9.125` in a scratch venv; nothing added to `pyproject.toml` or `uv.lock`. Scratch copy of the tree at `fb738d49` (no `.git` of the repo, no `.claude`).
- Excludes (`.graphifyignore`, confirmed in the scan log before any extraction): `data/`, `docs/design/`, `*.sqlite`, `terraform/.env*`, `.venv/`, `.testmondata`, `node_modules`. `graphify extract` without a key refused the 372 doc files, so no API call was made. `--code-only` (tree-sitter, local) built the graph.
- 12 questions with file:line ground truth were written first (4 lookups, 4 cross-cutting, 2 process, 2 stale traps).
- Fresh session per question is impossible in an agent. Proxy: arm A = the shortest `rg`/`Read` sequence per question; arm B = one `graphify query` (default 2000-token budget). Caveats: A is an ideal path chosen by someone who knows the answers, so it favours A; B ran once, not twice; model reasoning tokens are not measured, only tool calls and output bytes.

## Results
| Measure | A (rg/Read) | B (graph) |
|---|---|---|
| Correct / partial / wrong (12) | 12 / 0 / 0 | 2 / 6 / 4 |
| Tool calls, median per question | 1 (total 14) | 1 (total 12, plus the follow-up reads needed) |
| Output bytes, median per question | 1,105 | about 6,700 (range 1,376 to 7,066) |

B correct: Q1 (fx.py:123), Q4 (budget.py:152). B partial: Q3, Q5 (only the router), Q6 (release.yml, no env), Q7, Q8, Q9 (workflow_dispatch node, no procedure). B wrong: Q2, Q10, Q11, Q12 (answers live in Markdown, absent from a code-only graph).

Build: 83 s wall (133 s user), 18,258 nodes, 54,729 edges, 630 communities, 58 MB output dir (`graph.json` 22.8 MB). API tokens: 0. 81 sources (SQL, Terraform) yielded nothing without extra tree-sitter packages.

Incremental update: after a commit in the scratch copy, the post-commit hook launched a background rebuild (no manual step). `graphify update .` took 63 s under load and the new function appeared (18,258 to 18,263 nodes). Staleness is detectable (`built_at_commit` vs `HEAD`). Doc edits are not picked up without the API.

## Adopt criteria
1. Median input cut of 30 % or more with no correctness drop: **fail**. Output is about 6 times larger than the rg/Read path and correctness fell. The doc half (the part the diet cares about) is untested.
2. Graph stays current without manual steps: **pass for code**, not for docs.
3. Hook coexists with `agent_guard.py`: **pass**. `graphify claude install` adds separate `PreToolUse` entries (`Bash|Grep`, `Read|Glob`) and a `SessionStart` entry beside the guard's, plus an 11-line CLAUDE.md section. Default is a soft nudge; strict mode (opt-in) denies once per session. Two defects: the hook command is an absolute path into the installing venv (not portable across worktrees), and the install and the git hooks write outside the repo (`~/.cache/graphify-rebuild.log`).

## Cost of adopting
A 23 MB generated `graph.json` per worktree, a CLAUDE.md rule that every agent must run `graphify query` first (about 7 KB per query against about 1 KB for a targeted `rg`), and an ADR for the stack change.

## Decision
Drop. Revisit only if a doc-arm run (`ANTHROPIC_API_KEY`, `graphify extract` on `docs/` only) shows the Markdown graph answers Q2 and Q10 to Q12 in fewer bytes than `rg` on the slimmed docs.
