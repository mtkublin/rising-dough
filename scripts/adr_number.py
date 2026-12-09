"""Assign ADR numbers at merge (ADR-NNNN, T-DD11 numbering).

Draft ADRs are ``docs/adr/NNNN-<slug>.md``. This script renames each draft to the next free
number (max over ``origin/main`` and every ``origin/*`` branch, plus the local tree) and
rewrites ``ADR-NNNN``, ``NNNN-<slug>.md`` links and the ``| NNNN |`` index cell in every
git-tracked text file (``git ls-files``, plus the new untracked drafts; binaries,
``docs/design/**``, ``tests/**`` fixtures and the files that document this mechanism are
skipped), then moves the renamed README index row to its sorted position.

One draft: every ``ADR-NNNN`` is that draft. Several drafts: only references that name a draft's
slug (``NNNN-<slug>.md``, the index row) and the bare ``ADR-NNNN`` inside the draft's own file are
rewritten; a bare ``ADR-NNNN`` anywhere else is ambiguous, is reported, and the script exits 1
(nothing is written; name the slug in the reference, or number the drafts one at a time).

Two more subcommands share the rewrite machinery (T-DD11 triage):

* ``move <stem>... --to historical``: ``git mv`` each ADR into ``docs/adr/historical/``, rewrite
  every inbound relative link and ``docs/adr/<stem>.md`` path in tracked text files, fix the moved
  file's own outbound relative links and move its index row into the ``## Historical`` table.
  Idempotent: a stem already in ``historical/`` is not moved again, but the inbound-link rewrite
  and the index-row placement still run for it, so a rerun repairs a partial run.
* ``renumber <stem> <new-number>``: rename the ADR, rewrite every mention of its full stem
  (links, slugs), its own ``ADR-<old>`` and the ``[ADR-<old>](<stem>.md)`` link text, renumber its
  index row. A bare ``ADR-<old>`` elsewhere is not guessed: it is listed (a duplicate number
  means it may name the other ADR).

Usage: adr_number.py [--dry-run]
       adr_number.py move <stem>... --to historical [--dry-run]
       adr_number.py renumber <stem> <new-number> [--dry-run]
"""

from __future__ import annotations

import argparse
import posixpath
import re
import subprocess  # nosec B404
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

ADR_DIR = "docs/adr"
README = f"{ADR_DIR}/README.md"
# Test fixtures spell draft names and ADR numbers as data, never as references (T-MT33).
SKIP_PREFIXES = ("docs/design/", "tests/")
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
    h = lines.index(HISTORICAL_HEADING) if HISTORICAL_HEADING in lines else len(lines)
    rows = [(i, m.group(1)) for i, ln in enumerate(lines) if i < h and (m := _ROW.match(ln))]
    at = next((i for i, num in rows if num > number), None)
    if at is None:
        at = rows[-1][0] + 1 if rows else min(idx, h)
    lines.insert(at, row)
    return "\n".join(lines)


def _move_file(old: str, new: str) -> None:
    """``git mv`` a tracked file; a plain rename for an untracked one (``git mv`` fails on it)."""
    tracked = subprocess.run(  # noqa: S603  # nosec B603 B607 (fixed git argv, no shell)
        ["git", "ls-files", "--error-unmatch", "--", old],  # noqa: S607  # fixed git argv
        capture_output=True,
        check=False,
    )
    if tracked.returncode == 0:
        _git("mv", old, new)
    else:
        Path(new).parent.mkdir(parents=True, exist_ok=True)
        Path(old).rename(new)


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


def tracked_texts(needles: Sequence[str] = ("NNNN",), always: Sequence[str] = ()) -> dict[str, str]:
    """Tracked text files with a needle, plus ``always`` (binary and undecodable skipped)."""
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
        if rel in always or any(n in text for n in needles):
            out[rel] = text
    return out


HISTORICAL = f"{ADR_DIR}/historical"
HISTORICAL_DIR = "historical"
HISTORICAL_HEADING = "## Historical"
_LINK = re.compile(r"(\]\()([^)\s#]+)((?:#[^)\s]*)?\))")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")
_LINK_TARGET = re.compile(r"\(([^)]+\.md)\)")


def _skipped(path: str) -> bool:
    return path in SKIP_FILES or path.startswith(SKIP_PREFIXES)


def _is_relative(target: str) -> bool:
    return not (_SCHEME.match(target) or target.startswith(("/", "#")))


