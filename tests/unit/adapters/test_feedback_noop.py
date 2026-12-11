"""``NoopFeedbackSink`` and the recording fake (T-FB14)."""

from budget_planner.adapters.feedback.noop import NOOP_ISSUE_REF, NoopFeedbackSink
from budget_planner.config import Settings
from budget_planner.domain.ports import FeedbackIssue, IssueRef, IssueSummary
from budget_planner.web.app import create_app
from tests.fakes.feedback_sink import RecordingFeedbackSink


def test_noop_returns_fixed_ref_and_records_nothing() -> None:
    sink = NoopFeedbackSink()
    issue = FeedbackIssue(title="t", body="b", marker="m1")
    assert sink.file_report(issue) == IssueRef(number=0, url="")
    assert sink.file_report(issue) is NOOP_ISSUE_REF
    posted = sink.post_snapshot_parts(NOOP_ISSUE_REF, ["part"])
    assert (posted.url, posted.comment_ids) == ("", ())
    sink.update_issue_body(NOOP_ISSUE_REF, "body")
    assert sink.find_reports("m1") == []


def test_recording_sink_keeps_calls() -> None:
    sink = RecordingFeedbackSink()
    ref = sink.file_report(FeedbackIssue(title="t", body="b", marker="m1"))
    assert ref == IssueRef(number=1, url="https://example.invalid/issues/1")
    posted = sink.post_snapshot_parts(ref, ["p1", "p2"])
    assert posted.url == "https://example.invalid/issues/1#issuecomment-1"
    assert posted.comment_ids == ("1-1", "1-2")
    assert sink.comments == {1: ["p1", "p2"]}
    assert sink.find_reports("m1") == [
        IssueSummary(
            number=1, url="https://example.invalid/issues/1", title="t", state="open", body="b"
        )
    ]
    assert sink.find_reports("other") == []
    sink.note_snapshot_failed(ref)
    assert sink.failed_snapshots == [IssueRef(number=1, url="https://example.invalid/issues/1")]


def test_settings_defaults_off_and_secret() -> None:
    cfg = Settings(_env_file=None)
    assert cfg.feedback_enabled is False
    assert cfg.feedback_github_token.get_secret_value() == ""
    assert cfg.feedback_marker_key.get_secret_value() == ""


def test_app_injects_noop_sink_when_switch_off() -> None:
    app = create_app(settings=Settings(_env_file=None))
    assert isinstance(app.state.feedback_sink, NoopFeedbackSink)
