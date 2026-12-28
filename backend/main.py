"""The UnderCover backend."""

import json
import sqlite3
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any

from fastapi import Depends, FastAPI, HTTPException

from backend import db, documents
from backend.models import (
    AddOn,
    Claim,
    ClaimHistory,
    ClaimSummary,
    Contents,
    Decision,
    Handler,
    NewDecision,
    NewFailure,
    NewPayment,
    NewRun,
    NewSignOff,
    NewStep,
    NewSummary,
    NewTodos,
    Payment,
    Plan,
    Policy,
    QueueClaim,
    Run,
    Section,
    SectionTitle,
    SignOff,
    Status,
    Step,
    Text,
    Trip,
    Words,
)
from backend.seed import DATA, seed

APPROVAL_LIMIT: float = json.loads((DATA / "company.json").read_text(encoding="utf-8"))[
    "payout_approval_limit"
]
BENEFIT_MAXIMUM = {
    "trip_cancellation": "trip_cancellation_max",
    "trip_interruption": "trip_cancellation_max",
    "trip_delay": "trip_delay_max",
    "baggage_delay": "baggage_delay_max",
    "baggage": "baggage_max",
    "passport": "passport_max",
    "emergency_medical": "emergency_medical_max",
}
CAPPED_BY_TRIP_COST = {"trip_cancellation", "trip_interruption"}
FAILURE_LIMIT = 2


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def now() -> str:
    """Return the time now in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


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


INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@app.get("/api/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the agent's instructions, in Markdown."""
    return Text(markdown=INSTRUCTIONS.read_text(encoding="utf-8"))


@app.get("/api/documents", operation_id="list_documents")
def list_documents() -> list[Contents]:
    """List the policy wording and the claims manual, with their numbered sections."""
    return [documents.contents(document_id) for document_id in documents.DOCUMENTS]


@app.get("/api/documents/search", operation_id="search_documents")
def search_documents(words: Words) -> list[SectionTitle]:
    """Find the sections of the wording and the manual that contain every word given."""
    return documents.search(words)


@app.get("/api/documents/{document_id}/sections/{number}", operation_id="get_section")
def get_section(document_id: str, number: int) -> Section:
    """Get one section of the policy wording or the claims manual, in Markdown."""
    for section in documents.every_section():
        if (section.document_id, section.number) == (document_id, number):
            return section
    raise HTTPException(404, f"There is no section {number} in {document_id}")


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers(connection: Database) -> list[Handler]:
    """List the claims handlers."""
    rows = connection.execute(
        "SELECT handler_id, name, role, can_approve_over_limit FROM handlers"
        " ORDER BY handler_id"
    ).fetchall()
    return [Handler(**dict(row)) for row in rows]


@app.post("/api/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(claim_id: str, connection: Database) -> Claim:
    """Mark a waiting claim in progress, keeping any decision from an earlier try."""
    claim = find_claim(connection, claim_id)
    if claim.status != "waiting":
        raise HTTPException(409, f"{claim_id} is {describe(claim.status)}")
    with connection:
        connection.execute(
            "UPDATE claims SET status = 'in_progress' WHERE claim_id = ?", (claim_id,)
        )
    return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/failure", operation_id="fail_claim")
def fail_claim(claim_id: str, failure: NewFailure, connection: Database) -> Claim:
    """Record a failed try at a claim: back in the queue, or the second time, left."""
    claim = find_claim(connection, claim_id)
    if claim.status != "in_progress":
        raise HTTPException(409, f"{claim_id} is {describe(claim.status)}")
    record_failure(connection, claim, failure)
    return find_claim(connection, claim_id)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str, connection: Database) -> list[Step]:
    """List the agent's steps on a claim, oldest first."""
    find_claim(connection, claim_id)
    rows = connection.execute(
        "SELECT * FROM steps WHERE claim_id = ? ORDER BY step_id", (claim_id,)
    ).fetchall()
    return [Step(**dict(row)) for row in rows]


