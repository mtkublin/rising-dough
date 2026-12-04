"""Durability bucket name per environment (T-PR17, ADR-0101 amendment 2026-12-04).

Prod must keep its name (a rename makes Terraform replace the bucket); the drill
bucket carries a "-b" suffix. Evaluates the `bucket_name` local textually."""

from __future__ import annotations

import re
from pathlib import Path

VARIABLES = Path(__file__).resolve().parents[3] / "terraform" / "variables.tf"


def _bucket_name(env: str, region: str = "pl-waw") -> str:
    text = VARIABLES.read_text()
    match = re.search(
        r'^\s*bucket_name = var\.env == "drill" \? "([^"]+)" : "([^"]+)"$', text, re.MULTILINE
    )
    assert match, "bucket_name local must pick the name by var.env"
    template = match.group(1) if env == "drill" else match.group(2)
    prefix = f"budget-planner-{env}"
    return template.replace("${local.name_prefix}", prefix).replace(
        "${var.scaleway_region}", region
    )


def test_drill_bucket_has_new_name() -> None:
    assert _bucket_name("drill") == "budget-planner-drill-b-pl-waw"


def test_prod_bucket_name_unchanged() -> None:
    assert _bucket_name("prod") == "budget-planner-prod-pl-waw"


def test_drill_state_bucket_untouched() -> None:
    backend = VARIABLES.parent / "envs" / "drill" / "backend.hcl"
    assert (
        'bucket                      = "budget-planner-tfstate-drill-pl-waw"' in backend.read_text()
    )
