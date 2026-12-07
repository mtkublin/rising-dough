"""ADR-0101 amendment 2026-12-03 (T-PR15): orphan drill servers are found and removed."""

from __future__ import annotations

import importlib.util
import io
import sys
import urllib.error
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
    root = [
        {
            "address": "scaleway_instance_server.app",
            "type": "scaleway_instance_server",
            "values": {"id": f"pl-waw-2/{ids[0]}"},
        }
    ]
    child: list[dict[str, Any]] = [
        {
            "address": f"module.compute.scaleway_instance_server.n{n}",
            "type": "scaleway_instance_server",
            "values": {"id": i},
        }
        for n, i in enumerate(ids[1:])
    ]
    child.append(
        {
            "address": "module.compute.scaleway_instance_ip.ip",
            "type": "scaleway_instance_ip",
            "values": {"id": "ip-1"},
        }
    )
    return {"values": {"root_module": {"resources": root, "child_modules": [{"resources": child}]}}}


def _srv(sid: str, name: str = "budget-planner-drill-vm") -> dict[str, Any]:
    return {"id": sid, "name": name}


def test_state_ids_strip_zone_and_ignore_other_types() -> None:
    assert orph.state_server_ids(_state("aaa", "bbb")) == {"aaa", "bbb"}


def test_state_addresses_walk_nested_modules_and_list_no_values() -> None:
    nested = {
        "values": {
            "root_module": {
                "resources": [{"address": "scaleway_instance_server.app", "values": {"id": "a"}}],
                "child_modules": [
                    {
                        "resources": [
                            {"address": "module.x.scaleway_instance_ip.ip", "values": {"id": "b"}}
                        ],
                        "child_modules": [
                            {
                                "resources": [
                                    {
                                        "address": "module.x.module.y.scaleway_instance_server.s",
                                        "values": {"id": "c"},
                                    }
                                ]
                            }
                        ],
                    }
                ],
            }
        }
    }
    assert orph.state_addresses(nested) == [
        "module.x.module.y.scaleway_instance_server.s",
        "module.x.scaleway_instance_ip.ip",
        "scaleway_instance_server.app",
    ]


def test_empty_state_has_no_addresses() -> None:
    assert orph.state_addresses({"format_version": "1.0"}) == []
    assert orph.state_addresses({"values": {"root_module": {}}}) == []


def test_empty_state_has_no_ids() -> None:
    assert orph.state_server_ids({"format_version": "1.0"}) == set()


def test_orphan_is_server_missing_from_state() -> None:
    assert orph.orphan_ids([_srv("aaa"), _srv("zzz")], {"aaa"}, PREFIX) == ["zzz"]


def test_sweep_lists_stored_state_addresses_before_acting(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("aaa"), _vm("zzz")])
    cloud.install(monkeypatch)
    _, lines = _sweep()
    assert lines[0] == (
        "stored state: 2 resource(s): module.compute.scaleway_instance_ip.ip, "
        "scaleway_instance_server.app"
    )
    assert cloud.actions == [("zzz", "terminate")]


def test_sweep_reports_empty_stored_state(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("zzz", "stopped")])
    cloud.install(monkeypatch)
    _, lines = orph.sweep(ENV, {"format_version": "1.0"}, lock, sleep=_no_sleep)
    assert lines[0] == "stored state: 0 resource(s)"
    assert cloud.deleted_servers == ["zzz"]


def test_empty_state_makes_every_prefixed_server_an_orphan() -> None:
    servers = [_srv("a"), _srv("b", "budget-planner-drill-2")]
    assert orph.orphan_ids(servers, set(), PREFIX) == ["a", "b"]


def test_other_names_are_never_orphans() -> None:
    servers = [_srv("a", "budget-planner-prod"), _srv("b", "other")]
    assert orph.orphan_ids(servers, set(), PREFIX) == []


class FakeApi:
    def __init__(self, servers: list[dict[str, Any]]) -> None:
        self.servers = servers

    def get(self, url: str, headers: Any) -> Any:
        return {"servers": self.servers}


