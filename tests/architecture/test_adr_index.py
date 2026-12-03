# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""G14: ADR index guard (Q-051; ADR-0130 section 10).

Rules (one violation per finding, keyed by the offending file):

* ``duplicate-number``: two ADR files share a number (0105 and 0121 are grandfathered, not renumbered);
* ``number-gap``: a number is missing from the sequence (0044 is grandfathered);
* ``not-in-index``: an ADR file has no row in ``docs/adr/README.md``;
* ``dead-link``: an index link does not resolve to a file;
* ``index-unsorted``: index rows are not in ascending number order;
* ``no-status``: the ADR has no ``Status`` line;
* ``draft-on-main``: a numberless draft ``NNNN-<slug>.md`` exists on ``main`` (numbers are assigned at merge, ADR-NNNN).

Draft ADRs are named ``NNNN-<slug>.md`` (literal ``NNNN``): exempt from the number, gap and duplicate checks, but
they still need a Status line and an index row whose number cell is ``NNNN`` linking the file.

The grandfathered sets below (``GRANDFATHERED_DUPLICATES``, ``GRANDFATHERED_GAPS``) are the only exceptions; there
is no allowlist file (T-Q245 deleted ``adr_index.toml``): any other violation fails the test.
"""

from __future__ import annotations

import os
import re
from collections import Counter

from tests.architecture._ratchet import REPO_ROOT, Violation

# Not renumbered, because renumbering would break references (ADR-0130 section 10; OQ-23 default).
GRANDFATHERED_DUPLICATES = frozenset({"0105", "0121"})
GRANDFATHERED_GAPS = frozenset({44})
DRAFT = "NNNN"
ADR_DIR = REPO_ROOT / "docs" / "adr"
FILE = re.compile(r"^(\d{4}|NNNN)-.+\.md$")
ROW = re.compile(r"^\|\s*(\d{4}|NNNN)\s*\|.*?\(([^)]+\.md)\)")
STATUS = re.compile(r"^-?\s*\**Status\**\s*:", re.I | re.M)
STATUS_LINE = re.compile(r"^.*status.*$", re.I | re.M)
STATUS_FORMAT = re.compile(r"^- \*\*Status\*\*: (Accepted|Proposed|Superseded|Deprecated)\b")
TEACH = (
    "G14 ADR index: every ADR needs a unique number, a Status line and a row in docs/adr/README.md with a working "
    "link, in ascending order. 0105 and 0121 are grandfathered duplicates (ADR-0130 section 10; Q-051)."
)


def scan(files: dict[str, str], readme: str, *, on_main: bool = False) -> list[Violation]:
    """``files``: ADR file name -> text. ``readme``: text of the index."""
    rel = "docs/adr/"
    found: list[Violation] = []
    numbers = Counter(
        m.group(1) for name in files if (m := FILE.match(name)) and m.group(1) != DRAFT
    )
    for number, n in sorted(numbers.items()):
        if n > 1 and number not in GRANDFATHERED_DUPLICATES:
            found.append(Violation(f"{rel}{number}", 0, "duplicate-number", f"{n} files"))
    present = sorted(int(n) for n in numbers)
    exempt = GRANDFATHERED_GAPS
    gaps = set(range(1, present[-1] + 1)) - set(present) - exempt if present else set()
    for missing in sorted(gaps):
        found.append(Violation(f"{rel}{missing:04d}", 0, "number-gap", "missing number"))
    rows = [(m.group(1), m.group(2)) for line in readme.splitlines() if (m := ROW.match(line))]
    indexed = {link for _n, link in rows}
    for name, text in sorted(files.items()):
        if not FILE.match(name):
            continue
        if name not in indexed:
            found.append(Violation(rel + name, 0, "not-in-index", name))
        if not STATUS.search(text):
            found.append(Violation(rel + name, 0, "no-status", name))
        elif (first := STATUS_LINE.search(text)) and not STATUS_FORMAT.match(first.group(0)):
            found.append(Violation(rel + name, 0, "status-format", first.group(0)))
        if on_main and name.startswith(DRAFT):
            found.append(
                Violation(rel + name, 0, "draft-on-main", "run `just adr-number` before merge")
            )
    for _n, link in rows:
        if link not in files:
            found.append(Violation(f"{rel}README.md", 0, "dead-link", link))
    order = [n for n, _l in rows if n != DRAFT]
    if order != sorted(order):
        found.append(Violation(f"{rel}README.md", 0, "index-unsorted", "rows not ascending"))
    return found


def collect() -> list[Violation]:
    files = {
        p.name: p.read_text(encoding="utf-8") for p in ADR_DIR.glob("*.md") if p.name != "README.md"
    }
    on_main = os.environ.get("GITHUB_REF") == "refs/heads/main"
    return scan(files, (ADR_DIR / "README.md").read_text(encoding="utf-8"), on_main=on_main)


def test_adr_index_has_no_violations() -> None:
    found = collect()
    assert not found, TEACH + "\n" + "\n".join(f"{v.path}: {v.rule} ({v.detail})" for v in found)


def test_adr_index_detects_fixture_violations() -> None:
    files = {
        "0001-a.md": "- **Status**: Accepted\n",
        "0001-b.md": "no status\n",
        "0003-c.md": "Status: x\n",
    }
    readme = "| 0003 | [C](0003-c.md) |\n| 0001 | [A](0001-a.md) |\n| 0002 | [X](0002-x.md) |\n"
    rules = {v.rule for v in scan(files, readme)}
    assert rules == {
        "status-format",
        "duplicate-number",
        "number-gap",
        "not-in-index",
        "no-status",
        "dead-link",
        "index-unsorted",
    }


def test_adr_index_accepts_grandfathered_duplicate_and_gap() -> None:
    files = {
        "0043-a.md": "- **Status**: Accepted\n",
        "0045-b.md": "- **Status**: Accepted\n",
        "0105-a.md": "- **Status**: Accepted\n",
        "0105-b.md": "- **Status**: Accepted\n",
    }
    readme = "".join(f"| {n} | [T]({f}) |\n" for n, f in sorted((f[:4], f) for f in files))
    found = scan(files, readme)
    assert "duplicate-number" not in {v.rule for v in found}
    assert "docs/adr/0044" not in {v.path for v in found}


def test_adr_index_accepts_numberless_draft_off_main() -> None:
    files = {"0001-a.md": "- **Status**: Accepted\n", "NNNN-d.md": "- **Status**: Proposed\n"}
    readme = "| 0001 | [A](0001-a.md) |\n| NNNN | [D](NNNN-d.md) |\n"
    assert scan(files, readme) == []


def test_adr_index_draft_needs_status_and_row_and_fails_on_main() -> None:
    files = {"0001-a.md": "- **Status**: Accepted\n", "NNNN-d.md": "no status\n"}
    readme = "| 0001 | [A](0001-a.md) |\n"
    off = {(v.rule, v.path) for v in scan(files, readme)}
    assert off == {("not-in-index", "docs/adr/NNNN-d.md"), ("no-status", "docs/adr/NNNN-d.md")}
    on = {v.rule for v in scan(files, readme, on_main=True)}
    assert "draft-on-main" in on


def test_adr_status_format_reports_exact_violation() -> None:
    readme = "| 0001 | [A](0001-a.md) |\n"
    bad = {"0001-a.md": "# T\n\n**Status**: accepted (2026-10-27)\n"}
    found = scan(bad, readme)
    assert [(v.path, v.rule, v.detail) for v in found] == [
        ("docs/adr/0001-a.md", "status-format", "**Status**: accepted (2026-10-27)")
    ]
    for ok in (
        "- **Status**: Accepted",
        "- **Status**: Superseded by ADR-0107 (2026-11-25)",
        "- **Status**: Proposed",
    ):
        assert scan({"0001-a.md": f"# T\n\n{ok}\n"}, readme) == []
    assert scan({"0001-a.md": "- **Status**: accepted\n"}, readme)[0].rule == "status-format"
    assert scan({"0001-a.md": "- **Status**: Draft\n"}, readme)[0].rule == "status-format"
