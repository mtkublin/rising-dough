"""Prod mail preflight decisions and output lines (T-MT58, #558)."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

_PATH = Path(__file__).resolve().parents[3] / "scripts" / "ci" / "mail_preflight.py"


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("mail_preflight", _PATH)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = _load()

PID = "11111111-2222-3333-4444-555555555555"
DOMAIN = "rising-dough.eu"
DKIM = f"{PID}._domainkey"
NO_DOMAINS: dict[str, Any] = {"domains": []}
ONE_DOMAIN: dict[str, Any] = {"domains": [{"id": "dom-1", "name": DOMAIN}]}
NO_RECORDS: dict[str, Any] = {"records": []}
TXT_FAIL = (
    f"MAIL-PREFLIGHT: FAIL 1 unmanaged TXT record(s) at {DKIM}.rising-dough.eu "
    "(TEM validation times out): delete them in the DNS zone first"
)


def _txt(n: int) -> dict[str, Any]:
    return {"records": [{"name": DKIM, "type": "TXT", "data": f"k{i}"} for i in range(n)]}


def _fetch(domains: Any, records: Any, offer: Any = None) -> Any:
    def fetch(url: str) -> Any:
        if "offer-subscription" in url:
            answer = offer
        elif "/domains?" in url:
            answer = domains
        else:
            answer = records
        if isinstance(answer, Exception):
            raise answer
        return answer

    return fetch


def _run(fetch: Any, *, in_state: bool, check_offer: bool = False) -> list[str]:
    lines: list[str] = M.run(
        fetch=fetch, domain=DOMAIN, project_id=PID, in_state=in_state, check_offer=check_offer
    )
    return lines


def test_pass_fresh_project() -> None:
    assert _run(_fetch(NO_DOMAINS, NO_RECORDS), in_state=False) == ["MAIL-PREFLIGHT: PASS"]


def test_pass_when_applied_before() -> None:
    assert _run(_fetch(ONE_DOMAIN, _txt(1)), in_state=True) == ["MAIL-PREFLIGHT: PASS"]


def test_fail_domain_exists_outside_state() -> None:
    assert _run(_fetch(ONE_DOMAIN, NO_RECORDS), in_state=False) == [
        "MAIL-PREFLIGHT: FAIL TEM domain rising-dough.eu exists (id dom-1) but is not in "
        "Terraform state (the apply 409s): import it or delete it in the console"
    ]


def test_fail_second_dkim_txt() -> None:
    assert _run(_fetch(ONE_DOMAIN, _txt(2)), in_state=True) == [TXT_FAIL]


def test_fail_console_dkim_before_first_apply() -> None:
    assert _run(_fetch(NO_DOMAINS, _txt(1)), in_state=False) == [TXT_FAIL]


def test_other_domain_and_record_names_are_ignored() -> None:
    domains = {"domains": [{"id": "x", "name": "other.eu"}]}
    records = {"records": [{"name": "_dmarc", "type": "TXT"}, {"name": DKIM, "type": "CNAME"}]}
    assert _run(_fetch(domains, records), in_state=False) == ["MAIL-PREFLIGHT: PASS"]


def test_offer_missing_fails_and_present_passes() -> None:
    assert _run(_fetch(NO_DOMAINS, NO_RECORDS, {}), in_state=False, check_offer=True) == [
        "MAIL-PREFLIGHT: FAIL no active TEM offer subscription for the project (the apply 403s): "
        "subscribe in the Scaleway console first"
    ]
    ok = {"offer_name": "essential"}
    assert _run(_fetch(NO_DOMAINS, NO_RECORDS, ok), in_state=False, check_offer=True) == [
        "MAIL-PREFLIGHT: PASS"
    ]


def test_offer_not_checked_by_default() -> None:
    assert _run(_fetch(NO_DOMAINS, NO_RECORDS, {}), in_state=False) == ["MAIL-PREFLIGHT: PASS"]


def test_api_error_fails() -> None:
    err = M.PreflightError("GET /transactional-email/v1alpha1/regions/fr-par/domains -> HTTP 403")
    assert _run(_fetch(err, NO_RECORDS), in_state=False) == [
        "MAIL-PREFLIGHT: FAIL api error: GET /transactional-email/v1alpha1/regions/fr-par/domains "
        "-> HTTP 403"
    ]


def test_main_missing_credentials(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("SCW_SECRET_KEY", raising=False)
    monkeypatch.delenv("SCW_DEFAULT_PROJECT_ID", raising=False)
    assert M.main(["--in-state", "no"]) == 1
    assert capsys.readouterr().out == (
        "MAIL-PREFLIGHT: FAIL SCW_SECRET_KEY or SCW_DEFAULT_PROJECT_ID is not set\n"
    )