@app.post("/api/claims/{claim_id}/steps", operation_id="record_step")
def record_step(claim_id: str, step: NewStep, connection: Database) -> Step:
    """Add one step to the record of the agent's work on a claim."""
    find_claim(connection, claim_id)
    with connection:
        row = connection.execute(
            "INSERT INTO steps (claim_id, thread_id, kind, text, created_at)"
            " VALUES (?, ?, ?, ?, ?) RETURNING *",
            (claim_id, step.thread_id, step.kind, step.text, now()),
        ).fetchone()
    return Step(**dict(row))


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(
    claim_id: str, decision: NewDecision, connection: Database
) -> Claim:
    """Approve, decline or refer a claim in progress, with the payout and the reason."""
    claim = find_claim(connection, claim_id)
    if claim.status != "in_progress":
        raise HTTPException(409, f"{claim_id} is {describe(claim.status)}")
    if claim.decision is not None:
        raise HTTPException(409, f"{claim_id} already has a decision")
    if decision.payout > claim.amount_claimed:
        raise HTTPException(
            422,
            f"The payout of {money(decision.payout)} is more than the"
            f" {money(claim.amount_claimed)} claimed",
        )
    cap, source = payout_cap(connection, claim)
    if decision.payout > cap:
        raise HTTPException(
            422,
            f"The payout of {money(decision.payout)} is over {money(cap)}, {source}",
        )
    with connection:
        connection.execute(
            "UPDATE claims SET status = ?, decision = ?, payout = ?, reason = ?,"
            " policy_section = ?, decided_at = ? WHERE claim_id = ?",
            (
                status_after(decision),
                decision.decision,
                decision.payout,
                decision.reason,
                decision.policy_section,
                now(),
                claim_id,
            ),
        )
    return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: NewPayment, connection: Database) -> Claim:
    """Pay an approved claim its payout; over the limit, only after a sign-off."""
    claim = find_claim(connection, claim_id)
    refusal = payment_refusal(claim, payment.amount)
    if refusal:
        raise HTTPException(409, refusal)
    with connection:
        connection.execute(
            "UPDATE claims SET status = 'decided', paid_amount = ?, paid_at = ?"
            " WHERE claim_id = ?",
            (payment.amount, now(), claim_id),
        )
    return find_claim(connection, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: NewSignOff, connection: Database) -> Claim:
    """Sign off a payout over the limit as a handler, which pays it."""
    claim = find_claim(connection, claim_id)
    if claim.status != "waiting_for_sign_off":
        raise HTTPException(409, f"{claim_id} isn't waiting for sign-off")
    handler = connection.execute(
        "SELECT * FROM handlers WHERE handler_id = ?", (sign_off.handler_id,)
    ).fetchone()
    if handler is None:
        raise HTTPException(404, f"There is no handler {sign_off.handler_id}")
    if not handler["can_approve_over_limit"]:
        raise HTTPException(
            403,
            f"{handler['name']} can't sign off a payout over {money(APPROVAL_LIMIT)}",
        )
    signed_off_at = now()
    with connection:
        connection.execute(
            "UPDATE claims SET status = 'decided', signed_off_by = ?,"
            " signed_off_at = ?, paid_amount = payout, paid_at = ? WHERE claim_id = ?",
            (sign_off.handler_id, signed_off_at, signed_off_at, claim_id),
        )
    return find_claim(connection, claim_id)


@app.post("/api/runs", operation_id="start_run")
def start_run(new_run: NewRun, connection: Database) -> Run:
    """Start a run of the agent, cleaning up after any run that stopped part way."""
    with connection:
        run_id = connection.execute(
            "INSERT INTO runs (cap, started_at, todos) VALUES (?, ?, '[]')"
            " RETURNING run_id",
            (new_run.cap, now()),
        ).fetchone()["run_id"]
        connection.execute(
            "UPDATE runs SET finished_at = ?, summary = 'Stopped before it finished.'"
            " WHERE finished_at IS NULL AND run_id != ?",
            (now(), run_id),
        )
    stuck = connection.execute(CLAIMS + "WHERE claims.status = 'in_progress'")
    for row in stuck.fetchall():
        record_failure(
            connection,
            Claim(**claim_fields(row)),
            NewFailure(thread_id=f"run-{run_id}", reason="the run working it stopped"),
        )
    return find_run(connection, run_id)


@app.get("/api/runs/current", operation_id="get_current_run")
def get_current_run(connection: Database) -> Run | None:
    """Get the latest run of the agent, with its to-do list, or null before any."""
    row = connection.execute("SELECT * FROM runs ORDER BY run_id DESC").fetchone()
    return None if row is None else run_fields(row)


