#!/usr/bin/env bash
# Gated merge of one finished work item into the current work branch
# (orchestrator-mode skill section 5, ADR-0066). Usage: merge_item.sh <ID> <MSG>
# <ID>: the issue number (703 or "#703": branch wi/<work>/703, subject merge(#703): ...) or a
# legacy T-id (T-MT91: branch and subject carry it as is); forms in scripts/orch/ids.py.
# Env: WORK_BRANCH overrides the target (default: the current branch; never main).
# Merges skip the pre-commit hooks, so the checks run here before anything is pushed.
set -euo pipefail

raw_id="${1:?usage: merge_item.sh <ID> <MSG>}"
msg="${2:?usage: merge_item.sh <ID> <MSG> (the summary is required)}"
ids_py="$(cd "$(dirname "${BASH_SOURCE[0]}")/../orch" && pwd)/ids.py"
read -r id segment < <(python3 "$ids_py" "$raw_id") || { echo "refusing: bad work id ${raw_id}" >&2; exit 1; }

current="$(git rev-parse --abbrev-ref HEAD)"
work="${WORK_BRANCH:-$current}"
if [[ "$work" == "main" || "$work" == "master" ]]; then
    echo "refusing: work branch is $work" >&2
    exit 1
fi
if [[ "$work" != "$current" ]]; then
    echo "refusing: current branch is $current, expected $work" >&2
    exit 1
fi
git_dir="$(git rev-parse --git-dir)"
if [[ -e "$git_dir/MERGE_HEAD" ]]; then
    echo "refusing: a merge is in progress (MERGE_HEAD exists)" >&2
    exit 1
fi
if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    echo "refusing: working tree is dirty" >&2
    exit 1
fi

branch="wi/${work}/${segment}"
git rev-parse --verify --quiet "refs/heads/${branch}" >/dev/null \
    || { echo "no such branch: ${branch}" >&2; exit 1; }
# Prune first: a worktree whose directory is gone is dropped from the list, so its branch can be
# deleted below and the remove step is skipped (#809).
git worktree prune
worktree="$(git worktree list --porcelain | awk -v b="refs/heads/${branch}" '
    $1 == "worktree" { wt = substr($0, 10) }
    $1 == "branch" && $2 == b { print wt }')"

if ! git merge --no-ff "$branch" -m "merge(${id}): ${msg}"; then
    echo "conflicting files:" >&2
    git diff --name-only --diff-filter=U >&2
    git merge --abort
    echo "merge ${work} into the item branch and resolve (git -C <worktree> merge --no-edit ${work})" >&2
    exit 1
fi

fail() {
    echo "FAILED: $1. The merge commit is left in place (not reset, not pushed, nothing pruned)." >&2
    exit 1
}
# Draft ADRs (docs/adr/NNNN-*.md) get their number here (ADR-0156 section 8, same as `just adr-number`).
uv run python scripts/adr_number.py || fail "adr_number.py"
if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
    git add -u
    env SKIP=pytest-fast git commit -q -m "chore(${id}): number ADR drafts" || fail "ADR number commit"
fi
just guards || fail "just guards"
uv run lint-imports || fail "lint-imports"
uv run ruff check src tests || fail "ruff check"
uv run mypy src tests || fail "mypy"

git push origin "$work"

if [[ -n "$worktree" && -d "$worktree" ]]; then
    git worktree remove -f -f "$worktree"
fi
git branch -D "$branch"
if git ls-remote --exit-code --heads origin "$branch" >/dev/null 2>&1; then
    git push origin --delete "$branch"
fi
# Failed worktree creation leaves worktree-agent-* branches with no commits of their own.
# A branch still checked out in a live worktree (an agent that just started) is skipped:
# git branch -D refuses it, and that would fail the script after a successful merge.
checked_out="$(git worktree list --porcelain | awk '$1 == "branch" { sub("^refs/heads/", "", $2); print $2 }')"
while read -r stale; do
    [[ -n "$stale" ]] || continue
    if grep -qxF "$stale" <<<"$checked_out"; then
        continue
    fi
    if [[ "$(git rev-list --count "${work}..${stale}")" == "0" ]]; then
        git branch -D "$stale"
    fi
done < <(git for-each-ref --format='%(refname:short)' 'refs/heads/worktree-agent-*')

git rev-parse HEAD
