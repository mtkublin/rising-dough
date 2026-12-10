"""mail-preflight: read-only check of the prod mail setup before the release apply (T-MT58, #558).

The v3.5.0 prod apply failed on `module.mail` after approval on things only the live Scaleway
project shows: a TEM domain created in the console (409), a second console-written DKIM TXT in
the zone (TEM validation timeout) and a missing offer subscription (403). The drill never runs
`module.mail` and the PR plan reads state only, so none of it was caught.

Each failure is a line ``MAIL-PREFLIGHT: FAIL <reason>`` and exit 1; none: ``MAIL-PREFLIGHT: PASS``.

1. A TEM domain named ``--domain`` exists in the project but Terraform state has none
   (``--in-state no``): the apply would 409. Import it or delete it in the console first.
2. The zone holds a TXT at ``<project_id>._domainkey`` that Terraform does not manage: with the
   domain in state the managed record is the one allowed, without it none is.
3. ``--check-offer`` only: no active TEM offer subscription for the project. OFF in the
   workflows: that endpoint needs a permission set ci-plan does not hold (ci-plan has the
   domain-scoped ``TransactionalEmailDomainReadOnly``, which excludes offer subscriptions,
   ADR-0171 section 5). The endpoint shape is unverified against the live API.

``--in-state yes|no`` is decided by the workflow from ``terraform state list`` (resource
``module.mail[0].scaleway_tem_domain.this``); the script never reads state itself.

Read-only: GET only, ``X-Auth-Token`` from ``SCW_SECRET_KEY`` (the prod-plan read key), project
from ``SCW_DEFAULT_PROJECT_ID``. An API or network error is a FAIL, never a silent pass.

Usage: mail_preflight.py --in-state yes|no [--domain D] [--project-id UUID] [--check-offer]
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from typing import Any

API = "https://api.scaleway.com"
REGION = "fr-par"
DEFAULT_DOMAIN = "rising-dough.eu"
TIMEOUT_SECONDS = 20

Json = Mapping[str, Any]
Fetch = Callable[[str], Json]


class PreflightError(RuntimeError):
    """An API call failed."""


def dkim_name(project_id: str) -> str:
    return f"{project_id}._domainkey"


def evaluate(
    *,
    domain: str,
    project_id: str,
    in_state: bool,
    domains: Json,
    records: Json,
    offer: Json | None = None,
) -> list[str]:
    """Failure reasons for already parsed API answers (pure). `offer` None = not checked."""
    failures: list[str] = []
    if offer is not None and not _offer_active(offer):
        failures.append(
            "no active TEM offer subscription for the project (the apply 403s): "
            "subscribe in the Scaleway console first"
        )
    existing = [d for d in domains.get("domains", []) if d.get("name") == domain]
    if existing and not in_state:
        failures.append(
            f"TEM domain {domain} exists (id {existing[0].get('id', '?')}) but is not in "
            "Terraform state (the apply 409s): import it or delete it in the console"
        )
    name = dkim_name(project_id)
    txt = [
        r for r in records.get("records", []) if r.get("name") == name and r.get("type") == "TXT"
    ]
    allowed = 1 if in_state else 0
    if len(txt) > allowed:
        extra = len(txt) - allowed
        failures.append(
            f"{extra} unmanaged TXT record(s) at {name}.{domain} (TEM validation times out): "
            "delete them in the DNS zone first"
        )
    return failures


def _offer_active(offer: Json) -> bool:
    return bool(offer.get("offer_name") or offer.get("offer_id"))


def render(failures: Sequence[str]) -> list[str]:
    if failures:
        return [f"MAIL-PREFLIGHT: FAIL {reason}" for reason in failures]
    return ["MAIL-PREFLIGHT: PASS"]


def http_fetch(secret_key: str) -> Fetch:
    """The only place that does network I/O: a GET returning parsed JSON."""

    def fetch(url: str) -> Json:
        request = urllib.request.Request(  # noqa: S310  # fixed https API host
            url, headers={"X-Auth-Token": secret_key}, method="GET"
        )
        try:
            with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310  # nosec B310  # fixed https API host
                body: Json = json.loads(response.read().decode("utf-8"))
                return body
        except urllib.error.HTTPError as exc:
            raise PreflightError(
                f"GET {urllib.parse.urlsplit(url).path} -> HTTP {exc.code}"
            ) from exc
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise PreflightError(f"GET {urllib.parse.urlsplit(url).path} failed: {exc}") from exc

    return fetch


def run(
    *,
    fetch: Fetch,
    domain: str,
    project_id: str,
    in_state: bool,
    check_offer: bool,
) -> list[str]:
    """Output lines; an API error becomes a FAIL line."""
    q = urllib.parse.quote
    try:
        domains = fetch(
            f"{API}/transactional-email/v1alpha1/regions/{REGION}/domains"
            f"?project_id={q(project_id)}&name={q(domain)}"
        )
        records = fetch(
            f"{API}/domain/v2beta1/dns-zones/{q(domain)}/records?name={q(dkim_name(project_id))}&type=TXT"
        )
        offer = (
            fetch(
                f"{API}/transactional-email/v1alpha1/regions/{REGION}/offer-subscription"
                f"?project_id={q(project_id)}"
            )
            if check_offer
            else None
        )
    except PreflightError as exc:
        return [f"MAIL-PREFLIGHT: FAIL api error: {exc}"]
    return render(
        evaluate(
            domain=domain,
            project_id=project_id,
            in_state=in_state,
            domains=domains,
            records=records,
            offer=offer,
        )
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--in-state", required=True, choices=("yes", "no"))
    parser.add_argument("--domain", default=DEFAULT_DOMAIN)
    parser.add_argument("--project-id", default=os.environ.get("SCW_DEFAULT_PROJECT_ID", ""))
    parser.add_argument("--check-offer", action="store_true")
    args = parser.parse_args(argv)
    secret = os.environ.get("SCW_SECRET_KEY", "")
    if not secret or not args.project_id:
        print("MAIL-PREFLIGHT: FAIL SCW_SECRET_KEY or SCW_DEFAULT_PROJECT_ID is not set")
        return 1
    lines = run(
        fetch=http_fetch(secret),
        domain=args.domain,
        project_id=args.project_id,
        in_state=args.in_state == "yes",
        check_offer=args.check_offer,
    )
    print("\n".join(lines))
    return 0 if lines == ["MAIL-PREFLIGHT: PASS"] else 1


if __name__ == "__main__":
    sys.exit(main())
