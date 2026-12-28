"""The claims handlers."""

import sqlite3

from fastapi import APIRouter, HTTPException

from backend.db import Database
from backend.models import Handler

router = APIRouter()

HANDLERS = "SELECT handler_id, name, role, can_approve_over_limit FROM handlers"


def find_handler(connection: sqlite3.Connection, handler_id: str) -> Handler:
    """Return one handler, or a 404 if there's no such handler."""
    row = connection.execute(
        HANDLERS + " WHERE handler_id = ?", (handler_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no handler {handler_id}")
    return Handler(**dict(row))


@router.get("/handlers", operation_id="list_handlers")
def list_handlers(connection: Database) -> list[Handler]:
    """List the claims handlers."""
    rows = connection.execute(HANDLERS + " ORDER BY handler_id").fetchall()
    return [Handler(**dict(row)) for row in rows]
