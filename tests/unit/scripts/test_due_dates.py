"""Due-date reminders for `waiting` issues (T-MT61). Pure functions, no gh, no mail."""

from __future__ import annotations

import datetime as dt
import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
_spec = importlib.util.spec_from_file_location("due_dates", ROOT / "scripts/issues/due_dates.py")
assert _spec is not None and _spec.loader is not None
dd = importlib.util.module_from_spec(_spec)
sys.modules["due_dates"] = dd
_spec.loader.exec_module(dd)

TODAY = dt.date(2027, 1, 9)
RELEASES = ["v3.5.0", "v3.4.2"]


def issue(number: int, line: str) -> dict[str, object]:
    return {
        "number": number,
        "title": f"T-MT{number} Task",
        "url": f"https://github.com/o/r/issues/{number}",
        "body": f"### Links\n\n- Parent: #186\n{line}\n",
    }


@pytest.mark.parametrize(
    ("line", "releases", "due"),
    [
        ("- Not before: 2027-01-09", RELEASES, True),
        ("- Not before: 2027-01-10", RELEASES, False),
        ("- Not before: next release after v3.5.0", RELEASES, False),
        ("- Not before: next release after v3.5.0", ["v3.5.1", *RELEASES], True),
        ("- Not before: next release after v3.5.0", ["v3.10.0", "nightly"], True),
        ("- Waits for: the starter release", ["v9.0.0"], False),
        ("- Not before: soon", RELEASES, False),
        ("no line", RELEASES, False),
    ],
)
def test_is_due(line: str, releases: list[str], due: bool) -> None:
    result = dd.plan([issue(1, line)], TODAY, releases)
    assert [i.number for i in result.due] == ([1] if due else [])
    assert [i.number for i in result.waiting] == ([] if due else [1])


def test_plan_sorts_and_keeps_the_line() -> None:
    result = dd.plan(
        [issue(185, "- Waits for: the starter release"), issue(97, "- Not before: 2027-01-09")],
        TODAY,
        RELEASES,
    )
    assert [(i.number, i.line, i.due) for i in result.due] == [(97, "Not before: 2027-01-09", True)]
    assert [(i.number, i.line) for i in result.waiting] == [(185, "Waits for: the starter release")]


def test_no_mail_when_nothing_due_and_no_digest() -> None:
    result = dd.plan([issue(185, "- Waits for: x")], TODAY, RELEASES)
    assert dd.mail(result, TODAY, digest=False) is None


def test_due_mail_lists_the_due_issue() -> None:
    result = dd.plan([issue(97, "- Not before: 2027-01-09")], TODAY, RELEASES)
    message = dd.mail(result, TODAY, digest=False)
    assert message.subject == "Rising Dough: 1 waiting task(s) now due"
    assert message.body == (
        "Now due (flag removed, ready for Todo):\n"
        "- #97 T-MT97 Task\n  Not before: 2027-01-09\n  https://github.com/o/r/issues/97\n"
        "\n"
        "Sent by due-dates.yml on 2027-01-09."
    )


def test_digest_lists_everything_still_waiting() -> None:
    result = dd.plan([issue(185, "- Waits for: x"), issue(9, "nothing")], TODAY, RELEASES)
    message = dd.mail(result, TODAY, digest=True)
    assert message.subject == "Rising Dough: 2 task(s) waiting"
    assert message.body.splitlines()[:4] == [
        "Still waiting:",
        "- #9 T-MT9 Task",
        "  (no Not before / Waits for line)",
        "  https://github.com/o/r/issues/9",
    ]


def test_empty_digest_says_none() -> None:
    message = dd.mail(dd.plan([], TODAY, RELEASES), TODAY, digest=True)
    assert message.body == "Still waiting:\n- none\n\nSent by due-dates.yml on 2027-01-09."


def test_comment_names_the_line() -> None:
    item = dd.Item(97, "T", "u", "Not before: 2027-01-09", True)
    assert dd.comment(item) == (
        "Due (Not before: 2027-01-09): the `waiting` flag is removed, so the issue can move "
        "to Todo. Check the acceptance criteria still hold first. Auto-posted by `due-dates.yml`."
    )
