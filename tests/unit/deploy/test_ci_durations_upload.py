"""The `durations` job of ci.yml must upload `.test_durations` (T-CR07).

upload-artifact v4.4+ skips hidden files unless told otherwise; run 47916954189
produced no artifact because of it. Both settings are pinned so it cannot regress.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

CI = Path(__file__).resolve().parents[3] / ".github" / "workflows" / "ci.yml"


def _upload_step() -> dict[str, Any]:
    wf: dict[str, Any] = yaml.safe_load(CI.read_text())
    steps = wf["jobs"]["durations"]["steps"]
    uploads = [s for s in steps if str(s.get("uses", "")).startswith("actions/upload-artifact@")]
    assert len(uploads) == 1
    step: dict[str, Any] = uploads[0]
    return step


def test_durations_upload_includes_hidden_file_and_fails_if_missing() -> None:
    with_ = _upload_step()["with"]
    assert with_["name"] == "test-durations"
    assert with_["path"] == ".test_durations"
    assert with_["include-hidden-files"] is True
    assert with_["if-no-files-found"] == "error"
    assert with_["retention-days"] == 30


def test_committed_durations_are_strict_json_for_the_shards() -> None:
    """pytest-split parses .test_durations strictly; e2e and visual keys are dead weight."""
    path = CI.parents[2] / ".test_durations"
    with path.open(encoding="utf-8") as fh:
        data = json.load(fh)
    assert isinstance(data, dict)
    assert data
    assert all(isinstance(k, str) and isinstance(v, float) for k, v in data.items())
    assert not [k for k in data if k.startswith(("tests/e2e/", "tests/visual/"))]
