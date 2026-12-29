"""Failed tries at a claim: back in the queue, or the second time, to a handler."""

import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends

from backend.claim_records import claim_in_progress, find_claim
from backend.db import Database
from backend.models import Claim, NewFailure, Status, StepKind
from backend.stale_writes import refuse_stale
from backend.steps import add_step

router = APIRouter()

FAILURE_LIMIT = 2


def record_failure(
    connection: sqlite3.Connection, claim: Claim, failure: NewFailure
) -> bool:
    """Count a failed try, send the claim back or leave it, and record why.

    Return False, changing nothing, if the claim has moved on since it was read.
    """
    failures = claim.failures + 1
    if failures < FAILURE_LIMIT:
        status = Status.WAITING
        text = f"Failed: {failure.reason}. Back in the queue to try again."
    else:
        status = Status.LEFT_FOR_HANDLER
        text = f"Failed again: {failure.reason}. Left for a handler."
    with connection:
        cursor = connection.execute(
            "UPDATE claims SET status = ?, failures = ?"
            " WHERE claim_id = ? AND status = ? AND failures = ?",
            (status, failures, claim.claim_id, Status.IN_PROGRESS, claim.failures),
        )
    if cursor.rowcount == 0:
        return False
    add_step(connection, claim.claim_id, failure.thread_id, StepKind.FAILED, text)
    return True


@router.post("/claims/{claim_id}/failure", operation_id="fail_claim")
def fail_claim(
    claim: Annotated[Claim, Depends(claim_in_progress)],
    failure: NewFailure,
    connection: Database,
) -> Claim:
    """Record a failed try at a claim: back in the queue, or the second time, left."""
    if not record_failure(connection, claim, failure):
        refuse_stale(
            claim.claim_id,
            lambda: claim_in_progress(find_claim(connection, claim.claim_id)),
        )
    return find_claim(connection, claim.claim_id)
