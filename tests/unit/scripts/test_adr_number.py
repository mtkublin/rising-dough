"""adr_number: next number and reference rewriting (ADR-NNNN)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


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


def test_several_drafts_keep_bare_references_scoped_and_report_ambiguous() -> None:
    files = {
        "docs/adr/NNNN-a.md": "# ADR-NNNN: A\nsee NNNN-b.md\n",
        "docs/adr/NNNN-b.md": "# ADR-NNNN: B\n",
        "tests/x.py": "# ADR-NNNN and NNNN-a.md\n",
        "docs/adr/README.md": "| 0100 | [Z](0100-z.md) |\n| NNNN | [B](NNNN-b.md) |\n"
        "| NNNN | [A](NNNN-a.md) |\n",
    }
    steps = [("NNNN-a.md", 101), ("NNNN-b.md", 102)]
    _, texts, ambiguous = M.apply(files, steps)
    assert texts["docs/adr/0101-a.md"] == "# ADR-0101: A\nsee 0102-b.md\n"
    assert texts["docs/adr/0102-b.md"] == "# ADR-0102: B\n"
    assert texts["tests/x.py"] == "# ADR-NNNN and 0101-a.md\n"
    assert ambiguous == ["tests/x.py"]
    assert texts["docs/adr/README.md"].splitlines() == [
        "| 0100 | [Z](0100-z.md) |",
        "| 0101 | [A](0101-a.md) |",
        "| 0102 | [B](0102-b.md) |",
    ]
