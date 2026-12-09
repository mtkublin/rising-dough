"""adr_number: next number and reference rewriting (ADR-NNNN)."""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path
from types import ModuleType

import pytest

from tests.conftest import GIT_LOCAL_ENV_VARS, clear_git_local_env


def _load() -> ModuleType:
    path = Path(__file__).resolve().parents[3] / "scripts" / "adr_number.py"
    spec = importlib.util.spec_from_file_location("adr_number", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


M = _load()


def test_next_number_is_max_plus_one() -> None:
    assert M.next_number({1, 5, 155}) == 156
    assert M.next_number(set()) == 1


def test_numbers_in_ignores_drafts_and_readme() -> None:
    names = ["docs/adr/0155-a.md", "docs/adr/NNNN-d.md", "docs/adr/README.md", "docs/adr/0007-x.md"]
    assert M.numbers_in(names) == {155, 7}


def test_plan_gives_consecutive_numbers() -> None:
    assert M.plan(["NNNN-b.md", "NNNN-a.md"], {155}) == [("NNNN-a.md", 156), ("NNNN-b.md", 157)]


def test_rewrite_replaces_title_link_and_row_cell() -> None:
    text = (
        "# ADR-NNNN: T\n"
        "| NNNN | [T](NNNN-docs-structure.md) (amends ADR-0150) |\n"
        "See ADR-NNNN and NNNN-docs-structure.md; keep NNNN-<slug>.md and NNNN alone.\n"
    )
    assert M.rewrite(text, "NNNN", "0157") == (
        "# ADR-0157: T\n"
        "| 0157 | [T](0157-docs-structure.md) (amends ADR-0150) |\n"
        "See ADR-0157 and 0157-docs-structure.md; keep NNNN-<slug>.md and NNNN alone.\n"
    )


README_TEXT = "| 0155 | [A](0155-a.md) |\n| NNNN | [D](NNNN-d.md) |\n| 0156 | [B](0156-b.md) |\n"


def test_sort_index_row_places_the_row_in_numeric_order() -> None:
    text = M.rewrite(README_TEXT, "NNNN", "0157")
    assert M.sort_index_row(text, "0157") == (
        "| 0155 | [A](0155-a.md) |\n| 0156 | [B](0156-b.md) |\n| 0157 | [D](0157-d.md) |\n"
    )
    early = "| 0153 | [A](0153-a.md) |\n| 0156 | [B](0156-b.md) |\n| 0155 | [D](0155-d.md) |\n"
    assert M.sort_index_row(early, "0155").splitlines()[1] == "| 0155 | [D](0155-d.md) |"


def test_single_draft_rewrites_every_tracked_file_kind() -> None:
    files = {
        "justfile": "# Gate (ADR-NNNN docs-diet draft)\n",
        ".rgignore": "# see ADR-NNNN\n",
        "docs/design/x.md": "ADR-NNNN\n",
        "docs/adr/README.md": README_TEXT,
        "docs/adr/NNNN-d.md": "# ADR-NNNN: D\n",
        "scripts/adr_number.py": "ADR-NNNN\n",
    }
    renames, texts, ambiguous = M.apply(files, [("NNNN-d.md", 157)])
    assert renames == {"docs/adr/NNNN-d.md": "docs/adr/0157-d.md"}
    assert ambiguous == []
    assert texts["justfile"] == "# Gate (ADR-0157 docs-diet draft)\n"
    assert texts[".rgignore"] == "# see ADR-0157\n"
    assert texts["docs/adr/0157-d.md"] == "# ADR-0157: D\n"
    assert texts["docs/adr/README.md"].splitlines()[2] == "| 0157 | [D](0157-d.md) |"
    assert set(texts) == {"justfile", ".rgignore", "docs/adr/0157-d.md", "docs/adr/README.md"}


def test_single_draft_leaves_test_fixtures_unchanged_and_numbers_the_heading() -> None:
    files = {
        "tests/unit/fixture_file.py": 'PATH = "docs/adr/NNNN-x.md"\n',
        "docs/x.md": "see docs/adr/NNNN-x.md\n",
        "docs/adr/NNNN-x.md": "# ADR-NNNN: X\n",
    }
    renames, texts, ambiguous = M.apply(files, [("NNNN-x.md", 4)])
    assert renames == {"docs/adr/NNNN-x.md": "docs/adr/0004-x.md"}
    assert "tests/unit/fixture_file.py" not in texts
    assert texts["docs/x.md"] == "see docs/adr/0004-x.md\n"
    assert texts["docs/adr/0004-x.md"] == "# ADR-0004: X\n"
    assert ambiguous == []


def test_several_drafts_keep_bare_references_scoped_and_report_ambiguous() -> None:
    files = {
        "docs/adr/NNNN-a.md": "# ADR-NNNN: A\nsee NNNN-b.md\n",
        "docs/adr/NNNN-b.md": "# ADR-NNNN: B\n",
        "tests/x.py": "# ADR-NNNN and NNNN-a.md\n",
        "docs/y.md": "# ADR-NNNN elsewhere\n",
        "docs/adr/README.md": "| 0100 | [Z](0100-z.md) |\n| NNNN | [B](NNNN-b.md) |\n"
        "| NNNN | [A](NNNN-a.md) |\n",
    }
    steps = [("NNNN-a.md", 101), ("NNNN-b.md", 102)]
    _, texts, ambiguous = M.apply(files, steps)
    assert texts["docs/adr/0101-a.md"] == "# ADR-0101: A\nsee 0102-b.md\n"
    assert texts["docs/adr/0102-b.md"] == "# ADR-0102: B\n"
    assert "tests/x.py" not in texts
    assert ambiguous == ["docs/y.md"]
    assert texts["docs/adr/README.md"].splitlines() == [
        "| 0100 | [Z](0100-z.md) |",
        "| 0101 | [A](0101-a.md) |",
        "| 0102 | [B](0102-b.md) |",
    ]


# --- move / renumber on a throwaway repository -------------------------------------------------

_FILES = {
    "CLAUDE.md": "See [b](docs/adr/0002-b.md) and ADR-0002.\n",
    "docs/requirements.md": "# Req\n",
    "docs/plans/p.md": "[b](../adr/0002-b.md#why) text docs/adr/0002-b.md; [x](https://h/0002-b.md)\n",
    "docs/plans/sub/q.md": "[b](../../adr/0002-b.md)\n",
    "docs/design/d.md": "[b](../adr/0002-b.md)\n",
    "src/x.py": 'PATH = "docs/adr/0002-b.md"\n',
    "docs/adr/0001-a.md": "# ADR-0001\n- **Status**: Accepted\n[b](0002-b.md) [p](../plans/p.md)\n",
    "docs/adr/0002-b.md": (
        "# ADR-0002\n- **Status**: Accepted\n[a](0001-a.md#s) [r](../requirements.md) ADR-0002\n"
    ),
    "docs/adr/0003-c.md": "# ADR-0003\n- **Status**: Accepted\n[b](0002-b.md)\n",
    "docs/adr/README.md": (
        "# ADRs\n\n| # | Title |\n|---|-------|\n"
        "| 0001 | [A](0001-a.md) |\n| 0002 | [B](0002-b.md) |\n| 0003 | [C](0003-c.md) |\n"
    ),
}


def _run(*args: str) -> None:
    subprocess.run(["git", *args], check=True, capture_output=True)  # noqa: S603, S607


def _repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    for rel, text in _FILES.items():
        f = tmp_path / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text, encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    _run("init", "-q")
    _run("add", "-A")
    return tmp_path


def _read(root: Path, rel: str) -> str:
    return (root / rel).read_text(encoding="utf-8")


def test_move_rewrites_inbound_outbound_links_and_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch)
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    assert not (root / "docs/adr/0002-b.md").exists()
    assert _read(root, "docs/adr/historical/0002-b.md") == (
        "# ADR-0002\n- **Status**: Accepted\n"
        "[a](../0001-a.md#s) [r](../../requirements.md) ADR-0002\n"
    )
    assert _read(root, "docs/adr/0001-a.md").splitlines()[2] == (
        "[b](historical/0002-b.md) [p](../plans/p.md)"
    )
    assert "(historical/0002-b.md)" in _read(root, "docs/adr/0003-c.md")
    assert _read(root, "CLAUDE.md") == "See [b](docs/adr/historical/0002-b.md) and ADR-0002.\n"
    assert _read(root, "docs/plans/p.md") == (
        "[b](../adr/historical/0002-b.md#why) text docs/adr/historical/0002-b.md; "
        "[x](https://h/0002-b.md)\n"
    )
    assert _read(root, "docs/plans/sub/q.md") == "[b](../../adr/historical/0002-b.md)\n"
    assert _read(root, "src/x.py") == 'PATH = "docs/adr/historical/0002-b.md"\n'
    assert _read(root, "docs/design/d.md") == _FILES["docs/design/d.md"]
    assert _read(root, "docs/adr/README.md") == (
        "# ADRs\n\n| # | Title |\n|---|-------|\n"
        "| 0001 | [A](0001-a.md) |\n| 0003 | [C](0003-c.md) |\n\n"
        "## Historical\n\n| # | Title |\n|---|-------|\n"
        "| 0002 | [B](historical/0002-b.md) |\n"
    )