class Cloud:
    """Fake Scaleway: server list/GET, actions, DELETE, local and Block volumes.

    Mirrors the API: `terminate` and `poweroff` only on a running server, DELETE server only
    when stopped (else HTTP 400 with a body). Removal shows after `gone_after_polls` lists.
    """

    def __init__(
        self,
        servers: list[dict[str, Any]],
        *,
        gone_after_polls: int = 0,
        local: set[str] | None = None,
        block: dict[str, str] | None = None,
    ) -> None:
        self.servers = {s["id"]: dict(s) for s in servers}
        self.gone_after = gone_after_polls
        self.polls = 0
        self.actions: list[tuple[str, str]] = []
        self.deleted_servers: list[str] = []
        self.local = set(local or set())
        self.block = dict(block or {})
        self.deleted_volumes: list[str] = []
        self.pending: set[str] = set()

    def _remove(self, sid: str, *, with_local: bool) -> None:
        if with_local:
            for vol in (self.servers[sid].get("volumes") or {}).values():
                self.local.discard(vol["id"])
        self.pending.add(sid)

    def get(self, url: str, headers: Any) -> Any:
        path = url.split("?", maxsplit=1)[0]
        if "/block/v1/" in path:
            vid = path.rsplit("/", 1)[-1]
            if vid not in self.block:
                raise lock.LockError("GET volume failed: HTTP 404")
            return {"volume": {"status": self.block[vid], "references": []}}
        if "/volumes/" in path:
            vid = path.rsplit("/", 1)[-1]
            if vid not in self.local:
                raise lock.LockError("GET volume failed: HTTP 404")
            return {"volume": {"state": "available", "server": None}}
        if path.endswith("/servers"):
            self.polls += 1
            if self.pending and self.polls > self.gone_after:
                for sid in self.pending:
                    self.servers.pop(sid, None)
                self.pending.clear()
            return {"servers": list(self.servers.values())}
        sid = path.rsplit("/", 1)[-1]
        if sid not in self.servers:
            raise lock.LockError("GET server failed: HTTP 404")
        return {"server": self.servers[sid]}

    def request(self, method: str, url: str, headers: Any, body: Any = None) -> Any:
        if method == "DELETE" and "/volumes/" in url:
            vid = url.rsplit("/", 1)[-1]
            self.deleted_volumes.append(vid)
            self.block.pop(vid, None)
            self.local.discard(vid)
            return {}
        if method == "DELETE":
            sid = url.rsplit("/", 1)[-1]
            if self.servers[sid]["state"] not in ("stopped", "stopped in place"):
                raise lock.LockError("DELETE server failed: HTTP 400: server must be stopped")
            self.deleted_servers.append(sid)
            self._remove(sid, with_local=False)
            return {}
        sid = url.split("/")[-2]
        action = body["action"]
        self.actions.append((sid, action))
        state = self.servers[sid]["state"]
        if action == "terminate":
            if state != "running":
                raise lock.LockError("POST action failed: HTTP 400: server is not running")
            self._remove(sid, with_local=True)
        elif action == "poweroff":
            if state not in ("running", "locked", "stopping"):
                raise lock.LockError("POST action failed: HTTP 400: cannot poweroff")
            self.servers[sid]["state"] = "stopped"
        return {}

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(lock, "http_get", self.get)
        monkeypatch.setattr(lock, "http_request", self.request)


def _vm(sid: str, state: str = "running", **extra: Any) -> dict[str, Any]:
    return {"id": sid, "name": "budget-planner-drill-vm", "state": state, **extra}


def _no_sleep(_s: float) -> None:
    return None


def _sweep(**kwargs: Any) -> tuple[int, list[str]]:
    result: tuple[int, list[str]] = orph.sweep(
        ENV, _state("aaa"), lock, **{"sleep": _no_sleep, **kwargs}
    )
    return result


def test_running_orphan_is_terminated_and_only_orphans_are_touched(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_vm("aaa"), _vm("zzz"), {"id": "ppp", "name": "budget-planner-prod"}])
    cloud.install(monkeypatch)
    code, lines = _sweep()
    assert code == 0
    assert cloud.actions == [("zzz", "terminate")]
    assert "orphan drill server zzz: state=running state_detail=-" in lines


@pytest.mark.parametrize("state", ["stopped", "stopped in place"])
def test_stopped_orphan_is_deleted_not_terminated(
    monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    cloud = Cloud([_vm("zzz", state)])
    cloud.install(monkeypatch)
    code, _ = _sweep()
    assert code == 0
    assert cloud.actions == []
    assert cloud.deleted_servers == ["zzz"]


def test_stopped_orphan_local_volume_is_deleted_after_the_server(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vols = {"0": {"id": "vol-l", "volume_type": "l_ssd"}}
    cloud = Cloud([_vm("zzz", "stopped", volumes=vols)], local={"vol-l", "vol-other"})
    cloud.install(monkeypatch)
    code, lines = _sweep()
    assert code == 0
    assert cloud.deleted_volumes == ["vol-l"]
    assert "vol-other" in cloud.local
    assert "deleted detached local volume vol-l of an orphan server" in lines


def test_terminated_orphan_local_volume_is_already_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    vols = {"0": {"id": "vol-l", "volume_type": "l_ssd"}}
    cloud = Cloud([_vm("zzz", volumes=vols)], local={"vol-l"})
    cloud.install(monkeypatch)
    code, lines = _sweep()
    assert code == 0
    assert cloud.deleted_volumes == []
    assert "local volume vol-l already gone" in lines


def test_state_and_detail_are_logged_before_acting(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("zzz", "stopped", state_detail="never booted")])
    cloud.install(monkeypatch)
    _, lines = _sweep()
    assert "orphan drill server zzz: state=stopped state_detail=never booted" in lines


def test_transitional_server_is_awaited_then_terminated(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("zzz", "starting")])
    cloud.install(monkeypatch)

    def settle(_s: float) -> None:
        cloud.servers["zzz"]["state"] = "running"

    code, _ = _sweep(sleep=settle)
    assert code == 0
    assert cloud.actions == [("zzz", "terminate")]


