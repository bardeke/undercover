"""Failed tries at a claim: back in the queue, or the second time, to a handler."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.claim_records import claim_in_progress, find_claim
from backend.db import Database
from backend.models import Claim, NewFailure, Status, StepKind
from backend.steps import add_step

router = APIRouter()

FAILURE_LIMIT = 2


def record_failure(
    connection: sqlite3.Connection, claim: Claim, failure: NewFailure
) -> None:
    """Count a failed try, send the claim back or leave it, and record why."""
    failures = claim.failures + 1
    if failures < FAILURE_LIMIT:
        status = Status.WAITING
        text = f"Failed: {failure.reason}. Back in the queue to try again."
    else:
        status = Status.LEFT_FOR_HANDLER
        text = f"Failed again: {failure.reason}. Left for a handler."
    with connection:
        connection.execute(
            "UPDATE claims SET status = ?, failures = ? WHERE claim_id = ?",
            (status, failures, claim.claim_id),
        )
    add_step(connection, claim.claim_id, failure.thread_id, StepKind.FAILED, text)


@router.post("/claims/{claim_id}/failure", operation_id="fail_claim")
def fail_claim(
    claim: Annotated[Claim, Depends(claim_in_progress)],
    failure: NewFailure,
    connection: Database,
) -> Claim:
    """Record a failed try at a claim: back in the queue, or the second time, left."""
    record_failure(connection, claim, failure)
    return find_claim(connection, claim.claim_id)
