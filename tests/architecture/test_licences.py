"""G36: runtime dependency licences are permissive and every one is listed in NOTICE.

Source: ADR-0186 §10-11 (T-LC06). The runtime set is the closure of the project's non-dev
dependencies in `uv.lock`; each package's licence comes from its installed metadata
(License-Expression, then License, then classifiers). `licences.toml` is the policy file:
permitted SPDX ids plus per-package overrides, each with a reason. npm devDependencies are
checked from `package-lock.json` against the same ids; they are dev-only, so a GPL-family id
passes there only through an override with a reason.
"""

from __future__ import annotations

import json
import re
import tomllib
from collections.abc import Mapping
from importlib import metadata
from typing import Any

import pytest

from tests.architecture._ratchet import REPO_ROOT

PROJECT = "budget-planner"
_COPYLEFT = re.compile(r"(?i)\b(a?gpl|lgpl|sspl)")

# Legacy classifier / free-text names mapped to SPDX ids.
_NAMES = {
    "mit license": "MIT",
    "mit": "MIT",
    "bsd license": "BSD-3-Clause",
    "bsd-3-clause": "BSD-3-Clause",
    "bsd 3-clause license": "BSD-3-Clause",
    "bsd-2-clause": "BSD-2-Clause",
    "apache software license": "Apache-2.0",
    "apache 2.0": "Apache-2.0",
    "apache-2.0": "Apache-2.0",
    "apache license 2.0": "Apache-2.0",
    "isc license (iscl)": "ISC",
    "python software foundation license": "PSF-2.0",
    "mozilla public license 2.0 (mpl 2.0)": "MPL-2.0",
    "the unlicense (unlicense)": "Unlicense",
    "gnu general public license v3 (gplv3)": "GPL-3.0-only",
    "gnu lesser general public license v3 (lgplv3)": "LGPL-3.0-only",
    "gnu affero general public license v3": "AGPL-3.0-only",
}


def normalise(name: str) -> str:
    """Canonical package name as written in uv.lock and NOTICE."""
    return re.sub(r"[-_.]+", "-", name).lower()


def runtime_closure(lock: Mapping[str, Any], project: str = PROJECT) -> dict[str, str]:
    """name -> version of every package reachable from the project's non-dev dependencies."""
    packages = {p["name"]: p for p in lock["package"]}
    seen: dict[str, str] = {}
    todo = [(d["name"], tuple(d.get("extra", ()))) for d in packages[project]["dependencies"]]
    visited: set[tuple[str, tuple[str, ...]]] = set()
    while todo:
        name, extras = todo.pop()
        if (name, extras) in visited or name not in packages:
            continue
        visited.add((name, extras))
        pkg = packages[name]
        seen[name] = pkg["version"]
        deps = list(pkg.get("dependencies", ()))
        for extra in extras:
            deps += pkg.get("optional-dependencies", {}).get(extra, ())
        todo += [(d["name"], tuple(d.get("extra", ()))) for d in deps]
    return seen


def notice_names(text: str) -> set[str]:
    """Package names from the `Name:` lines of NOTICE."""
    return {normalise(m) for m in re.findall(r"^Name:\s*(\S+)\s*$", text, flags=re.M)}


def missing_from_notice(runtime: Mapping[str, str], text: str) -> list[str]:
    listed = notice_names(text)
    return sorted(
        f"{n} {v} is a runtime dependency missing from NOTICE"
        for n, v in runtime.items()
        if normalise(n) not in listed
    )


def licence_options(expression: str) -> list[list[str]]:
    """`A OR (B AND C)` -> [[A], [B, C]]: any option whose members are all allowed passes."""
    options = []
    for part in re.split(r"\s+OR\s+|\s*;\s*", expression.strip()):
        members = [m.strip(" ()") for m in re.split(r"\s+AND\s+", part)]
        options.append([_NAMES.get(m.lower(), m) for m in members if m])
    return options


def violation(expression: str, allowed: set[str]) -> bool:
    return not any(all(m in allowed for m in opt) for opt in licence_options(expression))


def package_licence(meta: Any) -> str:
    """Licence text of installed metadata: License-Expression, License, then classifiers."""
    if meta.get("License-Expression"):
        return str(meta["License-Expression"])
    free = (meta.get("License") or "").strip()
    if free and "\n" not in free and len(free) < 80:
        return free
    get_all = getattr(meta, "get_all", None)
    classifiers = get_all("Classifier", []) if get_all else []
    names = [
        c.rsplit("::", 1)[-1].strip()
        for c in classifiers
        if c.startswith("License ::") and not c.endswith("OSI Approved")
    ]
    return " OR ".join(names) if names else (free[:40] or "UNKNOWN")


def python_problems(
    runtime: Mapping[str, str],
    licences: Mapping[str, str],
    allowed: set[str],
    overrides: Mapping[str, Any],
) -> list[str]:
    problems = []
    for name in sorted(runtime):
        key = normalise(name)
        if key in overrides:
            if not overrides[key].get("reason"):
                problems.append(f"{name}: override in licences.toml has no reason")
                continue
            expression = overrides[key]["license"]
        else:
            expression = licences.get(key, "UNKNOWN")
        if violation(expression, allowed):
            problems.append(f"{name}: licence {expression!r} is not on the allowlist")
    return problems


