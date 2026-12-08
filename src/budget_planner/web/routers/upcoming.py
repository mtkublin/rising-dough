"""Ledger > Upcoming router: the export (T-LU14, F1.4, F3.12h)."""

from __future__ import annotations

import sqlite3
from datetime import date

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from budget_planner.services import export as export_service, upcoming_ledger
from budget_planner.services.recurring_formula import FormulaFx
from budget_planner.web import upcoming_export, upcoming_params
from budget_planner.web.deps import current_user_id, get_db, get_formula_fx, get_today
from budget_planner.web.http_headers import (
    CONTENT_DISPOSITION,
    CSV_MEDIA_TYPE,
    PARQUET_MEDIA_TYPE,
)
from budget_planner.web.params import EXPORT_FORMATS, query_choice
from budget_planner.web.paths import EXPORT_PATH

router = APIRouter(prefix="/upcoming", tags=["upcoming"])


@router.get(EXPORT_PATH)
def export(
    request: Request,
    conn: sqlite3.Connection = Depends(get_db),
    user_id: int = Depends(current_user_id),
    today: date = Depends(get_today),
    fx: FormulaFx = Depends(get_formula_fx),
) -> Response:
    """Every row of the Upcoming view for the range and filters in the query."""
    params = request.query_params
    fmt = query_choice("format", params.get("format"), EXPORT_FORMATS) or "csv"
    view = upcoming_ledger.build_upcoming(
        conn,
        user_id,
        fx=fx,
        range=upcoming_params.parse_upcoming_range(conn, user_id, params, today),
        filters=upcoming_params.parse_upcoming_filters(params),
        today=today,
    )
    rows = upcoming_export.export_rows(conn, user_id, view)
    columns = upcoming_export.COLUMNS
    stamp = today.strftime("%Y%m%d")
    if fmt == "parquet":
        return Response(
            content=export_service.export_parquet(rows, columns),
            media_type=PARQUET_MEDIA_TYPE,
            headers={CONTENT_DISPOSITION: f'attachment; filename="upcoming_{stamp}.parquet"'},
        )
    return Response(
        content=export_service.export_csv(rows, columns),
        media_type=CSV_MEDIA_TYPE,
        headers={CONTENT_DISPOSITION: f'attachment; filename="upcoming_{stamp}.csv"'},
    )
