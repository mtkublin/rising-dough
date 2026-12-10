"""Due-date reminders for `waiting` issues (T-MT61, ADR-0181).

A `waiting` issue carries one line (``check_issue.parse_wait``):
``Not before: YYYY-MM-DD``, ``Not before: next release after vX.Y.Z`` or ``Waits for: <event>``.
A run removes the flag from every issue that is due, comments once on it, and mails the
operator one list. With ``--digest`` (Mondays) it also mails every issue still waiting,
including the ``Waits for`` ones that only a person can resolve.

``plan`` is pure; ``main`` is the thin edge used by ``.github/workflows/due-dates.yml``:
``gh`` for issues and releases, ``ScalewayTemMailSender`` (the outbound-mail owner) for mail.

Usage: due_dates.py --today YYYY-MM-DD [--digest] [--dry-run]
       Mail env: NOTIFY_SCW_SECRET_KEY, NOTIFY_SCW_PROJECT_ID, NOTIFY_TO.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
import os
import re
import subprocess  # nosec B404
import sys
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType
from typing import Any

from pydantic import SecretStr

from budget_planner.adapters.mail.scaleway_tem import ScalewayTemMailSender
from budget_planner.domain.ports import MailMessage


def _load_check_issue() -> ModuleType:
    path = Path(__file__).resolve().parent / "check_issue.py"
    spec = importlib.util.spec_from_file_location("check_issue", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("check_issue", module)
    spec.loader.exec_module(module)
    return module


check_issue = _load_check_issue()
WAITING: str = check_issue.WAITING
MAIL_FROM = "noreply@rising-dough.eu"
_VERSION = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")


@dataclass(frozen=True)
class Item:
    number: int
    title: str
    url: str
    line: str  # the wait line, or "(no Not before / Waits for line)"
    due: bool


@dataclass(frozen=True)
class Plan:
    due: tuple[Item, ...]
    waiting: tuple[Item, ...]  # still waiting after this run


@dataclass(frozen=True)
class Mail:
    subject: str
    body: str


def version(tag: str) -> tuple[int, int, int] | None:
    match = _VERSION.match(tag)
    if match is None:
        return None
    major, minor, patch = (int(g) for g in match.groups())
    return (major, minor, patch)


def is_due(wait: Any, today: dt.date, releases: Sequence[str]) -> bool:
    """A date is due on that day; a release wait once a newer release tag exists."""
    if wait is None or wait.kind in ("event", "invalid"):
        return False
    if wait.kind == "date":
        return dt.date.fromisoformat(wait.value) <= today
    after = version(wait.value)
    tags = [v for v in (version(t) for t in releases) if v is not None]
    return after is not None and any(v > after for v in tags)


def plan(issues: Sequence[dict[str, Any]], today: dt.date, releases: Sequence[str]) -> Plan:
    due: list[Item] = []
    waiting: list[Item] = []
    for issue in sorted(issues, key=lambda i: int(i["number"])):
        wait = check_issue.parse_wait(issue.get("body") or "")
        line = wait.line if wait else "(no Not before / Waits for line)"
        item = Item(int(issue["number"]), issue["title"], issue["url"], line, False)
        if is_due(wait, today, releases):
            due.append(Item(item.number, item.title, item.url, line, True))
        else:
            waiting.append(item)
    return Plan(tuple(due), tuple(waiting))


def comment(item: Item) -> str:
    return (
        f"Due ({item.line}): the `{WAITING}` flag is removed, so the issue can move to Todo. "
        "Check the acceptance criteria still hold first. Auto-posted by `due-dates.yml`."
    )


def _lines(items: Sequence[Item]) -> list[str]:
    return [f"- #{i.number} {i.title}\n  {i.line}\n  {i.url}" for i in items]


def mail(result: Plan, today: dt.date, *, digest: bool) -> Mail | None:
    """One mail per run: due items when any, plus the waiting list on digest runs."""
    if not result.due and not digest:
        return None
    parts: list[str] = []
    if result.due:
        parts += ["Now due (flag removed, ready for Todo):", *_lines(result.due), ""]
    if digest:
        parts += ["Still waiting:", *(_lines(result.waiting) or ["- none"]), ""]
    parts.append(f"Sent by due-dates.yml on {today.isoformat()}.")
    if result.due:
        subject = f"Rising Dough: {len(result.due)} waiting task(s) now due"
    else:
        subject = f"Rising Dough: {len(result.waiting)} task(s) waiting"
    return Mail(subject, "\n".join(parts))


def gh(*args: str) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)  # noqa: S603, S607  # nosec B603 B607 (fixed gh argv, no shell)
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)}: {proc.stderr.strip()}")
    return proc.stdout


def _send(message: Mail) -> None:
    sender = ScalewayTemMailSender(
        secret_key=SecretStr(os.environ["NOTIFY_SCW_SECRET_KEY"]),
        project_id=os.environ["NOTIFY_SCW_PROJECT_ID"],
        from_email=MAIL_FROM,
    )
    sender.send(MailMessage(to=os.environ["NOTIFY_TO"], subject=message.subject, body=message.body))


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--today", required=True, type=dt.date.fromisoformat)
    parser.add_argument("--digest", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    issues = json.loads(
        gh(
            "issue",
            "list",
            "--state",
            "open",
            "--label",
            WAITING,
            "--limit",
            "200",
            "--json",
            "number,title,url,body",
        )
    )
    releases = gh("release", "list", "--limit", "20", "--json", "tagName", "--jq", ".[].tagName")
    result = plan(issues, args.today, releases.split())
    message = mail(result, args.today, digest=args.digest)
    for item in result.due:
        print(f"due #{item.number}: {item.line}")
    for item in result.waiting:
        print(f"waiting #{item.number}: {item.line}")
    if args.dry_run:
        if message:
            print(f"--- mail (dry run): {message.subject}\n{message.body}")
        return 0
    if message:
        # Mail first: when it fails the flags stay and the next run retries the same list.
        _send(message)
        print(f"mailed: {message.subject}")
    for item in result.due:
        gh("issue", "edit", str(item.number), "--remove-label", WAITING)
        gh("issue", "comment", str(item.number), "--body", comment(item))
    return 0


if __name__ == "__main__":
    sys.exit(main())
