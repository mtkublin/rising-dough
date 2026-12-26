"""Guide sub-task ticks (#805), split from `services.guide` so a feature service can tick one.

`services.guide` reads facts from the planned service, so the planned service cannot import it;
this module needs only the guide repository and the domain catalogue.
"""

from __future__ import annotations

import json
import sqlite3

from budget_planner.domain import guide
from budget_planner.repositories import guide as guide_repo
from budget_planner.repositories._shared import transaction as db_transaction


def record_task(conn: sqlite3.Connection, user_id: int, step: str, task: str) -> None:
    """Tick a sub-task of `step`; ticking it again changes nothing.

    A step the catalogue removed (the theme task of the former step 1, now in the welcome)
    records nothing, so an old page never fails on it.
    """
    if step in guide.REMOVED_STEPS:
        return
    if step not in guide.STEP_KEYS:
        raise ValueError(f"unknown guide step: {step}")
    with db_transaction(conn):
        old = guide_repo.get_step(conn, user_id, step)
        tasks: list[str] = json.loads(old.tasks_json) if old and old.tasks_json else []
        if task in tasks:
            return
        guide_repo.save_step(
            conn,
            user_id,
            step,
            status=old.status if old is not None else "todo",
            done_at=old.done_at if old is not None else None,
            reason=old.reason if old is not None else None,
            tasks_json=json.dumps([*tasks, task]),
        )


def record_task_if_active(conn: sqlite3.Connection, user_id: int, step: str, task: str) -> None:
    """Tick the sub-task only while the user's guide is running; otherwise record nothing."""
    state = guide_repo.get_state(conn, user_id)
    if state is not None and state.status == "in_progress":
        record_task(conn, user_id, step, task)
