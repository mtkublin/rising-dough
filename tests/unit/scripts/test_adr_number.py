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