def _row_key(line: str) -> tuple[str, str]:
    m = _ROW.match(line)
    link = _LINK_TARGET.search(line)
    return (m.group(1) if m else "9999", link.group(1).rsplit("/", 1)[-1] if link else "")


def place_row(text: str, row: str, historical: bool) -> str:
    """Insert ``row`` (no newline) at its sorted place in the main or the Historical table."""
    lines = text.split("\n")
    if historical and HISTORICAL_HEADING not in lines:
        while lines and lines[-1] == "":
            lines.pop()
        lines += ["", HISTORICAL_HEADING, "", "| # | Title |", "|---|-------|", ""]
    h = lines.index(HISTORICAL_HEADING) if HISTORICAL_HEADING in lines else len(lines)
    rows = [
        i for i, ln in enumerate(lines) if _ROW.match(ln) and ((i > h) if historical else (i < h))
    ]
    key = _row_key(row)
    at = next((i for i in rows if _row_key(lines[i]) > key), None)
    if at is None:
        at = rows[-1] + 1 if rows else (h + 4 if historical else h)
    lines.insert(at, row)
    return "\n".join(lines)


def _take_row(text: str, needle: str, main_table: bool) -> tuple[str, str | None]:
    """Remove and return the index row containing ``needle`` from the main or Historical table."""
    lines = text.split("\n")
    h = lines.index(HISTORICAL_HEADING) if HISTORICAL_HEADING in lines else len(lines)
    for i, ln in enumerate(lines):
        if _ROW.match(ln) and needle in ln and ((i < h) == main_table):
            row = lines.pop(i)
            return "\n".join(lines), row
    return text, None


def apply_move(
    files: Mapping[str, str], stems: Sequence[str]
) -> tuple[dict[str, str], dict[str, str]]:
    """Pure core of ``move``. Returns (renames, new texts keyed by final path)."""
    moves = {
        f"{ADR_DIR}/{s}.md": f"{HISTORICAL}/{s}.md"
        for s in stems
        if f"{ADR_DIR}/{s}.md" in files or f"{HISTORICAL}/{s}.md" in files
    }
    # Only stems whose file is still at the old path are renamed; the rest just get links repaired.
    pending = {src for src in moves if src in files}
    texts: dict[str, str] = {}
    for path, old in files.items():
        if _skipped(path):
            continue
        final = moves.get(path, path) if path in pending else path
        base_old, base_new = posixpath.dirname(path), posixpath.dirname(final)

        def fix(m: re.Match[str], base_old: str = base_old, base_new: str = base_new) -> str:
            target = m.group(2)
            if not _is_relative(target):
                return m.group(0)
            resolved = posixpath.normpath(posixpath.join(base_old, target))
            dest = moves.get(resolved, resolved)
            if dest == resolved and base_old == base_new:
                return m.group(0)
            return f"{m.group(1)}{posixpath.relpath(dest, base_new)}{m.group(3)}"

        text = _LINK.sub(fix, old)
        for src, dst in moves.items():
            text = re.sub(rf"(?<![A-Za-z0-9_./-]){re.escape(src)}", dst, text)
        if final == README:
            for src in moves:
                needle = f"({HISTORICAL_DIR}/{posixpath.basename(src)})"
                text, row = _take_row(text, needle, main_table=True)
                if row is not None:
                    text = place_row(text, row, historical=True)
        if text != old:
            texts[final] = text
    return {src: dst for src, dst in moves.items() if src in pending}, texts


def apply_renumber(
    files: Mapping[str, str], stem: str, new_number: int
) -> tuple[dict[str, str], dict[str, str], list[tuple[str, int]]]:
    """Pure core of ``renumber``. Returns (renames, new texts, bare old-number mentions kept)."""
    old, new = stem[:4], f"{new_number:04d}"
    new_stem = f"{new}{stem[4:]}"
    own = next((p for p in files if posixpath.basename(p) == f"{stem}.md"), None)
    if own is None:
        return {}, {}, []
    own_final = f"{posixpath.dirname(own)}/{new_stem}.md"
    bare = re.compile(rf"ADR-{old}(?![A-Za-z0-9])")
    texts: dict[str, str] = {}
    kept: list[tuple[str, int]] = []
    for path, text0 in files.items():
        if _skipped(path):
            continue
        final = own_final if path == own else path
        text = re.sub(rf"(?<![A-Za-z0-9-]){re.escape(stem)}(?![A-Za-z0-9-])", new_stem, text0)
        text = re.sub(
            rf"\[ADR-{old}\](\([^)]*{re.escape(new_stem)}\.md[^)]*\))", rf"[ADR-{new}]\1", text
        )
        if path == own:
            text = bare.sub(f"ADR-{new}", text)
        if final == README:
            for needle, main_table in (
                (f"({new_stem}.md)", True),
                (f"({HISTORICAL_DIR}/{new_stem}.md)", False),
            ):
                text, row = _take_row(text, needle, main_table)
                if row is not None:
                    row = re.sub(rf"^(\|\s*){old}(\s*\|)", rf"\g<1>{new}\g<2>", row)
                    text = place_row(text, row, historical=not main_table)
        if path != own:
            kept += [(final, n) for n, ln in enumerate(text.split("\n"), 1) if bare.search(ln)]
        if text != text0:
            texts[final] = text
    return {own: own_final}, texts, kept


