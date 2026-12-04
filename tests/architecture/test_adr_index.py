# Guard docstrings and teaching messages are prose; long lines are intentional.
# ruff: noqa: E501
"""G14: ADR index guard (Q-051; ADR-0130 section 10).

Rules (one violation per finding, keyed by the offending file):

* ``duplicate-number``: two ADR files share a number (counted over ``docs/adr/`` and ``docs/adr/historical/`` together);
* ``number-gap``: a number is missing from the combined sequence of both directories (0044 never existed and is the one exemption);
* ``not-in-index``: an ADR file has no row in ``docs/adr/README.md`` (``docs/adr/historical/*.md`` need a row in the ``## Historical`` table linking ``historical/<file>``, the others one above it);
* ``dead-link``: an index link does not resolve to a file;
* ``duplicate-row``: one ADR file is linked by more than one index row (across both tables);
* ``index-unsorted``: index rows are not in ascending number order (each table on its own);
* ``no-status``: the ADR has no ``Status`` line;
* ``draft-on-main``: a numberless draft ``NNNN-<slug>.md`` exists on ``main`` (numbers are assigned at merge, ADR-NNNN).

Draft ADRs are named ``NNNN-<slug>.md`` (literal ``NNNN``): exempt from the number, gap and duplicate checks, but
they still need a Status line and an index row whose number cell is ``NNNN`` linking the file.

``GRANDFATHERED_GAPS`` is the only exception; there is no allowlist file (T-Q245 deleted ``adr_index.toml``):
any other violation fails the test. ``scripts/adr_number.py`` assigns, moves and renumbers (T-DD11).
"""

from __future__ import annotations

import os
import re
from collections import Counter

from tests.architecture._ratchet import REPO_ROOT, Violation

# 0044 was never written (T-DD11 triage: leave unused; ADR-0130 section 10). 0155 is reserved by the
# unmerged design-workflow branch (docs(ADR-0155)); delete it from this set once that ADR is on main.
GRANDFATHERED_GAPS = frozenset({44, 155})
HISTORICAL_DIR = "historical"
HISTORICAL_HEADING = "## Historical"
DRAFT = "NNNN"
ADR_DIR = REPO_ROOT / "docs" / "adr"
FILE = re.compile(r"^(\d{4}|NNNN)-.+\.md$")
ROW = re.compile(r"^\|\s*(\d{4}|NNNN)\s*\|.*?\(([^)]+\.md)\)")
STATUS = re.compile(r"^-?\s*\**Status\**\s*:", re.I | re.M)
STATUS_LINE = re.compile(r"^[ \t]*-?[ \t]*\**Status\**[ \t]*:.*$", re.I | re.M)
STATUS_FORMAT = re.compile(r"^- \*\*Status\*\*: (Accepted|Proposed|Superseded|Deprecated)\b")
TEACH = (
    "G14 ADR index: every ADR needs a unique number, a Status line and a row in docs/adr/README.md with a working "
    "link, in ascending order. Moved ADRs live in docs/adr/historical/ with a row under '## Historical' (ADR-0130 section 10; Q-051)."
)


def _rows(text: str) -> list[tuple[str, str]]:
    return [(m.group(1), m.group(2)) for line in text.splitlines() if (m := ROW.match(line))]


def _file_findings(
    prefix: str, group: dict[str, str], links: set[str], *, on_main: bool
) -> list[Violation]:
    found: list[Violation] = []
    for name, text in sorted(group.items()):
        if not FILE.match(name):
            continue
        path = f"docs/adr/{prefix}{name}"
        if f"{prefix}{name}" not in links:
            found.append(Violation(path, 0, "not-in-index", f"{prefix}{name}"))
        if not STATUS.search(text):
            found.append(Violation(path, 0, "no-status", name))
        elif (first := STATUS_LINE.search(text)) and not STATUS_FORMAT.match(first.group(0)):
            found.append(Violation(path, 0, "status-format", first.group(0)))
        if on_main and name.startswith(DRAFT):
            found.append(Violation(path, 0, "draft-on-main", "run `just adr-number` before merge"))
    return found


