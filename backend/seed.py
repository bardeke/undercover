"""Reset the database to UnderCover's records in data/: `uv run -m backend.seed`."""

import json
from pathlib import Path
from typing import Any

from backend import db

DATA = Path(__file__).parent.parent / "data"


def load(name: str) -> Any:
    """Read one of the records files in data/."""
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def seed() -> dict[str, int]:
    """Replace the database with a fresh copy of the records and return the counts."""
    db.path().parent.mkdir(parents=True, exist_ok=True)
    db.path().unlink(missing_ok=True)
    plans = load("plans.json")
    customers = load("customers.json")
    policies = load("policies.json")
    handlers = load("handlers.json")
    claims = load("claims.json")
    connection = db.connect()
    with connection:
        connection.executescript(db.SCHEMA)
        connection.executemany(
            "INSERT INTO plans VALUES (:plan, :name, :trip_cancellation_max,"
            " :trip_delay_waiting_hours, :trip_delay_max, :baggage_delay_waiting_hours,"
            " :baggage_delay_max, :baggage_max, :per_item_limit, :passport_max,"
            " :emergency_medical_max, :deductible)",
            plans["plans"],
        )
        connection.executemany(
            "INSERT INTO add_ons VALUES (:add_on, :name, :effect, :limit)",
            [
                {**add_on, "limit": add_on.get("electronics_per_item_limit")}
                for add_on in plans["add_ons"]
            ],
        )
        connection.executemany(
            "INSERT INTO customers VALUES (:customer_id, :name, :email, :phone,"
            " :date_of_birth, :address, :customer_since, :previous_claims)",
            [
                {
                    **customer,
                    "address": json.dumps(customer["address"]),
                    "previous_claims": json.dumps(customer["previous_claims"]),
                }
                for customer in customers
            ],
        )
        connection.executemany(
            "INSERT INTO policies VALUES (:policy_id, :customer_id, :plan, :add_ons,"
            " :purchased_on, :sold_through, :destination, :departs_on, :returns_on,"
            " :trip_cost, :travelers, :status)",
            [
                {
                    **policy,
                    **policy["trip"],
                    "add_ons": json.dumps(policy["add_ons"]),
                    "travelers": json.dumps(policy["travelers"]),
                }
                for policy in policies
            ],
        )
        connection.executemany(
            "INSERT INTO handlers VALUES (:handler_id, :name, :role, :email,"
            " :can_approve_over_limit)",
            handlers,
        )
        connection.executemany(
            "INSERT INTO claims (claim_id, policy_id, customer_id, claim_type,"
            " submitted_on, incident_date, incident_location, summary, story, items,"
            " amount_claimed, documents, status) VALUES (:claim_id, :policy_id,"
            " :customer_id, :claim_type, :submitted_on, :incident_date,"
            " :incident_location, :summary, :story, :items, :amount_claimed,"
            " :documents, 'waiting')",
            [
                {
                    **claim,
                    "items": json.dumps(claim["items"]),
                    "documents": json.dumps(claim["documents"]),
                }
                for claim in claims
            ],
        )
    connection.close()
    return {
        "claims": len(claims),
        "policies": len(policies),
        "customers": len(customers),
        "handlers": len(handlers),
    }


def main() -> None:
    """Seed the database and say what it holds."""
    counts = seed()
    print(
        f"Seeded {counts['claims']} claims, {counts['policies']} policies,"
        f" {counts['customers']} customers and {counts['handlers']} handlers"
    )


if __name__ == "__main__":
    main()
