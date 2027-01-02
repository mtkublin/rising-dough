"""PR check: a new or changed guide tour is named in the next release's notes (G44, ADR-0191 §4).

A tour is changed when its G41 per-tour line differs (``guide_catalogue.py``); card wording is not
compared and removed tours are ignored. Every added or changed tour id must be in ``tours`` of an
entry of ``src/budget_planner/release_notes.toml`` (at head) under a release newer than the latest
``v*`` tag. A PR touching no catalogue file exits 0 without loading anything. Read-only, stdlib only
(``git archive`` of base and head into temp dirs; the catalogue modules are stdlib-only).

  check_release_notes.py pr --base SHA --head SHA
  check_release_notes.py release vX.Y.Z [--head SHA]

``release`` (release.yml guard, ADR-0191 §4): a minor tag (``vX.Y.0``) needs an entry for its
version; every tour added or changed since the previous ``v*`` tag must be named in that entry.
A patch tag without an entry passes. A previous tag without the notes file has empty notes. With
``--head`` the commit is read instead of the tag (dry run before the tag exists).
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


def _ensure_objects(sha: str) -> None:
    """Every object under ``src`` of ``sha`` is local, or fetch it explicitly; else fail closed.

    ``git archive`` in a ``blob:none`` partial clone would lazy-fetch, which needs credentials the
    checkout may not keep. Missing ids are listed and fetched by name, so a private repo with a
    credentialed fetch works and one without fails here with a clear message.
    """
    args = ("rev-list", "--objects", "--missing=print", sha, "--", "src")
    missing = sorted({x[1:].split()[0] for x in _git(*args).decode().splitlines() if x[:1] == "?"})
    if not missing:
        return
    _git("fetch", "--no-tags", "--quiet", "origin", *missing)
    if any(x[:1] == "?" for x in _git(*args).decode().splitlines()):
        raise OSError(f"objects of {sha} under src are missing and could not be fetched")


def _archive(sha: str, dest: Path) -> None:
    _ensure_objects(sha)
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


def run_release(tag: str, head: str | None) -> tuple[bool, str]:
    """Notes for ``tag`` exist (minor) and name every tour changed since the previous ``v*`` tag."""
    with tempfile.TemporaryDirectory() as tmp:
        head_dir = Path(tmp, "head")
        _archive(head or tag, head_dir)
        notes = _load_notes_module(head_dir)
        version = notes.parse_app_version(tag)
        if version is None:
            return False, f"{tag} is not a vMAJOR.MINOR.PATCH tag"
        older = [
            (v, t)
            for t in _git("tag", "--list", "v*").decode().split()
            if t != tag and (v := notes.parse_app_version(t)) is not None and v < version
        ]
        notes_path = head_dir / NOTES_FILE
        text = notes_path.read_text(encoding="utf-8") if notes_path.exists() else ""
        entries = [e for r in notes.parse(text) if r.version == version for e in r.entries]
        dotted = ".".join(map(str, version))
        if version[2] == 0 and not entries:
            return False, f"minor release {tag} has no entry for {dotted} in {NOTES_FILE}"
        base_lines: dict[str, str] = {}
        if older:
            base_dir = Path(tmp, "base")
            _archive(max(older)[1], base_dir)
            if (base_dir / CATALOGUE[0]).exists():
                base_lines = _tour_lines(base_dir)
        changed = changed_tours(base_lines, _tour_lines(head_dir))
        named = {t for e in entries for t in e.tours}
        missing = [t for t in changed if t not in named]
        if missing:
            listed = "\n".join(f"  {t}" for t in missing)
            return False, (
                f"tour(s) added or changed since the previous tag but not named in `tours` of "
                f"the {dotted} entry of {NOTES_FILE}:\n{listed}"
            )
        return True, f"{tag}: {len(entries)} entry(ies), {len(changed)} changed tour(s) all named"


def main(argv: Sequence[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="command", required=True)
    pr = sub.add_parser("pr", help="PR check: changed tours are in the next release's notes")
    pr.add_argument("--base", required=True)
    pr.add_argument("--head", required=True)
    rel = sub.add_parser("release", help="release check: the tag's notes exist and name its tours")
    rel.add_argument("tag")
    rel.add_argument("--head", default=None, help="commit to read instead of the tag (dry run)")
    args = ap.parse_args(argv)
    try:
        if args.command == "release":
            ok, msg = run_release(args.tag, args.head)
        else:
            ok, msg = run_pr(args.base, args.head)
    except (subprocess.CalledProcessError, OSError, ValueError) as exc:
        print(f"FAIL release-notes: {exc}")
        return 1
    print(f"{'PASS' if ok else 'FAIL'} release-notes: {msg}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