def _number_findings(names: list[str]) -> list[Violation]:
    found: list[Violation] = []
    numbers = Counter(
        m.group(1) for name in names if (m := FILE.match(name)) and m.group(1) != DRAFT
    )
    for number, n in sorted(numbers.items()):
        if n > 1:
            found.append(Violation(f"docs/adr/{number}", 0, "duplicate-number", f"{n} files"))
    present = sorted(int(n) for n in numbers)
    gaps = set(range(1, present[-1] + 1)) - set(present) - GRANDFATHERED_GAPS if present else set()
    found += [
        Violation(f"docs/adr/{g:04d}", 0, "number-gap", "missing number") for g in sorted(gaps)
    ]
    found += [
        Violation(
            f"docs/adr/{g:04d}",
            0,
            "stale-grandfathered-gap",
            f"ADR-{g:04d} exists now: delete it from GRANDFATHERED_GAPS",
        )
        for g in sorted(GRANDFATHERED_GAPS & set(present))
    ]
    return found


def scan(
    files: dict[str, str],
    readme: str,
    *,
    on_main: bool = False,
    historical: dict[str, str] | None = None,
) -> list[Violation]:
    """``files``: ADR file name -> text; ``historical``: same for ``docs/adr/historical/``; ``readme``: the index."""
    hist = historical or {}
    found = _number_findings([*files, *hist])
    head, _sep, tail = readme.partition(HISTORICAL_HEADING + "\n")
    main_rows, hist_rows = _rows(head), _rows(tail)
    indexed = {link for _n, link in main_rows}
    indexed_hist = {link for _n, link in hist_rows}
    found += _file_findings("", files, indexed, on_main=on_main)
    found += _file_findings(f"{HISTORICAL_DIR}/", hist, indexed_hist, on_main=on_main)
    known = set(files) | {f"{HISTORICAL_DIR}/{n}" for n in hist}
    for _n, link in [*main_rows, *hist_rows]:
        if link not in known or link.startswith(f"{HISTORICAL_DIR}/") != (link in indexed_hist):
            found.append(Violation("docs/adr/README.md", 0, "dead-link", link))
    for link, n in sorted(Counter(link for _n, link in [*main_rows, *hist_rows]).items()):
        if n > 1:
            found.append(Violation("docs/adr/README.md", 0, "duplicate-row", f"{link} x{n}"))
    for rows in (main_rows, hist_rows):
        order = [n for n, _l in rows if n != DRAFT]
        if order != sorted(order):
            found.append(Violation("docs/adr/README.md", 0, "index-unsorted", "rows not ascending"))
    return found


def collect() -> list[Violation]:
    files = {
        p.name: p.read_text(encoding="utf-8") for p in ADR_DIR.glob("*.md") if p.name != "README.md"
    }
    historical = {
        p.name: p.read_text(encoding="utf-8") for p in (ADR_DIR / HISTORICAL_DIR).glob("*.md")
    }
    on_main = os.environ.get("GITHUB_REF") == "refs/heads/main"
    return scan(
        files,
        (ADR_DIR / "README.md").read_text(encoding="utf-8"),
        on_main=on_main,
        historical=historical,
    )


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


def test_adr_index_flags_duplicate_across_dirs_and_accepts_the_44_gap() -> None:
    ok = "- **Status**: Accepted\n"
    files = {f"{n:04d}-x.md": ok for n in [*range(1, 44), 45, 46]}
    readme = "".join(f"| {n} | [T]({f}) |\n" for n, f in sorted((f[:4], f) for f in files))
    assert scan(files, readme) == []
    files["0105-a.md"] = ok
    hist = {"0105-b.md": ok}
    readme += "| 0105 | [T](0105-a.md) |\n\n## Historical\n\n| 0105 | [T](historical/0105-b.md) |\n"
    found = {(v.path, v.rule, v.detail) for v in scan(files, readme, historical=hist)}
    assert ("docs/adr/0105", "duplicate-number", "2 files") in found
    assert {r for _p, r, _d in found} >= {"duplicate-number", "number-gap"}


