"""Contract: /upcoming routes (T-LU14)."""

from __future__ import annotations

import io

import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from tests.contract.conftest import covers

Ids = dict[str, int]
HEAD = ["id", "date", "type", "state"]


@covers("GET /ledger/upcoming/formula/{rule_id}")
def test_formula_derivation_rejects_a_fixed_rule_and_a_missing_date(
    client: TestClient, seeded: Ids
) -> None:
    url = f"/ledger/upcoming/formula/{seeded['rule']}"
    # the seeded rule has a fixed amount: there is no derivation to show
    assert client.get(url, params={"occurrence_date": "2026-11-25"}).status_code == 404
    assert client.get(url).status_code == 422


@covers("GET /upcoming/export")
def test_export_csv_and_parquet(client: TestClient, seeded: Ids) -> None:
    csv = client.get("/upcoming/export", params={"all": "1"})
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    assert csv.headers["content-disposition"].startswith('attachment; filename="upcoming_')
    assert csv.text.splitlines()[0].split(",")[:4] == HEAD
    resp = client.get("/upcoming/export", params={"format": "parquet", "all": "1"})
    assert resp.headers["content-type"] == "application/vnd.apache.parquet"
    assert pq.read_table(io.BytesIO(resp.content)).schema.names[:4] == HEAD