def npm_problems(
    lock: Mapping[str, Any], allowed: set[str], overrides: Mapping[str, Any]
) -> list[str]:
    problems = []
    for path, entry in sorted(lock["packages"].items()):
        if not path:
            continue
        name = path.split("node_modules/")[-1]
        override = overrides.get(name)
        if override is not None:
            if not override.get("reason"):
                problems.append(f"npm {name}: override in licences.toml has no reason")
            continue
        expression = str(entry.get("license") or "UNKNOWN")
        if violation(expression, allowed) or _COPYLEFT.search(expression):
            problems.append(f"npm {name}: licence {expression!r} is not on the allowlist")
    return problems


def _policy() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "tests/architecture/licences.toml").read_text())


def _installed_licences(runtime: Mapping[str, str]) -> dict[str, str]:
    return {normalise(n): package_licence(metadata.metadata(n)) for n in runtime}


def _lock() -> dict[str, Any]:
    return tomllib.loads((REPO_ROOT / "uv.lock").read_text())


def test_runtime_dependency_licences_are_allowed() -> None:
    runtime = runtime_closure(_lock())
    policy = _policy()
    found = python_problems(
        runtime, _installed_licences(runtime), set(policy["allowed"]), policy["overrides"]["python"]
    )
    assert found == []


def test_runtime_dependencies_are_listed_in_notice() -> None:
    assert missing_from_notice(runtime_closure(_lock()), (REPO_ROOT / "NOTICE").read_text()) == []


def test_npm_dev_dependency_licences_are_allowed() -> None:
    lock = json.loads((REPO_ROOT / "package-lock.json").read_text())
    policy = _policy()
    assert npm_problems(lock, set(policy["allowed"]), policy["overrides"]["npm"]) == []


def test_dev_only_gpl_tool_is_not_in_the_runtime_set() -> None:
    assert "djlint" not in runtime_closure(_lock())


# --- helper behaviour -------------------------------------------------------------------

_ALLOWED = {"MIT", "Apache-2.0", "BSD-3-Clause"}
_FAKE_LOCK = {
    "package": [
        {
            "name": "budget-planner",
            "version": "0",
            "dependencies": [{"name": "app-dep", "extra": ["x"]}],
        },
        {
            "name": "app-dep",
            "version": "1.0",
            "dependencies": [{"name": "leaf"}],
            "optional-dependencies": {"x": [{"name": "extra-dep"}]},
        },
        {"name": "leaf", "version": "2.0"},
        {"name": "extra-dep", "version": "3.0"},
        {"name": "dev-tool", "version": "9"},
    ]
}


def test_closure_follows_extras_and_skips_dev_packages() -> None:
    assert runtime_closure(_FAKE_LOCK) == {"app-dep": "1.0", "leaf": "2.0", "extra-dep": "3.0"}


def test_fake_gpl_runtime_package_fails_with_its_name() -> None:
    out = python_problems({"evil-pkg": "1.0"}, {"evil-pkg": "GPL-3.0-only"}, _ALLOWED, {})
    assert out == ["evil-pkg: licence 'GPL-3.0-only' is not on the allowlist"]


def test_dual_licence_passes_when_any_option_is_allowed() -> None:
    assert python_problems({"p": "1"}, {"p": "Apache-2.0 OR GPL-3.0-only"}, _ALLOWED, {}) == []
    assert python_problems({"p": "1"}, {"p": "MIT AND GPL-3.0-only"}, _ALLOWED, {}) != []


def test_override_needs_a_reason() -> None:
    bare = {"p": {"license": "MIT"}}
    assert python_problems({"p": "1"}, {"p": "BSD"}, _ALLOWED, bare) == [
        "p: override in licences.toml has no reason"
    ]
    reasoned = {"p": {"license": "MIT", "reason": "legacy string"}}
    assert python_problems({"p": "1"}, {"p": "BSD"}, _ALLOWED, reasoned) == []


def test_package_missing_from_notice_fails_with_its_name() -> None:
    notice = "Name: leaf\nVersion: 2.0\n\nName: app-dep\nVersion: 1.0\n"
    assert missing_from_notice({"leaf": "2.0", "new_pkg": "4.0"}, notice) == [
        "new_pkg 4.0 is a runtime dependency missing from NOTICE"
    ]


def test_npm_gpl_passes_only_with_a_reason_override() -> None:
    lock = {"packages": {"": {}, "node_modules/gpl-tool": {"license": "GPL-3.0-only"}}}
    assert npm_problems(lock, _ALLOWED, {}) == [
        "npm gpl-tool: licence 'GPL-3.0-only' is not on the allowlist"
    ]
    assert npm_problems(lock, _ALLOWED, {"gpl-tool": {"reason": "dev-only linter"}}) == []
    assert npm_problems(lock, _ALLOWED, {"gpl-tool": {}}) == [
        "npm gpl-tool: override in licences.toml has no reason"
    ]


@pytest.mark.parametrize(
    ("meta", "expected"),
    [({"License-Expression": "MIT"}, "MIT"), ({"License": "BSD"}, "BSD")],
)
def test_package_licence_prefers_expression_then_license(
    meta: dict[str, str], expected: str
) -> None:
    assert package_licence(meta) == expected