def test_move_is_idempotent_and_dry_run_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path, monkeypatch)
    assert M.main(["move", "0002-b", "--to", "historical", "--dry-run"]) == 0
    out = capsys.readouterr().out
    assert "docs/adr/0002-b.md -> docs/adr/historical/0002-b.md" in out
    assert "rewrite docs/plans/p.md" in out
    assert _read(root, "CLAUDE.md") == _FILES["CLAUDE.md"]
    assert (root / "docs/adr/0002-b.md").exists()
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    _run("add", "-A")
    rels = [rel for rel in _FILES if rel != "docs/adr/0002-b.md"]
    rels.append("docs/adr/historical/0002-b.md")
    before = {rel: _read(root, rel) for rel in rels}
    capsys.readouterr()
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    assert capsys.readouterr().out == "already historical: 0002-b\n"
    assert {rel: _read(root, rel) for rel in rels} == before


def test_move_keeps_historical_table_sorted(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch)
    assert M.main(["move", "0003-c", "--to", "historical"]) == 0
    _run("add", "-A")
    assert M.main(["move", "0001-a", "0002-b", "--to", "historical"]) == 0
    readme = _read(root, "docs/adr/README.md")
    head, hist = readme.split("## Historical")
    assert [ln[2:6] for ln in head.splitlines() if ln.startswith("| 0")] == []
    assert [ln[2:6] for ln in hist.splitlines() if ln.startswith("| 0")] == [
        "0001",
        "0002",
        "0003",
    ]
    assert M.main(["move", "9999-nope", "--to", "historical"]) == 2


