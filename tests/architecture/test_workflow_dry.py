"""G35: no `run:` block of 5+ lines is copied between two workflow or action files.

A repeated multi-line shell block belongs in a composite action, a reusable workflow or a
`scripts/ci/` script (T-CS32, ADR-0117). Lines are compared stripped, blanks dropped; the
same block twice inside one file is not flagged (it reads better in place).
"""

from __future__ import annotations

from pathlib import Path

import yaml

from tests.architecture._ratchet import REPO_ROOT, repo_rel

MIN_LINES = 5


def _run_blocks(doc: object) -> list[str]:
    """Every `run` string under any `steps` list of a parsed workflow or action."""
    found: list[str] = []
    if isinstance(doc, dict):
        for key, value in doc.items():
            if key == "steps" and isinstance(value, list):
                found += [s["run"] for s in value if isinstance(s, dict) and "run" in s]
            found += _run_blocks(value)
    elif isinstance(doc, list):
        for item in doc:
            found += _run_blocks(item)
    return found


def _normalise(block: str) -> tuple[str, ...]:
    return tuple(line.strip() for line in block.splitlines() if line.strip())


def duplicates(files: dict[str, str]) -> list[str]:
    """One message per identical block of MIN_LINES+ lines found in two different files."""
    seen: dict[tuple[str, ...], str] = {}
    problems: list[str] = []
    for name in sorted(files):
        own: set[tuple[str, ...]] = set()
        for block in _run_blocks(yaml.safe_load(files[name])):
            key = _normalise(block)
            if len(key) < MIN_LINES or key in own:
                continue
            own.add(key)
            if key in seen:
                problems.append(
                    f"identical run block of {len(key)} lines in {seen[key]} and {name} "
                    f"(starts: {key[0]!r}); extract a composite action or script"
                )
            else:
                seen[key] = name
    return problems


def _repo_files() -> dict[str, str]:
    base = REPO_ROOT / ".github"
    paths: list[Path] = [*base.glob("workflows/*.yml"), *base.glob("actions/*/action.yml")]
    return {repo_rel(p): p.read_text() for p in paths}


def test_no_run_block_is_copied_between_files() -> None:
    assert duplicates(_repo_files()) == []


_BLOCK = "run: |\n          a\n          b\n          c\n          d\n          e\n"


def _wf(run: str) -> str:
    return f"jobs:\n  j:\n    steps:\n      - name: x\n        {run}"


def test_names_both_files_for_a_copied_block() -> None:
    files = {"w/a.yml": _wf(_BLOCK), "w/b.yml": _wf(_BLOCK.replace("          ", "            "))}
    assert duplicates(files) == [
        "identical run block of 5 lines in w/a.yml and w/b.yml (starts: 'a'); "
        "extract a composite action or script"
    ]


def test_short_blocks_and_same_file_repeats_pass() -> None:
    short = "run: |\n          a\n          b\n"
    twice = _wf(_BLOCK) + f"      - name: y\n        {_BLOCK}"
    assert duplicates({"a.yml": _wf(short), "b.yml": _wf(short), "c.yml": twice}) == []


def test_action_steps_are_scanned() -> None:
    action = f"runs:\n  using: composite\n  steps:\n    - shell: bash\n      {_BLOCK}"
    problems = duplicates({"a.yml": _wf(_BLOCK), "act/action.yml": action})
    assert len(problems) == 1
    assert "a.yml and act/action.yml" in problems[0]
