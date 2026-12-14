"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException

from backend import db
from backend.models import (
    AddOn,
    Claim,
    ClaimHistory,
    ClaimSummary,
    Decision,
    Payment,
    Plan,
    Policy,
    SignOff,
    Text,
    Trip,
)
from backend.seed import DATA, seed


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Seed the database on first start."""
    if not db.path().exists():
        seed()
    yield


app = FastAPI(title="UnderCover", lifespan=lifespan)


def database() -> Iterator[sqlite3.Connection]:
    """Open the database for one request."""
    connection = db.connect()
    try:
        yield connection
    finally:
        connection.close()


Database = Annotated[sqlite3.Connection, Depends(database)]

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


def find_claim(connection: sqlite3.Connection, claim_id: str) -> Claim:
    """Return one claim, or a 404 if there's no such claim."""
    row = connection.execute(CLAIMS + "WHERE claim_id = ?", (claim_id,)).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no claim {claim_id}")
    return Claim(**claim_fields(row))


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims(connection: Database) -> list[ClaimSummary]:
    """List the claims queue in order, with each claim's status and decision."""
    rows = connection.execute(CLAIMS + "ORDER BY claim_id").fetchall()
    return [ClaimSummary(**claim_fields(row)) for row in rows]


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str, connection: Database) -> Claim:
    """Get one claim in full, with its decision, sign-off and payment."""
    return find_claim(connection, claim_id)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str, connection: Database) -> Policy:
    """Get one policy, with its plan's limits and its add-ons."""
    row = connection.execute(
        "SELECT * FROM policies WHERE policy_id = ?", (policy_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no policy {policy_id}")
    plan = connection.execute(
        "SELECT * FROM plans WHERE plan = ?", (row["plan"],)
    ).fetchone()
    add_ons = [
        connection.execute(
            "SELECT * FROM add_ons WHERE add_on = ?", (add_on,)
        ).fetchone()
        for add_on in json.loads(row["add_ons"])
    ]
    return Policy(
        **{
            **dict(row),
            "plan": Plan(**dict(plan)),
            "add_ons": [AddOn(**dict(add_on)) for add_on in add_ons],
            "trip": Trip(**dict(row)),
            "travelers": json.loads(row["travelers"]),
        }
    )


@app.get("/api/customers/{customer_id}/history", operation_id="get_claim_history")
def get_claim_history(customer_id: str, connection: Database) -> ClaimHistory:
    """Get a customer's name and earlier claims, without their contact details."""
    row = connection.execute(
        "SELECT customer_id, name, customer_since, previous_claims FROM customers"
        " WHERE customer_id = ?",
        (customer_id,),
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no customer {customer_id}")
    return ClaimHistory(
        **{**dict(row), "previous_claims": json.loads(row["previous_claims"])}
    )


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording, in Markdown."""
    return Text(markdown=(DATA / "policy_wording.md").read_text(encoding="utf-8"))
