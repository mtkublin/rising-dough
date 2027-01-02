"""PR check: a new or changed guide tour is named in the next release's notes (G44, ADR-0191 §4).

A tour is changed when its G41 per-tour line differs (``guide_catalogue.py``); card wording is not
compared and removed tours are ignored. Every added or changed tour id must be in ``tours`` of an
entry of ``src/budget_planner/release_notes.toml`` (at head) under a release newer than the latest
``v*`` tag. A PR touching no catalogue file exits 0 without loading anything. Read-only, stdlib only
(``git archive`` of base and head into temp dirs; the catalogue modules are stdlib-only).

  check_release_notes.py pr --base SHA --head SHA
"""

# ruff: noqa: S603, S607  # fixed git/python argv, no shell
from __future__ import annotations

import argparse
import importlib.util
import io
import json
import os
import subprocess  # nosec B404 - fixed argv, no shell
import sys
import tarfile
import tempfile
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from types import ModuleType

HERE = Path(__file__).resolve().parent
NOTES_FILE = "src/budget_planner/release_notes.toml"
DOMAIN_NOTES = "src/budget_planner/domain/release_notes.py"
CATALOGUE = (
    "src/budget_planner/domain/guide.py",
    "src/budget_planner/web/guide_copy.py",
    "src/budget_planner/web/guide_copy_tours.py",
    "src/budget_planner/web/guide_copy_types.py",
    "src/budget_planner/web/guide_copy_overlay.py",
)
Version = tuple[int, int, int]


def touches_catalogue(paths: Iterable[str]) -> bool:
    return any(p in CATALOGUE for p in paths)


def changed_tours(base: Mapping[str, str], head: Mapping[str, str]) -> list[str]:
    """Tour ids added or whose line differs at head; removed tours are ignored."""
    return sorted(t for t, line in head.items() if base.get(t) != line)


def named_tours(releases: Iterable[object], latest: Version | None) -> set[str]:
    """Tour ids named by entries of releases newer than ``latest`` (``ReleaseNotes`` objects)."""
    named: set[str] = set()
    for release in releases:
        version: Version = getattr(release, "version")  # noqa: B009  # duck-typed domain DTO
        if latest is None or version > latest:
            for entry in getattr(release, "entries"):  # noqa: B009  # duck-typed domain DTO
                named.update(entry.tours)
    return named


def verdict(
    base: Mapping[str, str],
    head: Mapping[str, str],
    releases: Iterable[object],
    latest: Version | None,
) -> tuple[bool, str]:
    changed = changed_tours(base, head)
    if not changed:
        return True, "no tour added or changed"
    named = named_tours(releases, latest)
    missing = [t for t in changed if t not in named]
    if not missing:
        return True, f"{len(changed)} tour(s) added or changed, all named in the release notes"
    floor = "any release" if latest is None else "a release above v" + ".".join(map(str, latest))
    listed = "\n".join(f"  {t}" for t in missing)
    return False, (
        f"tour(s) added or changed but not named in `tours` of an entry of {NOTES_FILE} under "
        f"{floor}:\n{listed}\nAdd an entry (title, body, tours = [...]) to the next release."
    )


def _git(*args: str) -> bytes:
    return subprocess.run(  # nosec B603 - fixed argv
        ["git", *args], check=True, capture_output=True
    ).stdout


def _archive(sha: str, dest: Path) -> None:
    data = _git("archive", "--format=tar", sha, "src")
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")  # nosec B202 - our own git archive, data filter


def _tour_lines(root: Path) -> dict[str, str]:
    env = {**os.environ, "PYTHONPATH": str(root / "src")}
    out = subprocess.run(  # nosec B603 - fixed argv
        [sys.executable, str(HERE / "guide_catalogue.py")],
        check=True,
        capture_output=True,
        text=True,
        env=env,
        cwd=root,
    ).stdout
    lines: dict[str, str] = json.loads(out)
    return lines


def _load_notes_module(root: Path) -> ModuleType:
    """The domain parser from the head archive (stdlib only): one SemVer implementation."""
    spec = importlib.util.spec_from_file_location("_rn_domain", root / DOMAIN_NOTES)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_rn_domain"] = mod  # dataclasses needs the module registered
    spec.loader.exec_module(mod)
    return mod


def latest_tag(tags: Iterable[str], parse: Callable[[str], Version | None]) -> Version | None:
    versions = [v for v in (parse(t) for t in tags) if v is not None]
    return max(versions) if versions else None


def run_pr(base: str, head: str) -> tuple[bool, str]:
    paths = _git("diff", "--name-only", f"{base}...{head}").decode().splitlines()
    if not touches_catalogue(paths):
        return True, "no catalogue file changed"
    with tempfile.TemporaryDirectory() as tmp:
        base_dir, head_dir = Path(tmp, "base"), Path(tmp, "head")
        _archive(base, base_dir)
        _archive(head, head_dir)
        notes = _load_notes_module(head_dir)
        text = (head_dir / NOTES_FILE).read_text(encoding="utf-8")
        tags = _git("tag", "--list", "v*").decode().split()
        return verdict(
            _tour_lines(base_dir),
            _tour_lines(head_dir),
            notes.parse(text),
            latest_tag(tags, notes.parse_app_version),
        )


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    pr = sub.add_parser("pr", help="PR check: changed tours are in the next release's notes")
    pr.add_argument("--base", required=True)
    pr.add_argument("--head", required=True)
    args = ap.parse_args(argv)
    try:
        ok, msg = run_pr(args.base, args.head)
    except (subprocess.CalledProcessError, OSError) as exc:
        print(f"FAIL release-notes: {exc}")
        return 1
    print(f"{'PASS' if ok else 'FAIL'} release-notes: {msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
