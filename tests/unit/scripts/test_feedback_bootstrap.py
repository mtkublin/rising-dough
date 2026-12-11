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
        "label user-report: create if missing (#5319e7)",
        "label needs-triage: create if missing (#fbca04)",
        "label area:today: create if missing (#c5def5)",
        "label area:settings.feedback: create if missing (#c5def5)",
        "dry run: nothing created (use --apply, operator only)",
    ]


class FakeGh:
    def __init__(self, labels: list[str]) -> None:
        self.labels = labels
        self.calls: list[tuple[str, ...]] = []

    def __call__(self, args: Sequence[str], stdin: str | None) -> str:
        self.calls.append(tuple(args))
        if args[0] == "label" and args[1] == "list":
            return json.dumps([{"name": n} for n in self.labels])
        if args[0] == "label":
            self.labels.append(args[2])
            return ""
        raise AssertionError(f"unexpected gh call {args}")


def test_apply_creates_only_what_is_missing() -> None:
    gh = FakeGh(labels=["user-report", "area:today"])
    created = M.apply_plan(KEYS, gh)
    assert created == ["label needs-triage", "label area:settings.feedback"]
    assert not any(c[0] == "api" for c in gh.calls)
    assert M.apply_plan(KEYS, gh) == []