def test_renumber_renames_file_links_row_and_reports_bare_mentions(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = _repo(tmp_path, monkeypatch)
    assert M.main(["renumber", "0002-b", "7"]) == 0
    out = capsys.readouterr().out
    assert "docs/adr/0002-b.md -> docs/adr/0007-b.md" in out
    assert "UNCHANGED bare ADR-0002 (may name another ADR): CLAUDE.md:1" in out
    assert not (root / "docs/adr/0002-b.md").exists()
    assert _read(root, "docs/adr/0007-b.md").startswith("# ADR-0007\n")
    assert _read(root, "docs/adr/0007-b.md").endswith("ADR-0007\n")
    assert _read(root, "CLAUDE.md") == "See [b](docs/adr/0007-b.md) and ADR-0002.\n"
    assert _read(root, "docs/plans/sub/q.md") == "[b](../../adr/0007-b.md)\n"
    assert _read(root, "docs/adr/README.md").splitlines()[4:] == [
        "| 0001 | [A](0001-a.md) |",
        "| 0003 | [C](0003-c.md) |",
        "| 0007 | [B](0007-b.md) |",
    ]
    assert M.main(["renumber", "0002-b", "7"]) == 2


def test_renumber_link_text_names_this_adr_only() -> None:
    files = {
        "docs/adr/0105-a.md": "# ADR-0105\n",
        "docs/adr/0105-b.md": "# ADR-0105\n",
        "docs/x.md": "[ADR-0105](adr/0105-b.md) and [ADR-0105](adr/0105-a.md) and ADR-0105\n",
    }
    renames, texts, kept = M.apply_renumber(files, "0105-b", 158)
    assert renames == {"docs/adr/0105-b.md": "docs/adr/0158-b.md"}
    assert texts["docs/x.md"] == (
        "[ADR-0158](adr/0158-b.md) and [ADR-0105](adr/0105-a.md) and ADR-0105\n"
    )
    assert texts["docs/adr/0158-b.md"] == "# ADR-0158\n"
    assert "docs/adr/0105-a.md" not in texts
    assert kept == [("docs/adr/0105-a.md", 1), ("docs/x.md", 1)]


def test_move_rewrites_outbound_links_to_other_adrs_and_docs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch)
    f = root / "docs/adr/0002-b.md"
    f.write_text(
        "# ADR-0002\n[x](0001-record-architecture-decisions.md) [y](../requirements.md)\n",
        encoding="utf-8",
    )
    _run("add", "-A")
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    assert _read(root, "docs/adr/historical/0002-b.md") == (
        "# ADR-0002\n[x](../0001-record-architecture-decisions.md) [y](../../requirements.md)\n"
    )


