"""Customers' claim histories, without their contact details."""

import json

from fastapi import APIRouter, HTTPException

from backend.db import Database
from backend.models import ClaimHistory, QueueClaim

router = APIRouter()


@router.get("/customers/{customer_id}/history", operation_id="get_claim_history")
def get_claim_history(customer_id: str, connection: Database) -> ClaimHistory:
    """Get a customer's earlier claims and claims in the queue, without contacts."""
    row = connection.execute(
        "SELECT customer_id, name, customer_since, previous_claims FROM customers"
        " WHERE customer_id = ?",
        (customer_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no customer {customer_id}")
    in_queue = connection.execute(
        "SELECT claim_id, submitted_on, incident_date, claim_type, summary, status"
        " FROM claims WHERE customer_id = ? ORDER BY submitted_on",
        (customer_id,),
    ).fetchall()
    return ClaimHistory(
        **{
            **dict(row),
            "previous_claims": json.loads(row["previous_claims"]),
            "claims_in_queue": [QueueClaim(**dict(claim)) for claim in in_queue],
        }
    )
