"""Contract: /upcoming routes (T-LU14)."""

from __future__ import annotations

import io

import pyarrow.parquet as pq
from fastapi.testclient import TestClient

from tests.contract.conftest import covers

Ids = dict[str, int]
HEAD = ["id", "date", "type", "state"]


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
