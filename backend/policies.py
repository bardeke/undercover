"""Policies, with their plan's limits and add-ons."""

import json
import sqlite3

from fastapi import APIRouter, HTTPException

from backend.db import Database
from backend.models import AddOn, Plan, Policy, Trip

router = APIRouter()


def find_policy(connection: sqlite3.Connection, policy_id: str) -> Policy:
    """Return one policy with its plan and add-ons, or a 404 if there's none."""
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


@router.get("/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str, connection: Database) -> Policy:
    """Get one policy, with its plan's limits and its add-ons."""
    return find_policy(connection, policy_id)
