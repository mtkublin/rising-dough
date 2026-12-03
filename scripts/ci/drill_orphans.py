"""Drill orphan servers: terminate what Terraform state does not know, then verify (ADR-0101).

A cancelled `terraform apply` can leave a Scaleway server that exists in the drill project
but never reached state (the create call was still running). `terraform destroy` cannot
remove it, and the drill lock refuses the next drill while it is up. `drill-destroy.yml`
runs, inside the drill concurrency group (no apply can be live):

  sweep   stdin = `terraform show -json` (state). Lists servers named `budget-planner-drill*`
          in SCW_DEFAULT_PROJECT_ID and terminates those whose id is NOT in state.
          `terminate` deletes the server and its attached volumes; flexible IPs stay and
          the destroy removes the ones in state.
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


def terminate(lock: ModuleType, env: Mapping[str, str], server_id: str) -> None:
    zone = env.get("SCW_ZONE") or lock.DEFAULT_ZONE
    url = f"{lock.SCW_API}/zones/{zone}/servers/{server_id}/action"
    headers = {"X-Auth-Token": env["SCW_SECRET_KEY"], "Content-Type": "application/json"}
    lock.http_request("POST", url, headers, {"action": "terminate"})


def sweep(
    env: Mapping[str, str],
    show_json: Mapping[str, Any],
    lock: ModuleType,
    *,
    kill: Callable[..., None],
) -> tuple[int, list[str]]:
    servers = lock.list_drill_servers(env, lock.http_get)
    orphans = orphan_ids(servers, state_server_ids(show_json), lock.SERVER_PREFIX)
    lines = [f"{len(servers)} drill server(s) in the project, {len(orphans)} not in state"]
    for server_id in orphans:
        lines.append(f"::warning::terminating orphan drill server {server_id} (not in state)")
        kill(lock, env, server_id)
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
            code, lines = sweep(environ, json.load(sys.stdin), lock, kill=terminate)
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
