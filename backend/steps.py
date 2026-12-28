"""The agent's steps on a claim, kept in the order they happened."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.claim_records import claim_in_path
from backend.clock import now
from backend.db import Database
from backend.models import Claim, NewStep, Step, StepKind

router = APIRouter()


def add_step(
    connection: sqlite3.Connection,
    claim_id: str,
    thread_id: str,
    kind: StepKind,
    text: str,
) -> Step:
    """Add one step to a claim's record and return it."""
    with connection:
        row = connection.execute(
            "INSERT INTO steps (claim_id, thread_id, kind, text, created_at)"
            " VALUES (?, ?, ?, ?, ?) RETURNING *",
            (claim_id, thread_id, kind, text, now()),
        ).fetchone()
    return Step(**dict(row))


@router.get("/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(
    claim: Annotated[Claim, Depends(claim_in_path)], connection: Database
) -> list[Step]:
    """List the agent's steps on a claim, oldest first."""
    rows = connection.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", (claim.claim_id,)
    ).fetchall()
    return [Step(**dict(row)) for row in rows]


@router.post("/claims/{claim_id}/steps", operation_id="record_step")
def record_step(
    claim: Annotated[Claim, Depends(claim_in_path)],
    step: NewStep,
    connection: Database,
) -> Step:
    """Add one step to the record of the agent's work on a claim."""
    return add_step(connection, claim.claim_id, step.thread_id, step.kind, step.text)
