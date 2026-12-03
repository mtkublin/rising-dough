"""Assign ADR numbers at merge (ADR-NNNN, T-DD11 numbering).

Draft ADRs are ``docs/adr/NNNN-<slug>.md``. This script renames each draft to the next free
number (max over ``origin/main`` and every ``origin/*`` branch, plus the local tree) and
rewrites ``ADR-NNNN``, ``NNNN-<slug>.md`` links and the ``| NNNN |`` index cell in ``docs/**``
and ``CLAUDE.md``.

Usage: adr_number.py [--dry-run]
"""

from __future__ import annotations

import argparse
import re
import subprocess  # nosec B404
import sys
from collections.abc import Sequence
from pathlib import Path

ADR_DIR = "docs/adr"
_NUMBERED = re.compile(r"^(\d{4})-.+\.md$")
_DRAFT = re.compile(r"^NNNN-.+\.md$")


def next_number(numbers: set[int]) -> int:
    """Max plus one; 1 for an empty set."""
    return max(numbers, default=0) + 1


def rewrite(text: str, old: str = "NNNN", new: str = "0157") -> str:
    """Replace ``ADR-<old>``, ``<old>-<slug>.md`` links and the index row cell ``| <old> |``."""
    o = re.escape(old)
    text = re.sub(rf"ADR-{o}(?![A-Za-z0-9])", f"ADR-{new}", text)
    text = re.sub(rf"(?<![A-Za-z0-9]){o}(-[a-z0-9][a-z0-9-]*\.md)", rf"{new}\1", text)
    return re.sub(rf"(?m)^(\|\s*){o}(\s*\|)", rf"\g<1>{new}\g<2>", text)


def numbers_in(names: Sequence[str]) -> set[int]:
    return {int(m.group(1)) for n in names if (m := _NUMBERED.match(Path(n).name))}


def _git(*args: str) -> str:
    proc = subprocess.run(["git", *args], capture_output=True, text=True, check=True)  # noqa: S603, S607  # nosec B603 B607 (fixed git argv, no shell)
    return proc.stdout


def remote_numbers() -> set[int]:
    refs = [
        "origin/main",
        *(
            r.strip()
            for r in _git("branch", "-r", "--list", "origin/*").splitlines()
            if "->" not in r
        ),
    ]
    found: set[int] = set()
    for ref in dict.fromkeys(refs):
        try:
            found |= numbers_in(_git("ls-tree", "--name-only", ref, f"{ADR_DIR}/").splitlines())
        except subprocess.CalledProcessError:
            continue
    return found


def plan(drafts: Sequence[str], taken: set[int]) -> list[tuple[str, int]]:
    out: list[tuple[str, int]] = []
    used = set(taken)
    for name in sorted(drafts):
        n = next_number(used)
        used.add(n)
        out.append((name, n))
    return out


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    names = [p.name for p in Path(ADR_DIR).glob("*.md")]
    drafts = [n for n in names if _DRAFT.match(n)]
    if not drafts:
        print("no draft ADRs (NNNN-*.md)")
        return 0
    steps = plan(drafts, remote_numbers() | numbers_in(names))
    files = [*Path("docs").rglob("*.md"), Path("CLAUDE.md")]
    for name, n in steps:
        new = f"{n:04d}"
        print(f"{name} -> {new}{name[4:]}")
        if args.dry_run:
            continue
        _git("mv", f"{ADR_DIR}/{name}", f"{ADR_DIR}/{new}{name[4:]}")
        for f in files:
            if not f.exists():
                continue
            old_text = f.read_text(encoding="utf-8")
            if "NNNN" not in old_text and not old_text.startswith("# ADR-NNNN"):
                continue
            # One draft: rewrite everything; several: only references naming this draft slug.
            new_text = (
                rewrite(old_text, "NNNN", new) if len(steps) == 1 else _scoped(old_text, name, new)
            )
            if new_text != old_text:
                f.write_text(new_text, encoding="utf-8")
    return 0


def _scoped(text: str, name: str, new: str) -> str:
    """With several drafts, only rewrite references that name this draft's slug."""
    slug = re.escape(name)
    text = re.sub(slug, f"{new}{name[4:]}", text)
    return re.sub(
        rf"(?m)^(\|\s*)NNNN(\s*\|[^\n]*\({new}{re.escape(name[4:])}\))", rf"\g<1>{new}\g<2>", text
    )


if __name__ == "__main__":
    sys.exit(main())
