"""feedback bootstrap: the printed plan and idempotent apply (T-FB08)."""

from __future__ import annotations

import importlib.util
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

import pytest


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "feedback" / "bootstrap.py"
    spec = importlib.util.spec_from_file_location("feedback_bootstrap", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


M = _load()
KEYS = ("today", "settings.feedback")  # stands in for domain.feedback.LOCATION_KEYS


def test_dry_run_prints_the_exact_plan(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(M, "location_keys", lambda: KEYS)
    assert M.main([]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "branch feedback-snapshots: create orphan branch with README.md if missing",
        "  README.md links docs/reference/runbooks/feedback-snapshot-purge.md"
        " and states that everything on the branch is public",
        "label user-report: create if missing (#5319e7)",
        "label needs-triage: create if missing (#fbca04)",
        "label area:today: create if missing (#c5def5)",
        "label area:settings.feedback: create if missing (#c5def5)",
        "dry run: nothing created (use --apply, operator only)",
    ]


def test_readme_states_public_and_links_runbook() -> None:
    assert "Everything on this branch is public" in M.README
    assert "docs/reference/runbooks/feedback-snapshot-purge.md" in M.README
    assert "Deleting this branch is not a purge" in M.README


class FakeGh:
    def __init__(self, branch: bool, labels: list[str]) -> None:
        self.branch = branch
        self.labels = labels
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, args: Sequence[str], stdin: str | None) -> str:
        self.calls.append(tuple(args))
        if args[0] == "label" and args[1] == "list":
            return json.dumps([{"name": n} for n in self.labels])
        if args[0] == "label":
            self.labels.append(args[2])
            return ""
        if "matching-refs" in args[1]:
            return json.dumps([{"ref": "refs/heads/feedback-snapshots"}] if self.branch else [])
        return json.dumps({"sha": "abc"})


def test_apply_creates_only_what_is_missing() -> None:
    gh = FakeGh(branch=True, labels=["user-report", "area:today"])
    created = M.apply_plan(KEYS, gh)
    assert created == ["label needs-triage", "label area:settings.feedback"]
    assert not any("git/refs" in c[1] for c in gh.calls if c[0] == "api")
    assert M.apply_plan(KEYS, gh) == []


def test_apply_creates_orphan_commit_without_parents() -> None:
    payloads: list[str] = []

    class Spy(FakeGh):
        def __call__(self, args: Sequence[str], stdin: str | None) -> str:
            if stdin is not None:
                payloads.append(stdin)
            return super().__call__(args, stdin)

    gh = Spy(branch=False, labels=[])
    assert M.apply_plan(KEYS, gh)[0] == "branch feedback-snapshots"
    commit = next(json.loads(p) for p in payloads if "parents" in p)
    assert commit["parents"] == []
