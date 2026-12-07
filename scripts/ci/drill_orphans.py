"""Drill orphan servers: terminate what Terraform state does not know, then verify (ADR-0101).

A cancelled `terraform apply` can leave a Scaleway server that exists in the drill project
but never reached state (the create call was still running). `terraform destroy` cannot
remove it, and the drill lock refuses the next drill while it is up. `drill-sweeper.yml`
(manual dispatch) runs, inside the drill concurrency group (no apply can be live):

  sweep   stdin = `terraform show -json` (state). Lists servers named `budget-planner-drill*`
          in SCW_DEFAULT_PROJECT_ID and terminates those whose id is NOT in state.
          By state: running -> `terminate`; stopped -> DELETE the server; starting/stopping
          is awaited; locked, stuck or a refused terminate -> `poweroff`, then DELETE. An API
          error warns (with the response body) and continues. Then it waits (--wait) until
          the orphans are gone (the destroy needs their IP and security group), exit 1 if not.
          Volumes the orphan leaves (l_ssd after a DELETE, sbs_volume after either) are
          deleted when unused, identified by the orphan's own attachment, not by name.
          Flexible IPs stay and the destroy removes the ones in state.
  verify  after the destroy: fails (exit 1) while any prefixed server remains, polling up
          to --wait seconds (terminate is asynchronous).

Env: SCW_SECRET_KEY, SCW_DEFAULT_PROJECT_ID, [SCW_ZONE]. Stdlib only. Never prints a secret
nor any state value other than server ids. Exit 0 ok, 1 servers remain, 2 API/input error.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

SERVER_TYPE = "scaleway_instance_server"
EXIT_OK = 0
EXIT_REMAIN = 1
EXIT_ERROR = 2
POLL_SECONDS = 10
SETTLE_SECONDS = 180
TRANSITIONAL = frozenset({"starting", "stopping"})
STOPPED = frozenset({"stopped", "stopped in place"})


def _load_lock() -> ModuleType:
    path = Path(__file__).resolve().parent / "drill_lock.py"
    spec = importlib.util.spec_from_file_location("drill_lock", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path.name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _bare_id(value: object) -> str:
    """`pl-waw-2/<uuid>` (provider id) or `<uuid>` -> `<uuid>`."""
    return str(value or "").rsplit("/", 1)[-1]


def _module_resources(module: Mapping[str, Any]) -> Iterable[Mapping[str, Any]]:
    yield from module.get("resources") or []
    for child in module.get("child_modules") or []:
        yield from _module_resources(child)


def state_addresses(show_json: Mapping[str, Any]) -> list[str]:
    """Resource addresses (no attribute values) of a `terraform show -json` state document."""
    root = (show_json.get("values") or {}).get("root_module") or {}
    return sorted(str(res["address"]) for res in _module_resources(root) if res.get("address"))


def state_server_ids(show_json: Mapping[str, Any]) -> set[str]:
    """Server ids recorded in a `terraform show -json` state document."""
    root = (show_json.get("values") or {}).get("root_module") or {}
    return {
        _bare_id((res.get("values") or {}).get("id"))
        for res in _module_resources(root)
        if res.get("type") == SERVER_TYPE and (res.get("values") or {}).get("id")
    }


def orphan_ids(servers: Sequence[Mapping[str, Any]], state_ids: set[str], prefix: str) -> list[str]:
    """Ids of prefixed servers that state does not hold. Other names are never touched."""
    return sorted(
        _bare_id(server.get("id"))
        for server in servers
        if str(server.get("name") or "").startswith(prefix)
        and server.get("id")
        and _bare_id(server["id"]) not in state_ids
    )


def _headers(env: Mapping[str, str]) -> dict[str, str]:
    return {"X-Auth-Token": env["SCW_SECRET_KEY"], "Content-Type": "application/json"}


def _zone(env: Mapping[str, str], lock: ModuleType) -> str:
    return env.get("SCW_ZONE") or lock.DEFAULT_ZONE


def _action(lock: ModuleType, env: Mapping[str, str], server_id: str, action: str) -> None:
    url = f"{lock.SCW_API}/zones/{_zone(env, lock)}/servers/{server_id}/action"
    lock.http_request("POST", url, _headers(env), {"action": action})


def _server_info(lock: ModuleType, env: Mapping[str, str], server_id: str) -> Mapping[str, Any]:
    url = f"{lock.SCW_API}/zones/{_zone(env, lock)}/servers/{server_id}"
    info: Mapping[str, Any] = lock.http_get(url, _headers(env)).get("server") or {}
    return info


def _delete_server(lock: ModuleType, env: Mapping[str, str], server_id: str) -> None:
    lock.http_request(
        "DELETE", f"{lock.SCW_API}/zones/{_zone(env, lock)}/servers/{server_id}", _headers(env)
    )


def _settle(
    lock: ModuleType,
    env: Mapping[str, str],
    server_id: str,
    done: Callable[[str], bool],
    *,
    wait: int,
    sleep: Callable[[float], None],
) -> bool:
    waited = 0
    while not done(str(_server_info(lock, env, server_id).get("state") or "")):
        if waited >= wait:
            return False
        sleep(POLL_SECONDS)
        waited += POLL_SECONDS
    return True


def remove_server(
    lock: ModuleType,
    env: Mapping[str, str],
    server: Mapping[str, Any],
    *,
    wait: int = SETTLE_SECONDS,
    sleep: Callable[[float], None],
) -> list[str]:
    """Remove one orphan by its state; never raises (an API error is a warning).

    Sources: scaleway-sdk-go api/instance/v1/instance_sdk.go (ServerState running | stopped |
    stopped in place | starting | stopping | locked; ServerAction poweroff, terminate) and
    scaleway-cli internal/namespaces/instance/v1/custom_server_delete.go (`server delete`:
    optional poweroff, then DELETE /servers/{id}, then each volume deleted on its own;
    `server terminate` is the POST action, intended for a running server).

      running           POST terminate (async; deletes the server and its l_ssd volumes)
      stopped variants  DELETE the server (volumes stay; the sweep deletes them after)
      starting/stopping wait up to `wait`, then re-evaluate; still transitional -> poweroff
      locked / unknown / a refused terminate -> poweroff, wait for stopped, then DELETE
    """
    sid = _bare_id(server.get("id"))
    lines: list[str] = []
    try:
        waited = 0
        seen = ""
        while True:
            info = _server_info(lock, env, sid)
            state = str(info.get("state") or "")
            if state != seen:
                detail = info.get("state_detail") or "-"
                lines.append(f"orphan drill server {sid}: state={state} state_detail={detail}")
                seen = state
            if state == "running":
                try:
                    _action(lock, env, sid, "terminate")
                except lock.LockError as exc:
                    lines.append(f"::warning::terminate {sid} refused ({exc}); trying poweroff")
                    break
                return lines
            if state in STOPPED:
                _delete_server(lock, env, sid)
                return lines
            if state in TRANSITIONAL and waited < wait:
                sleep(POLL_SECONDS)
                waited += POLL_SECONDS
                continue
            break  # locked, unknown, or transitional for too long
        _action(lock, env, sid, "poweroff")
        if _settle(lock, env, sid, lambda st: st in STOPPED, wait=wait, sleep=sleep):
            _delete_server(lock, env, sid)
        else:
            lines.append(f"::warning::orphan drill server {sid} did not stop after poweroff")
    except lock.LockError as exc:
        if "HTTP 404" not in str(exc):  # 404 = already gone
            lines.append(
                f"::warning::could not remove orphan drill server {sid}: {exc}; continuing"
            )
    return lines


def _volumes(server: Mapping[str, Any]) -> list[tuple[str, str]]:
    """(id, type) of the volumes attached to a server, scratch excluded."""
    found = [
        (str(vol["id"]), str(vol.get("volume_type") or ""))
        for vol in (server.get("volumes") or {}).values()
        if vol.get("id") and vol.get("volume_type") != "scratch"
    ]
    return sorted(found)


def delete_detached_volume(
    lock: ModuleType, env: Mapping[str, str], volume_id: str, volume_type: str
) -> str:
    """Delete one volume that belonged to an orphan, only when nothing uses it.

    Source: scaleway-cli `serverDeleteVolume`: sbs_volume via the Block API (wait `available`,
    DELETE /block/v1/zones/{zone}/volumes/{id}); other types via the Instance API
    (DELETE /instance/v1/zones/{zone}/volumes/{id}). A volume the terminate action already
    removed answers 404.
    """
    block = volume_type == "sbs_volume"
    base = lock.SCW_BLOCK_API if block else lock.SCW_API
    url = f"{base}/zones/{_zone(env, lock)}/volumes/{volume_id}"
    kind = "Block" if block else "local"
    try:
        volume = lock.http_get(url, _headers(env)).get("volume") or {}
        if block:
            status = str(volume.get("status") or "")
            free = status == "available" and not volume.get("references")
        else:
            status = str(volume.get("state") or "")
            free = not volume.get("server")
        if not free:
            return f"::warning::{kind} volume {volume_id} is {status} or attached; left alone"
        lock.http_request("DELETE", url, _headers(env))
    except lock.LockError as exc:
        if "HTTP 404" in str(exc):
            return f"{kind} volume {volume_id} already gone"
        return f"::warning::{kind} volume {volume_id} not deleted: {exc}"
    return f"deleted detached {kind} volume {volume_id} of an orphan server"


def sweep(
    env: Mapping[str, str],
    show_json: Mapping[str, Any],
    lock: ModuleType,
    *,
    wait: int = SETTLE_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[int, list[str]]:
    """Remove orphans (see `remove_server`), wait until they are gone (the destroy needs their
    IP and security group free), then delete the volumes they leave behind (only those attached
    to an orphan, only when unused). Exit 1 while an orphan remains."""
    servers = lock.list_drill_servers(env, lock.http_get)
    ids = orphan_ids(servers, state_server_ids(show_json), lock.SERVER_PREFIX)
    orphans = [s for s in servers if _bare_id(s.get("id")) in ids]
    addresses = state_addresses(show_json)
    lines = [
        f"stored state: {len(addresses)} resource(s)"
        + (f": {', '.join(addresses)}" if addresses else ""),
        f"{len(servers)} drill server(s) in the project, {len(ids)} not in state",
    ]
    volumes = [vol for s in orphans for vol in _volumes(s)]
    for server in orphans:
        lines.append(
            f"::warning::terminating orphan drill server {_bare_id(server.get('id'))} (no state)"
        )
        lines.extend(remove_server(lock, env, server, wait=wait, sleep=sleep))
    waited = 0
    while ids:
        present = {_bare_id(s.get("id")) for s in lock.list_drill_servers(env, lock.http_get)}
        left = [i for i in ids if i in present]
        if not left:
            break
        if waited >= wait:
            lines.append(f"::error::orphan drill server(s) still present: {', '.join(left)}")
            return EXIT_REMAIN, lines
        sleep(POLL_SECONDS)
        waited += POLL_SECONDS
    lines.extend(delete_detached_volume(lock, env, vid, vtype) for vid, vtype in volumes)
    return EXIT_OK, lines


def verify(
    env: Mapping[str, str],
    lock: ModuleType,
    *,
    wait: int,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[int, list[str]]:
    waited = 0
    while True:
        servers = lock.list_drill_servers(env, lock.http_get)
        if not servers:
            return EXIT_OK, ["no drill server remains"]
        if waited >= wait:
            ids = ", ".join(_bare_id(s.get("id")) for s in servers)
            return EXIT_REMAIN, [f"::error::drill server(s) remain after destroy: {ids}"]
        sleep(POLL_SECONDS)
        waited += POLL_SECONDS


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("sweep", "verify"))
    parser.add_argument("--wait", type=int, default=180)
    args = parser.parse_args(argv)
    environ = os.environ if env is None else env
    lock = _load_lock()
    try:
        if args.command == "sweep":
            code, lines = sweep(environ, json.load(sys.stdin), lock, wait=args.wait)
        else:
            code, lines = verify(environ, lock, wait=args.wait)
    except (lock.LockError, ValueError, KeyError) as exc:
        print(f"::error::drill orphan {args.command} failed: {exc}")
        return EXIT_ERROR
    for line in lines:
        print(line)
    return code


if __name__ == "__main__":
    sys.exit(main())
