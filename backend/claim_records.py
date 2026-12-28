"""Reading claims from the database, with their decision, sign-off and payment."""

import json
import sqlite3
from typing import Annotated, Any

from fastapi import Depends, HTTPException

from backend.db import Database
from backend.models import Claim, Decision, Payment, SignOff, Status

CLAIMS = """
SELECT claims.*, customers.name AS customer_name, handlers.name AS handler_name
FROM claims
JOIN customers USING (customer_id)
LEFT JOIN handlers ON handlers.handler_id = claims.signed_off_by
"""


def claim_fields(row: sqlite3.Row) -> dict[str, Any]:
    """Turn a row of the claims query into the fields of a claim."""
    return {
        **dict(row),
        "items": json.loads(row["items"]),
        "documents": json.loads(row["documents"]),
        "decision": None
        if row["decision"] is None
        else Decision(
            decision=row["decision"],
            payout=row["payout"],
            reason=row["reason"],
            policy_section=row["policy_section"],
            decided_at=row["decided_at"],
        ),
        "sign_off": None
        if row["signed_off_by"] is None
        else SignOff(
            handler_id=row["signed_off_by"],
            handler_name=row["handler_name"],
            signed_off_at=row["signed_off_at"],
        ),
        "payment": None
        if row["paid_amount"] is None
        else Payment(amount=row["paid_amount"], paid_at=row["paid_at"]),
    }


def every_claim(connection: sqlite3.Connection) -> list[Claim]:
    """Return every claim in queue order."""
    rows = connection.execute(CLAIMS + "ORDER BY claim_id").fetchall()
    return [Claim(**claim_fields(row)) for row in rows]


def claims_with_status(connection: sqlite3.Connection, status: Status) -> list[Claim]:
    """Return the claims with one status, in queue order."""
    rows = connection.execute(
        CLAIMS + "WHERE claims.status = ? ORDER BY claim_id", (status,)
    ).fetchall()
    return [Claim(**claim_fields(row)) for row in rows]


def find_claim(connection: sqlite3.Connection, claim_id: str) -> Claim:
    """Return one claim, or a 404 if there's no such claim."""
    row = connection.execute(CLAIMS + "WHERE claim_id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}")
    return Claim(**claim_fields(row))


def claim_in_path(claim_id: str, connection: Database) -> Claim:
    """Return the claim the request's path names, as a FastAPI dependency."""
    return find_claim(connection, claim_id)


DESCRIPTIONS = {
    Status.WAITING: "waiting",
    Status.IN_PROGRESS: "in progress",
    Status.WAITING_FOR_SIGN_OFF: "waiting for sign-off",
    Status.DECIDED: "already decided",
    Status.LEFT_FOR_HANDLER: "left for a handler",
}


def require(claim: Claim, status: Status) -> Claim:
    """Return a claim that has the status, or refuse with a 409 saying where it is."""
    if claim.status != status:
        raise HTTPException(409, f"{claim.claim_id} is {DESCRIPTIONS[claim.status]}")
    return claim


def waiting_claim(claim: Annotated[Claim, Depends(claim_in_path)]) -> Claim:
    """Return the claim in the path if it's waiting, as a FastAPI dependency."""
    return require(claim, Status.WAITING)


def claim_in_progress(claim: Annotated[Claim, Depends(claim_in_path)]) -> Claim:
    """Return the claim in the path if it's in progress, as a FastAPI dependency."""
    return require(claim, Status.IN_PROGRESS)
