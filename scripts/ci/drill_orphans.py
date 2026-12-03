"""Drill orphan servers: terminate what Terraform state does not know, then verify (ADR-0101).

A cancelled `terraform apply` can leave a Scaleway server that exists in the drill project
but never reached state (the create call was still running). `terraform destroy` cannot
remove it, and the drill lock refuses the next drill while it is up. `drill-destroy.yml`
runs, inside the drill concurrency group (no apply can be live):

  sweep   stdin = `terraform show -json` (state). Lists servers named `budget-planner-drill*`
          in SCW_DEFAULT_PROJECT_ID and terminates those whose id is NOT in state.
          Transitional servers are awaited; a refused `terminate` falls back to `poweroff`
          then `terminate`; an API error warns and continues. Then it waits (--wait) until
          the orphans are gone (the destroy needs their IP and security group), exit 1 if not.
          `terminate` deletes the server and its l_ssd volumes only; Block (sbs_volume) root
          volumes the orphan had are then deleted when `available` (detached). Volumes are
          identified by the orphan's own attachment, not by name. Flexible IPs stay and the
          destroy removes the ones in state.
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


def _server_state(lock: ModuleType, env: Mapping[str, str], server_id: str) -> str:
    url = f"{lock.SCW_API}/zones/{_zone(env, lock)}/servers/{server_id}"
    return str(lock.http_get(url, _headers(env)).get("server", {}).get("state") or "")


def _wait_state(
    lock: ModuleType,
    env: Mapping[str, str],
    server_id: str,
    done: Callable[[str], bool],
    *,
    wait: int,
    sleep: Callable[[float], None],
) -> bool:
    waited = 0
    while not done(_server_state(lock, env, server_id)):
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
    sleep: Callable[[float], None],
) -> list[str]:
    """Terminate one orphan; on refusal poweroff then terminate; never raises (warns).

    Source: scaleway-sdk-go api/instance/v1/instance_sdk.go (and the Instance API reference
    "Perform action on a server"): ServerState is running | stopped | stopped in place |
    starting | stopping | locked; ServerAction includes poweroff and terminate, posted to
    /instance/v1/zones/{zone}/servers/{id}/action. `terminate` is asynchronous, deletes the
    server and its l_ssd (local) volumes; Block (sbs_volume) volumes are detached and kept.
    A transitional state (starting, stopping) is awaited before terminating.
    """
    sid = _bare_id(server.get("id"))
    try:
        if str(server.get("state")) in TRANSITIONAL:
            _wait_state(
                lock, env, sid, lambda st: st not in TRANSITIONAL, wait=SETTLE_SECONDS, sleep=sleep
            )
        try:
            _action(lock, env, sid, "terminate")
        except lock.LockError as first:
            lines = [f"::warning::terminate {sid} refused ({first}); trying poweroff first"]
            _action(lock, env, sid, "poweroff")
            _wait_state(
                lock,
                env,
                sid,
                lambda st: st.startswith("stopped"),
                wait=SETTLE_SECONDS,
                sleep=sleep,
            )
            _action(lock, env, sid, "terminate")
            return lines
    except lock.LockError as exc:
        return [f"::warning::could not terminate orphan drill server {sid}: {exc}; continuing"]
    return []


def _block_volume_ids(server: Mapping[str, Any]) -> list[str]:
    volumes = server.get("volumes") or {}
    return [
        str(vol["id"])
        for vol in volumes.values()
        if vol.get("id") and vol.get("volume_type") == "sbs_volume"
    ]


def delete_detached_volume(lock: ModuleType, env: Mapping[str, str], volume_id: str) -> str:
    """Delete one Block volume that belonged to an orphan, only when it is `available`.

    Source: scaleway-sdk-go api/block/v1/block_sdk.go: VolumeStatus available | in_use |
    deleting | ...; GET and DELETE /block/v1/zones/{zone}/volumes/{id}.
    """
    url = f"{lock.SCW_BLOCK_API}/zones/{_zone(env, lock)}/volumes/{volume_id}"
    try:
        volume = lock.http_get(url, _headers(env)).get("volume") or {}
        status = str(volume.get("status") or "")
        if status in ("deleting", "deleted"):
            return f"Block volume {volume_id} already {status}"
        if status != "available" or volume.get("references"):
            return f"::warning::Block volume {volume_id} is {status} or attached; left alone"
        lock.http_request("DELETE", url, _headers(env))
    except lock.LockError as exc:
        return f"::warning::Block volume {volume_id} not deleted: {exc}"
    return f"deleted detached Block volume {volume_id} of an orphan server"


def sweep(
    env: Mapping[str, str],
    show_json: Mapping[str, Any],
    lock: ModuleType,
    *,
    wait: int = SETTLE_SECONDS,
    sleep: Callable[[float], None] = time.sleep,
) -> tuple[int, list[str]]:
    """Terminate orphans, wait until they are gone (the destroy needs their IP and security
    group free), then delete the Block volumes they leave behind (only those attached to an
    orphan, only while `available`). Exit 1 while an orphan remains."""
    servers = lock.list_drill_servers(env, lock.http_get)
    ids = orphan_ids(servers, state_server_ids(show_json), lock.SERVER_PREFIX)
    orphans = [s for s in servers if _bare_id(s.get("id")) in ids]
    lines = [f"{len(servers)} drill server(s) in the project, {len(ids)} not in state"]
    volumes = [vol for s in orphans for vol in _block_volume_ids(s)]
    for server in orphans:
        lines.append(
            f"::warning::terminating orphan drill server {_bare_id(server.get('id'))} (no state)"
        )
        lines.extend(remove_server(lock, env, server, sleep=sleep))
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
    lines.extend(delete_detached_volume(lock, env, vol) for vol in volumes)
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