def test_adr_index_historical_table_rules() -> None:
    ok = "- **Status**: Superseded by ADR-0002\n"
    files = {"0002-b.md": "- **Status**: Accepted\n"}
    hist = {"0001-a.md": ok}
    readme = "| 0002 | [B](0002-b.md) |\n\n## Historical\n\n| 0001 | [A](historical/0001-a.md) |\n"
    assert scan(files, readme, historical=hist) == []
    # Moved file indexed only in the main table with a bare link: dead link plus not-in-index.
    bad = "| 0001 | [A](0001-a.md) |\n| 0002 | [B](0002-b.md) |\n"
    found = {(v.path, v.rule) for v in scan(files, bad, historical=hist)}
    assert found == {
        ("docs/adr/historical/0001-a.md", "not-in-index"),
        ("docs/adr/README.md", "dead-link"),
    }
    # A main-dir file listed under Historical is a dead link too; unsorted historical rows flagged.
    hist2 = {"0001-a.md": ok, "0003-c.md": ok}
    unsorted = (
        "| 0002 | [B](0002-b.md) |\n\n## Historical\n\n"
        "| 0003 | [C](historical/0003-c.md) |\n| 0001 | [A](historical/0001-a.md) |\n"
    )
    assert {v.rule for v in scan(files, unsorted, historical=hist2)} == {"index-unsorted"}
    misplaced = (
        "\n## Historical\n\n| 0001 | [A](historical/0001-a.md) |\n| 0002 | [B](0002-b.md) |\n"
    )
    found3 = {(v.path, v.rule) for v in scan(files, misplaced, historical=hist)}
    assert found3 == {("docs/adr/README.md", "dead-link"), ("docs/adr/0002-b.md", "not-in-index")}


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


def test_adr_index_flags_stale_grandfathered_gap() -> None:
    ok = "- **Status**: Accepted\n"
    files = {f"{n:04d}-x.md": ok for n in [*range(1, 44), *range(45, 156)]}
    readme = "".join(f"| {n} | [T]({f}) |\n" for n, f in sorted((f[:4], f) for f in files))
    assert [(v.path, v.rule, v.detail) for v in scan(files, readme)] == [
        (
            "docs/adr/0155",
            "stale-grandfathered-gap",
            "ADR-0155 exists now: delete it from GRANDFATHERED_GAPS",
        )
    ]


def test_adr_title_containing_status_is_not_a_status_line() -> None:
    readme = "| 0001 | [A](0001-a.md) |\n"
    text = "# ADR-0001: Status line format\n\n- **Status**: Accepted\n"
    assert scan({"0001-a.md": text}, readme) == []


def test_adr_index_flags_a_duplicate_index_row() -> None:
    ok = "- **Status**: Accepted\n"
    files = {"0001-a.md": ok}
    hist = {"0002-b.md": ok}
    clean = "| 0001 | [A](0001-a.md) |\n\n## Historical\n\n| 0002 | [B](historical/0002-b.md) |\n"
    assert scan(files, clean, historical=hist) == []
    dup_main = clean.replace(
        "| 0001 | [A](0001-a.md) |\n", "| 0001 | [A](0001-a.md) |\n| 0001 | [A](0001-a.md) |\n"
    )
    dup_hist = clean + "| 0002 | [B](historical/0002-b.md) |\n"
    for readme, link in ((dup_main, "0001-a.md"), (dup_hist, "historical/0002-b.md")):
        found = [(v.path, v.rule, v.detail) for v in scan(files, readme, historical=hist)]
        assert found == [("docs/adr/README.md", "duplicate-row", f"{link} x2")]