def test_transitional_too_long_is_powered_off_then_deleted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_vm("zzz", "stopping")])
    cloud.install(monkeypatch)
    code, _ = _sweep(wait=20)
    assert code == 0
    assert cloud.actions == [("zzz", "poweroff")]
    assert cloud.deleted_servers == ["zzz"]


def test_locked_orphan_is_powered_off_then_deleted(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("zzz", "locked")])
    cloud.install(monkeypatch)
    code, _ = _sweep()
    assert code == 0
    assert cloud.actions == [("zzz", "poweroff")]
    assert cloud.deleted_servers == ["zzz"]


def test_refused_terminate_falls_back_to_poweroff_then_delete_and_keeps_the_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_vm("zzz")])
    cloud.install(monkeypatch)

    def request(method: str, url: str, headers: Any, body: Any = None) -> Any:
        if body == {"action": "terminate"}:
            raise lock.LockError("POST action failed: HTTP 400: locked by provisioning")
        return Cloud.request(cloud, method, url, headers, body)

    monkeypatch.setattr(lock, "http_request", request)
    code, lines = _sweep()
    assert code == 0
    assert cloud.deleted_servers == ["zzz"]
    assert any("HTTP 400: locked by provisioning" in line for line in lines)


def test_api_error_warns_with_the_body_and_the_run_fails_on_the_remaining_orphan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cloud = Cloud([_vm("zzz", "stopped")])
    cloud.install(monkeypatch)

    def always_fail(method: str, url: str, headers: Any, body: Any = None) -> Any:
        raise lock.LockError(f"{method} failed: HTTP 500: boom")

    monkeypatch.setattr(lock, "http_request", always_fail)
    code, lines = _sweep(wait=0)
    assert any(
        line.startswith("::warning::could not remove") and "HTTP 500: boom" in line
        for line in lines
    )
    assert code == 1


def test_sweep_waits_until_the_orphan_is_gone(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("zzz")], gone_after_polls=3)
    cloud.install(monkeypatch)
    sleeps: list[float] = []
    code, _ = _sweep(sleep=sleeps.append)
    assert code == 0
    assert len(sleeps) >= 2
    assert "zzz" not in cloud.servers


def test_sweep_fails_when_the_orphan_never_goes(monkeypatch: pytest.MonkeyPatch) -> None:
    cloud = Cloud([_vm("zzz")], gone_after_polls=10_000)
    cloud.install(monkeypatch)
    sleeps: list[float] = []
    code, lines = _sweep(wait=30, sleep=sleeps.append)
    assert code == 1
    assert lines[-1] == "::error::orphan drill server(s) still present: zzz"
    assert sleeps == [10, 10, 10]


def test_detached_block_volume_of_an_orphan_is_deleted_after_it_is_gone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    vols = {
        "0": {"id": "vol-sbs", "volume_type": "sbs_volume"},
        "1": {"id": "vol-scr", "volume_type": "scratch"},
    }
    cloud = Cloud(
        [_vm("zzz", volumes=vols)],
        gone_after_polls=1,
        block={"vol-sbs": "available", "vol-other": "available"},
    )
    cloud.install(monkeypatch)
    code, lines = _sweep()
    assert code == 0
    assert cloud.deleted_volumes == ["vol-sbs"]
    assert "vol-other" in cloud.block
    assert "deleted detached Block volume vol-sbs of an orphan server" in lines


def test_block_volume_still_in_use_is_left_alone(monkeypatch: pytest.MonkeyPatch) -> None:
    vols = {"0": {"id": "vol-sbs", "volume_type": "sbs_volume"}}
    cloud = Cloud([_vm("zzz", volumes=vols)], block={"vol-sbs": "in_use"})
    cloud.install(monkeypatch)
    code, lines = _sweep()
    assert code == 0
    assert cloud.deleted_volumes == []
    assert any(line.startswith("::warning::Block volume vol-sbs") for line in lines)


def test_no_orphan_means_nothing_is_touched(monkeypatch: pytest.MonkeyPatch) -> None:
    vols = {"0": {"id": "vol-sbs", "volume_type": "sbs_volume"}}
    cloud = Cloud([_vm("aaa", volumes=vols)], block={"vol-sbs": "available"})
    cloud.install(monkeypatch)
    code, _ = _sweep()
    assert code == 0
    assert cloud.actions == []
    assert cloud.deleted_volumes == []


def test_http_error_message_carries_the_response_body() -> None:
    payload = io.BytesIO(b'{"message":"server is stopped"}' + b"x" * 500)
    err = urllib.error.HTTPError("https://x/y", 400, "Bad", None, payload)  # type: ignore[arg-type]  # headers unused
    text = lock._error_body(err)
    assert text.startswith(': {"message":"server is stopped"}')
    assert len(text) <= 305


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
