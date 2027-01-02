"""Release check: the tag's notes exist and name the tours changed since the previous tag."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location(
    "check_release_notes_rel", ROOT / "scripts/ci/check_release_notes.py"
)
assert _spec is not None and _spec.loader is not None
mod = importlib.util.module_from_spec(_spec)
sys.modules["check_release_notes_rel"] = mod
_spec.loader.exec_module(mod)

DOMAIN = ROOT / "src/budget_planner/domain/release_notes.py"


def _notes(version: str, tours: str) -> str:
    return (
        f'[[release]]\nversion = "{version}"\n[[release.entry]]\n'
        f'title = "T"\nbody = "B"\ntours = [{tours}]\n'
    )


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(  # noqa: S603  # fixed argv, temp repo
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", *args],  # noqa: S607  # git on PATH
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout


def _commit(repo: Path, tag: str, tours: dict[str, str], notes: str | None) -> None:
    src = repo / "src/budget_planner"
    (src / "domain").mkdir(parents=True, exist_ok=True)
    (src / "domain/release_notes.py").write_text(DOMAIN.read_text(encoding="utf-8"))
    (src / "domain/guide.py").write_text("# stub\n")
    (src / "tours.json").write_text(json.dumps(tours))
    notes_file = src / "release_notes.toml"
    if notes is None:
        notes_file.unlink(missing_ok=True)
    else:
        notes_file.write_text(notes)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "--allow-empty", "-m", tag)
    _git(repo, "tag", tag)


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    _git(tmp_path, "init", "-q")
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(
        mod,
        "_tour_lines",
        lambda root: json.loads((root / "src/budget_planner/tours.json").read_text()),
    )
    return tmp_path


def test_minor_without_entry_fails(repo: Path) -> None:
    _commit(repo, "v1.0.0", {}, None)
    _commit(repo, "v1.1.0", {}, _notes("1.0.5", ""))
    ok, msg = mod.run_release("v1.1.0", None)
    assert not ok
    assert "no entry for 1.1.0" in msg


def test_changed_tour_named_passes(repo: Path) -> None:
    _commit(repo, "v1.0.0", {"/a": "x"}, None)
    _commit(repo, "v1.1.0", {"/a": "y", "/b": "z"}, _notes("1.1.0", '"/a", "/b"'))
    ok, msg = mod.run_release("v1.1.0", None)
    assert ok, msg
    assert "2 changed tour(s)" in msg


def test_changed_tour_missing_fails(repo: Path) -> None:
    _commit(repo, "v1.0.0", {"/a": "x"}, None)
    _commit(repo, "v1.1.0", {"/a": "y", "/b": "z"}, _notes("1.1.0", '"/a"'))
    ok, msg = mod.run_release("v1.1.0", None)
    assert not ok
    assert "  /b" in msg
    assert "  /a" not in msg


def test_patch_without_entry_passes(repo: Path) -> None:
    _commit(repo, "v1.1.0", {"/a": "x"}, _notes("1.1.0", '"/a"'))
    _commit(repo, "v1.1.1", {"/a": "x"}, _notes("1.1.0", '"/a"'))
    ok, msg = mod.run_release("v1.1.1", None)
    assert ok, msg


def test_head_option_reads_commit_without_tag(repo: Path) -> None:
    _commit(repo, "v1.0.0", {}, None)
    _commit(repo, "v1.1.0", {"/a": "x"}, _notes("1.2.0", '"/a"'))
    sha = _git(repo, "rev-parse", "HEAD").strip()
    ok, msg = mod.run_release("v1.2.0", sha)
    assert ok, msg
