"""Assign ADR numbers at merge (ADR-NNNN, T-DD11 numbering).

Draft ADRs are ``docs/adr/NNNN-<slug>.md``. This script renames each draft to the next free
number (max over ``origin/main`` and every ``origin/*`` branch, plus the local tree) and
rewrites ``ADR-NNNN``, ``NNNN-<slug>.md`` links and the ``| NNNN |`` index cell in every
git-tracked text file (``git ls-files``; binaries, ``docs/design/**`` and the files that document
this mechanism are skipped), then moves the renamed README index row to its sorted position.

One draft: every ``ADR-NNNN`` is that draft. Several drafts: only references that name a draft's
slug (``NNNN-<slug>.md``, the index row) and the bare ``ADR-NNNN`` inside the draft's own file are
rewritten; a bare ``ADR-NNNN`` anywhere else is ambiguous, is reported, and the script exits 1
(nothing is written; name the slug in the reference, or number the drafts one at a time).

Usage: adr_number.py [--dry-run]
"""

from __future__ import annotations

import argparse
import re
import subprocess  # nosec B404
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

ADR_DIR = "docs/adr"
README = f"{ADR_DIR}/README.md"
SKIP_PREFIXES = ("docs/design/",)
# Files that spell the placeholder as documentation or fixtures, never as a reference.
SKIP_FILES = frozenset(
    {
        "scripts/adr_number.py",
        "tests/unit/scripts/test_adr_number.py",
        "tests/architecture/test_adr_index.py",
    }
)
_NUMBERED = re.compile(r"^(\d{4})-.+\.md$")
_DRAFT = re.compile(r"^NNNN-.+\.md$")
_BARE = re.compile(r"ADR-NNNN(?![A-Za-z0-9])")
_ROW = re.compile(r"^\|\s*(\d{4})\s*\|")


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


def _scoped(text: str, name: str, new: str) -> str:
    """With several drafts, only rewrite references that name this draft's slug."""
    slug = re.escape(name)
    text = re.sub(slug, f"{new}{name[4:]}", text)
    return re.sub(
        rf"(?m)^(\|\s*)NNNN(\s*\|[^\n]*\({new}{re.escape(name[4:])}\))", rf"\g<1>{new}\g<2>", text
    )


def sort_index_row(text: str, number: str) -> str:
    """Move the index row ``| <number> |`` to its sorted position among the numbered rows."""
    lines = text.split("\n")
    idx = next(
        (i for i, ln in enumerate(lines) if (m := _ROW.match(ln)) and m.group(1) == number), None
    )
    if idx is None:
        return text
    row = lines.pop(idx)
    rows = [(i, m.group(1)) for i, ln in enumerate(lines) if (m := _ROW.match(ln))]
    at = next((i for i, num in rows if num > number), None)
    if at is None:
        at = rows[-1][0] + 1 if rows else idx
    lines.insert(at, row)
    return "\n".join(lines)


def apply(
    files: Mapping[str, str], steps: Sequence[tuple[str, int]]
) -> tuple[dict[str, str], dict[str, str], list[str]]:
    """Pure core. ``files`` maps tracked path to text. Returns (renames, new texts, ambiguous).

    ``renames`` maps each draft path to its numbered path; ``new texts`` is keyed by the final
    (renamed) path and holds only files whose content changes; ``ambiguous`` lists files that
    keep a bare ``ADR-NNNN`` when several drafts are numbered at once.
    """
    renames = {f"{ADR_DIR}/{n}": f"{ADR_DIR}/{k:04d}{n[4:]}" for n, k in steps}
    own = {renames[f"{ADR_DIR}/{n}"]: f"{k:04d}" for n, k in steps}
    texts: dict[str, str] = {}
    ambiguous: list[str] = []
    for path, old in files.items():
        final = renames.get(path, path)
        if path in SKIP_FILES or path.startswith(SKIP_PREFIXES):
            continue
        text = old
        if len(steps) == 1:
            text = rewrite(text, "NNNN", f"{steps[0][1]:04d}")
        else:
            for name, k in steps:
                text = _scoped(text, name, f"{k:04d}")
            if final in own:
                text = _BARE.sub(f"ADR-{own[final]}", text)
            if _BARE.search(text):
                ambiguous.append(final)
        if final == README:
            for _, k in steps:
                text = sort_index_row(text, f"{k:04d}")
        if text != old:
            texts[final] = text
    return renames, texts, ambiguous


def tracked_texts() -> dict[str, str]:
    """Tracked text files that mention the placeholder (binaries and undecodable files skipped)."""
    out: dict[str, str] = {}
    for rel in _git("ls-files", "-z").split("\0"):
        path = Path(rel)
        if not rel or not path.is_file():
            continue
        raw = path.read_bytes()
        if b"\0" in raw:
            continue
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            continue
        if "NNNN" in text:
            out[rel] = text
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
    renames, texts, ambiguous = apply(tracked_texts(), steps)
    for name, n in steps:
        print(f"{name} -> {n:04d}{name[4:]}")
    for path in sorted(texts):
        print(f"rewrite {path}")
    if ambiguous:
        for path in ambiguous:
            print(f"AMBIGUOUS bare ADR-NNNN with {len(steps)} drafts: {path}")
        return 0 if args.dry_run else 1
    if args.dry_run:
        return 0
    for old, new in renames.items():
        _git("mv", old, new)
    for path, text in texts.items():
        Path(path).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
