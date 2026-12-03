"""ADR-0101 amendment 2026-12-03 (T-PR15): orphan drill servers are found and killed. No network."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "drill_orphans.py"
ENV = {"SCW_SECRET_KEY": "k", "SCW_DEFAULT_PROJECT_ID": "proj"}
PREFIX = "budget-planner-drill"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("drill_orphans", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


orph = _load()
lock = orph._load_lock()


def _state(*ids: str) -> dict[str, Any]:
    """First id in the root module with a zone prefix, the rest in a child module."""
    root = [{"type": "scaleway_instance_server", "values": {"id": f"pl-waw-2/{ids[0]}"}}]
    child: list[dict[str, Any]] = [
        {"type": "scaleway_instance_server", "values": {"id": i}} for i in ids[1:]
    ]
    child.append({"type": "scaleway_instance_ip", "values": {"id": "ip-1"}})
    return {"values": {"root_module": {"resources": root, "child_modules": [{"resources": child}]}}}


def _srv(sid: str, name: str = "budget-planner-drill-vm") -> dict[str, Any]:
    return {"id": sid, "name": name}


def test_state_ids_strip_zone_and_ignore_other_types() -> None:
    assert orph.state_server_ids(_state("aaa", "bbb")) == {"aaa", "bbb"}


def test_empty_state_has_no_ids() -> None:
    assert orph.state_server_ids({"format_version": "1.0"}) == set()


def test_orphan_is_server_missing_from_state() -> None:
    assert orph.orphan_ids([_srv("aaa"), _srv("zzz")], {"aaa"}, PREFIX) == ["zzz"]


def test_empty_state_makes_every_prefixed_server_an_orphan() -> None:
    servers = [_srv("a"), _srv("b", "budget-planner-drill-2")]
    assert orph.orphan_ids(servers, set(), PREFIX) == ["a", "b"]


def test_other_names_are_never_orphans() -> None:
    servers = [_srv("a", "budget-planner-prod"), _srv("b", "other")]
    assert orph.orphan_ids(servers, set(), PREFIX) == []


class FakeApi:
    def __init__(self, servers: list[dict[str, Any]]) -> None:
        self.servers = servers
        self.urls: list[str] = []

    def get(self, url: str, headers: Any) -> Any:
        self.urls.append(url)
        return {"servers": self.servers}


def test_sweep_terminates_only_orphans_in_the_drill_project(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    api = FakeApi([_srv("aaa"), _srv("zzz"), _srv("ppp", "budget-planner-prod")])
    monkeypatch.setattr(lock, "http_get", api.get)
    killed: list[str] = []
    code, lines = orph.sweep(
        ENV, _state("aaa"), lock, kill=lambda _lock, _env, sid: killed.append(sid)
    )
    assert code == 0
    assert killed == ["zzz"]
    assert "project=proj" in api.urls[0]
    assert any("zzz" in line and line.startswith("::warning::") for line in lines)


def test_terminate_posts_the_terminate_action(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[Any, ...]] = []

    def fake(*args: Any) -> Any:
        calls.append(args)
        return {}

    monkeypatch.setattr(lock, "http_request", fake)
    orph.terminate(lock, ENV, "zzz")
    method, url, headers, body = calls[0]
    assert (method, body) == ("POST", {"action": "terminate"})
    assert url == f"{lock.SCW_API}/zones/pl-waw-2/servers/zzz/action"
    assert headers["X-Auth-Token"] == "k"


def test_verify_passes_when_no_server_remains(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lock, "http_get", FakeApi([_srv("p", "budget-planner-prod")]).get)
    assert orph.verify(ENV, lock, wait=0) == (0, ["no drill server remains"])


def test_verify_fails_loudly_when_a_server_remains(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(lock, "http_get", FakeApi([_srv("zzz")]).get)
    sleeps: list[float] = []
    code, lines = orph.verify(ENV, lock, wait=20, sleep=sleeps.append)
    assert code == 1
    assert lines == ["::error::drill server(s) remain after destroy: zzz"]
    assert sleeps == [10, 10]