def test_move_rerun_repairs_links_left_by_a_partial_run(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch)
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    stale = root / "docs/late.md"
    stale.parent.mkdir(parents=True, exist_ok=True)
    stale.write_text("[b](adr/0002-b.md#why) docs/adr/0002-b.md\n", encoding="utf-8")
    _run("add", "-A")
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    assert _read(root, "docs/late.md") == (
        "[b](adr/historical/0002-b.md#why) docs/adr/historical/0002-b.md\n"
    )
    _run("add", "-A")
    before = _read(root, "docs/adr/README.md")
    assert M.main(["move", "0002-b", "--to", "historical"]) == 0
    assert _read(root, "docs/late.md").count("historical") == 2
    assert _read(root, "docs/adr/README.md") == before


def test_numbered_drafts_land_in_main_table_not_historical() -> None:
    readme = (
        "| # | Title |\n|---|---|\n"
        "| 0001 | [A](0001-a.md) |\n| NNNN | [D](NNNN-d.md) |\n| NNNN | [E](NNNN-e.md) |\n\n"
        "## Historical\n\n| # | Title |\n|---|---|\n| 0002 | [B](historical/0002-b.md) |\n"
    )
    files = {
        "docs/adr/README.md": readme,
        "docs/adr/NNNN-d.md": "# ADR-NNNN\n",
        "docs/adr/NNNN-e.md": "# ADR-NNNN\n",
    }
    _, texts, ambiguous = M.apply(files, [("NNNN-d.md", 3), ("NNNN-e.md", 4)])
    assert ambiguous == []
    main_tbl, hist = texts["docs/adr/README.md"].split("## Historical")
    assert [ln[:6] for ln in main_tbl.splitlines() if ln.startswith("| 0")] == [
        "| 0001",
        "| 0003",
        "| 0004",
    ]
    assert [ln[:6] for ln in hist.splitlines() if ln.startswith("| 0")] == ["| 0002"]


def test_untracked_draft_is_renamed_without_git_mv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = _repo(tmp_path, monkeypatch)
    (root / "docs/adr/NNNN-new.md").write_text("# ADR-NNNN: New\n", encoding="utf-8")
    assert M.main([]) == 0
    assert not (root / "docs/adr/NNNN-new.md").exists()
    assert (root / "docs/adr/0004-new.md").read_text(encoding="utf-8") == "# ADR-0004: New\n"


def test_scratch_repo_ignores_a_hook_exported_index(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """#411: under a hook, GIT_INDEX_FILE/GIT_DIR point at the real repo; the suite drops them."""
    real_index = tmp_path / "real-index"
    monkeypatch.setenv("GIT_INDEX_FILE", str(real_index))
    monkeypatch.setenv("GIT_DIR", str(tmp_path / "real.git"))
    clear_git_local_env(monkeypatch)
    root = _repo(tmp_path / "scratch", monkeypatch)
    assert not real_index.exists()
    assert not (tmp_path / "real.git").exists()
    assert (root / ".git" / "index").is_file()


def test_cleared_variables_cover_git() -> None:
    """Every repo-local variable the installed git knows is cleared (older gits list one more)."""
    out = subprocess.run(
        ["git", "rev-parse", "--local-env-vars"],  # noqa: S607 - git on PATH, as in the hooks
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert set(out.split()) <= set(GIT_LOCAL_ENV_VARS)
