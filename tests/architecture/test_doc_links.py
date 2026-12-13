"""Doc link guard (T-DD12): relative markdown links in the docs point at files that exist.

Scans tracked ``*.md`` under ``docs/`` (not ``docs/design/**``), root-level ``*.md``
(README, CLAUDE, CONTRIBUTING) and ``.claude/**/*.md`` for ``](path)`` / ``](path#anchor)``
links. A link whose target file is missing is a violation. Debt lives in
``data/known_broken_links.toml`` and ratchets exactly: a new broken link fails, and a listed
link that no longer breaks fails (delete its entry).
"""

from __future__ import annotations

import posixpath
import re
import subprocess  # nosec B404 - git ls-files, fixed argv
import tomllib
from collections.abc import Callable, Mapping
from pathlib import Path

from tests.architecture._ratchet import REPO_ROOT

KNOWN = Path(__file__).resolve().parent / "data" / "known_broken_links.toml"
_FENCE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.M | re.S)
_INLINE_CODE = re.compile(r"`[^`\n]*`")
_LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+[^)]*)?\)")
_SCHEME = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def in_scope(path: str) -> bool:
    """Whether a tracked repo path is scanned."""
    if not path.endswith(".md"):
        return False
    if path.startswith("docs/"):
        return not path.startswith("docs/design/")
    if "/" not in path:
        return True  # every root-level *.md (README, CLAUDE, CONTRIBUTING, ...)
    return path.startswith(".claude/")


def broken_links(files: Mapping[str, str], exists: Callable[[str], bool]) -> list[tuple[str, str]]:
    """(file, target) for each relative link whose file target is missing, sorted, de-duplicated.

    ``target`` is the link as written minus its anchor; ``exists`` takes a repo-relative posix path.
    """
    found: set[tuple[str, str]] = set()
    for path, text in files.items():
        prose = _INLINE_CODE.sub("", _FENCE.sub("", text))
        for m in _LINK.finditer(prose):
            target = m.group(1).split("#", 1)[0]
            if not target or target.startswith("/") or _SCHEME.match(target):
                continue
            resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
            if resolved.startswith("..") or not exists(resolved):
                found.add((path, target))
    return sorted(found)


def _tracked() -> dict[str, str]:
    out = subprocess.run(  # fixed argv, no shell
        ["git", "ls-files", "-z"],  # noqa: S607  # git on PATH
        cwd=REPO_ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return {
        p: (REPO_ROOT / p).read_text(encoding="utf-8")
        for p in out.split("\0")
        if p and in_scope(p) and (REPO_ROOT / p).is_file()
    }


def _known() -> list[tuple[str, str]]:
    data = tomllib.loads(KNOWN.read_text(encoding="utf-8"))
    return sorted((e["file"], e["target"]) for e in data.get("link", []))


def test_no_new_or_stale_broken_links() -> None:
    actual = set(broken_links(_tracked(), lambda p: (REPO_ROOT / p).exists()))
    known = set(_known())
    new = sorted(actual - known)
    stale = sorted(known - actual)
    assert not new, f"broken doc links (fix the link or the target): {new}"
    assert not stale, f"known_broken_links.toml entries no longer broken (delete them): {stale}"


def test_every_known_entry_has_a_reason() -> None:
    data = tomllib.loads(KNOWN.read_text(encoding="utf-8"))
    assert all(e.get("reason") for e in data.get("link", []))


def test_broken_links_values() -> None:
    present = {"docs/a.md", "docs/sub/b.md", "README.md"}
    files = {
        "docs/sub/c.md": (
            "[ok](b.md) [up](../a.md#frag) [bad](missing.md#x) [root](../../README.md) "
            "[ext](https://x.y/z.md) [mail](mailto:a@b.c) [self](#top) [abs](/docs/a.md) "
            "[gone](../nope.md)\n"
            '`[code](inline.md)`\n```\n[fenced](fenced.md)\n```\n[titled](b.md "T")\n'
        ),
        "README.md": "[d](docs/a.md) [out](../../x.md)\n",
    }
    assert broken_links(files, lambda p: p in present) == [
        ("README.md", "../../x.md"),
        ("docs/sub/c.md", "../nope.md"),
        ("docs/sub/c.md", "missing.md"),
    ]


def test_scope() -> None:
    assert in_scope("docs/adr/0001-x.md")
    assert in_scope("README.md")
    assert in_scope("CONTRIBUTING.md")
    assert in_scope(".claude/skills/s/SKILL.md")
    assert not in_scope("docs/design/x.md")
    assert not in_scope("docs/x.txt")
    assert not in_scope("src/README.md")
