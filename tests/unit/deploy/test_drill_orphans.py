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


class Cloud:
    """Fake Scaleway: servers listing, per-server state, actions, Block volumes."""

    def __init__(
        self,
        servers: list[dict[str, Any]],
        *,
        refuse_terminate: set[str] | None = None,
        gone_after_polls: int = 0,
        block: dict[str, str] | None = None,
    ) -> None:
        self.servers = {s["id"]: dict(s) for s in servers}
        self.refuse = refuse_terminate or set()
        self.gone_after = gone_after_polls
        self.polls = 0
        self.terminated: list[str] = []
        self.actions: list[tuple[str, str]] = []
        self.block = dict(block or {})
        self.deleted_volumes: list[str] = []
        self.pending: set[str] = set()

    def get(self, url: str, headers: Any) -> Any:
        if "/block/v1/" in url:
            vid = url.rsplit("/", 1)[-1]
            if vid not in self.block:
                raise lock.LockError("GET volume failed: HTTP 404")
            return {"volume": {"status": self.block[vid], "references": []}}
        if url.split("?", maxsplit=1)[0].endswith("/servers"):
            self.polls += 1
            if self.pending and self.polls > self.gone_after:
                for sid in self.pending:
                    self.servers.pop(sid, None)
                self.pending.clear()
            return {"servers": list(self.servers.values())}
        sid = url.split("?", maxsplit=1)[0].rsplit("/", 1)[-1]
        return {"server": {"state": self.servers[sid]["state"]}}

    def request(self, method: str, url: str, headers: Any, body: Any = None) -> Any:
        if method == "DELETE":
            vid = url.rsplit("/", 1)[-1]
            self.deleted_volumes.append(vid)
            self.block.pop(vid)
            return {}
        sid = url.split("/")[-2]
        action = body["action"]
        self.actions.append((sid, action))
        if action == "terminate":
            if sid in self.refuse and self.servers[sid]["state"] != "stopped":
                raise lock.LockError("POST action failed: HTTP 400")
            self.terminated.append(sid)
            self.pending.add(sid)
        elif action == "poweroff":
            self.servers[sid]["state"] = "stopped"
        return {}

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(lock, "http_get", self.get)
        monkeypatch.setattr(lock, "http_request", self.request)


def _running(sid: str, state: str = "running", **extra: Any) -> dict[str, Any]:
    return {"id": sid, "name": "budget-planner-drill-vm", "state": state, **extra}


def test_sweep_terminates_only_orphans_in_the_drill_project(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_running("aaa"), _running("zzz"), {"id": "ppp", "name": "budget-planner-prod"}])
    cloud.install(monkeypatch)
    code, lines = orph.sweep(ENV, _state("aaa"), lock, sleep=lambda _s: None)
    assert code == 0
    assert cloud.terminated == ["zzz"]
    assert any("zzz" in line and line.startswith("::warning::") for line in lines)


def test_sweep_waits_until_the_orphan_is_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_running("zzz")], gone_after_polls=3)
    cloud.install(monkeypatch)
    sleeps: list[float] = []
    code, _ = orph.sweep(ENV, _state("aaa"), lock, sleep=sleeps.append)
    assert code == 0
    assert len(sleeps) >= 2
    assert "zzz" not in cloud.servers


def test_sweep_fails_when_the_orphan_never_goes(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_running("zzz")], gone_after_polls=10_000)
    cloud.install(monkeypatch)
    sleeps: list[float] = []
    code, lines = orph.sweep(ENV, _state("aaa"), lock, wait=30, sleep=sleeps.append)
    assert code == 1
    assert lines[-1] == "::error::orphan drill server(s) still present: zzz"
    assert sleeps == [10, 10, 10]


def test_transitional_server_is_awaited_before_terminate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_running("zzz", "starting")])
    cloud.install(monkeypatch)

    def settle(_s: float) -> None:
        cloud.servers["zzz"]["state"] = "running"

    code, _ = orph.sweep(ENV, _state("aaa"), lock, sleep=settle)
    assert code == 0
    assert cloud.actions == [("zzz", "terminate")]
    assert cloud.servers == {}


def test_refused_terminate_falls_back_to_poweroff_then_terminate(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_running("zzz")], refuse_terminate={"zzz"})
    cloud.install(monkeypatch)
    code, lines = orph.sweep(ENV, _state("aaa"), lock, sleep=lambda _s: None)
    assert code == 0
    assert cloud.actions == [("zzz", "terminate"), ("zzz", "poweroff"), ("zzz", "terminate")]
    assert any("refused (POST action failed: HTTP 400)" in line for line in lines)


def test_api_error_everywhere_warns_with_the_code_and_continues(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_running("zzz")], refuse_terminate={"zzz"})
    cloud.install(monkeypatch)

    def always_fail(method: str, url: str, headers: Any, body: Any = None) -> Any:
        raise lock.LockError(f"{method} failed: HTTP 500")

    monkeypatch.setattr(lock, "http_request", always_fail)
    code, lines = orph.sweep(ENV, _state("aaa"), lock, wait=0, sleep=lambda _s: None)
    # no raise: the warning is printed and the final wait reports the orphan (exit 1)
    assert any(
        line.startswith("::warning::could not terminate") and "HTTP 500" in line for line in lines
    )
    assert code == 1


def test_detached_block_volume_of_an_orphan_is_deleted_after_it_is_gone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    orphan = _running(
        "zzz",
        volumes={
            "0": {"id": "vol-sbs", "volume_type": "sbs_volume"},
            "1": {"id": "vol-local", "volume_type": "l_ssd"},
        },
    )
    cloud = Cloud(
        [orphan], gone_after_polls=1, block={"vol-sbs": "available", "vol-other": "available"}
    )
    cloud.install(monkeypatch)
    code, lines = orph.sweep(ENV, _state("aaa"), lock, sleep=lambda _s: None)
    assert code == 0
    assert cloud.deleted_volumes == ["vol-sbs"]
    assert "vol-other" in cloud.block
    assert "deleted detached Block volume vol-sbs of an orphan server" in lines


def test_block_volume_still_in_use_is_left_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    orphan = _running("zzz", volumes={"0": {"id": "vol-sbs", "volume_type": "sbs_volume"}})
    cloud = Cloud([orphan], block={"vol-sbs": "in_use"})
    cloud.install(monkeypatch)
    code, lines = orph.sweep(ENV, _state("aaa"), lock, sleep=lambda _s: None)
    assert code == 0
    assert cloud.deleted_volumes == []
    assert any(line.startswith("::warning::Block volume vol-sbs") for line in lines)


def test_no_orphan_means_no_volume_is_touched(monkeypatch: pytest.MonkeyPatch) -> None:
    server = _running("aaa", volumes={"0": {"id": "vol-sbs", "volume_type": "sbs_volume"}})
    cloud = Cloud([server], block={"vol-sbs": "available"})
    cloud.install(monkeypatch)
    code, _ = orph.sweep(ENV, _state("aaa"), lock, sleep=lambda _s: None)
    assert code == 0
    assert cloud.actions == []
    assert cloud.deleted_volumes == []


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