@app.put("/api/runs/{run_id}/todos", operation_id="write_todos")
def write_todos(run_id: int, todos: NewTodos, connection: Database) -> Run:
    """Replace the to-do list of a run that hasn't finished."""
    unfinished_run(connection, run_id)
    with connection:
        connection.execute(
            "UPDATE runs SET todos = ? WHERE run_id = ?",
            (json.dumps(todos.model_dump()["todos"]), run_id),
        )
    return find_run(connection, run_id)


@app.post("/api/runs/{run_id}/finish", operation_id="finish_run")
def finish_run(run_id: int, summary: NewSummary, connection: Database) -> Run:
    """Finish a run with its summary for the handlers."""
    unfinished_run(connection, run_id)
    with connection:
        connection.execute(
            "UPDATE runs SET finished_at = ?, summary = ? WHERE run_id = ?",
            (now(), summary.summary, run_id),
        )
    return find_run(connection, run_id)


def run_fields(row: sqlite3.Row) -> Run:
    """Turn a row of the runs table into a run."""
    return Run(**{**dict(row), "todos": json.loads(row["todos"])})


def find_run(connection: sqlite3.Connection, run_id: int) -> Run:
    """Return one run, or a 404 if there's no such run."""
    row = connection.execute(
        "SELECT * FROM runs WHERE run_id = ?", (run_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(404, f"There is no run {run_id}")
    return run_fields(row)


def unfinished_run(connection: sqlite3.Connection, run_id: int) -> Run:
    """Return a run that hasn't finished, or a 409 if it has."""
    run = find_run(connection, run_id)
    if run.finished_at is not None:
        raise HTTPException(409, f"Run {run_id} has finished")
    return run


def describe(status: Status) -> str:
    """Name a status in a sentence, such as "waiting for sign-off"."""
    return {
        "waiting": "waiting",
        "in_progress": "in progress",
        "waiting_for_sign_off": "waiting for sign-off",
        "decided": "already decided",
        "left_for_handler": "left for a handler",
    }[status]


def record_failure(
    connection: sqlite3.Connection, claim: Claim, failure: NewFailure
) -> None:
    """Count a failed try, send the claim back or leave it, and record why."""
    failures = claim.failures + 1
    if failures < FAILURE_LIMIT:
        status, text = (
            "waiting",
            f"Failed: {failure.reason}. Back in the queue to try again.",
        )
    else:
        status, text = (
            "left_for_handler",
            f"Failed again: {failure.reason}. Left for a handler.",
        )
    with connection:
        connection.execute(
            "UPDATE claims SET status = ?, failures = ? WHERE claim_id = ?",
            (status, failures, claim.claim_id),
        )
        connection.execute(
            "INSERT INTO steps (claim_id, thread_id, kind, text, created_at)"
            " VALUES (?, ?, 'failed', ?, ?)",
            (claim.claim_id, failure.thread_id, text, now()),
        )


def payout_cap(connection: sqlite3.Connection, claim: Claim) -> tuple[float, str]:
    """Return the most a claim's plan pays for its benefit, and what sets that cap."""
    policy = get_policy(claim.policy_id, connection)
    cap: float = getattr(policy.plan, BENEFIT_MAXIMUM[claim.claim_type])
    if claim.claim_type in CAPPED_BY_TRIP_COST and policy.trip.trip_cost < cap:
        return policy.trip.trip_cost, "the trip cost on the policy"
    benefit = claim.claim_type.replace("_", " ")
    return cap, f"the {benefit} maximum on the {policy.plan.name} plan"


def status_after(decision: NewDecision) -> Status:
    """Return a claim's status once a decision is recorded."""
    if decision.decision != "approve":
        return "decided"
    if decision.payout > APPROVAL_LIMIT:
        return "waiting_for_sign_off"
    return "in_progress"


def payment_refusal(claim: Claim, amount: float) -> str | None:
    """Say why a claim can't be paid this amount, or return None when it can."""
    if claim.decision is None or claim.decision.decision != "approve":
        return f"{claim.claim_id} has no approval to pay"
    if claim.payment is not None:
        return f"{claim.claim_id} is already paid"
    if claim.decision.payout > APPROVAL_LIMIT and claim.sign_off is None:
        return f"A payout over {money(APPROVAL_LIMIT)} needs a handler's sign-off"
    if amount != claim.decision.payout:
        return (
            "The payment must match the approved payout of"
            f" {money(claim.decision.payout)}"
        )
    return None