def _stem(arg: str) -> str:
    return Path(arg).name.removesuffix(".md")


def _write(renames: Mapping[str, str], texts: Mapping[str, str]) -> None:
    for old, new in renames.items():
        Path(new).parent.mkdir(parents=True, exist_ok=True)
        _git("mv", old, new)
    for path, text in texts.items():
        Path(path).write_text(text, encoding="utf-8")


def run_move(stems: Sequence[str], dry_run: bool) -> int:
    todo = []
    for s in stems:
        if Path(f"{ADR_DIR}/{s}.md").is_file():
            todo.append(s)
        elif Path(f"{HISTORICAL}/{s}.md").is_file():
            print(f"already historical: {s}")
        else:
            print(f"no such ADR: {s}")
            return 2
    files = tracked_texts(stems, always=[README, *(f"{ADR_DIR}/{s}.md" for s in todo)])
    files |= tracked_texts((), always=[f"{HISTORICAL}/{s}.md" for s in stems if s not in todo])
    renames, texts = apply_move(files, list(stems))
    for old, new in sorted(renames.items()):
        print(f"{old} -> {new}")
    for path in sorted(texts):
        print(f"rewrite {path}")
    if not dry_run:
        _write(renames, texts)
    return 0


def run_renumber(stem: str, number: int, dry_run: bool) -> int:
    own = next(
        (p for p in (f"{ADR_DIR}/{stem}.md", f"{HISTORICAL}/{stem}.md") if Path(p).is_file()), ""
    )
    files = tracked_texts((stem, f"ADR-{stem[:4]}"), always=[README, own])
    renames, texts, kept = apply_renumber(files, stem, number)
    if not renames:
        print(f"no such ADR: {stem}")
        return 2
    for old, new in renames.items():
        print(f"{old} -> {new}")
    for path in sorted(texts):
        print(f"rewrite {path}")
    for path, line in kept:
        print(f"UNCHANGED bare ADR-{stem[:4]} (may name another ADR): {path}:{line}")
    if not dry_run:
        _write(renames, texts)
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    args_in = list(sys.argv[1:] if argv is None else argv)
    if args_in[:1] == ["move"]:
        mv = argparse.ArgumentParser(prog="adr_number.py move")
        mv.add_argument("stems", nargs="+")
        mv.add_argument("--to", required=True, choices=["historical"])
        mv.add_argument("--dry-run", action="store_true")
        a = mv.parse_args(args_in[1:])
        return run_move([_stem(x) for x in a.stems], a.dry_run)
    if args_in[:1] == ["renumber"]:
        rn = argparse.ArgumentParser(prog="adr_number.py renumber")
        rn.add_argument("stem")
        rn.add_argument("number", type=int)
        rn.add_argument("--dry-run", action="store_true")
        b = rn.parse_args(args_in[1:])
        return run_renumber(_stem(b.stem), b.number, b.dry_run)
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(args_in)
    names = [p.name for p in Path(ADR_DIR).glob("*.md")]
    drafts = [n for n in names if _DRAFT.match(n)]
    if not drafts:
        print("no draft ADRs (NNNN-*.md)")
        return 0
    steps = plan(drafts, remote_numbers() | numbers_in(names))
    # A new draft is usually untracked: its own heading (``# ADR-NNNN:``) must still be numbered.
    texts_in = tracked_texts()
    for name in drafts:
        rel = f"{ADR_DIR}/{name}"
        texts_in.setdefault(rel, Path(rel).read_text(encoding="utf-8"))
    renames, texts, ambiguous = apply(texts_in, steps)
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
        _move_file(old, new)
    for path, text in texts.items():
        Path(path).write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
