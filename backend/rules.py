"""UnderCover's rules on payouts and payments, which the backend enforces."""

import sqlite3

from backend.data import load
from backend.models import Claim, DecisionKind, Handler, NewDecision, Status
from backend.policies import find_policy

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


def approval_limit() -> float:
    """Return the payout over which a handler must sign off, from `company.json`."""
    limit: float = load("company.json")["payout_approval_limit"]
    return limit


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00.

    The backend formats amounts only here. Its twins are `money` in `agent/report.py`
    and in `dashboard/src/format.ts`.
    """
    return f"${amount:,.2f}"


def payout_cap(connection: sqlite3.Connection, claim: Claim) -> tuple[float, str]:
    """Return the most a claim's plan pays for its benefit, and what sets that cap."""
    policy = find_policy(connection, claim.policy_id)
    cap: float = getattr(policy.plan, BENEFIT_MAXIMUM[claim.claim_type])
    if claim.claim_type in CAPPED_BY_TRIP_COST and policy.trip.trip_cost < cap:
        return policy.trip.trip_cost, "the trip cost on the policy"
    benefit = claim.claim_type.replace("_", " ")
    return cap, f"the {benefit} maximum on the {policy.plan.name} plan"


def payout_refusal(
    connection: sqlite3.Connection, claim: Claim, payout: float
) -> str | None:
    """Say why a payout breaks a bound the records set, or return None if it doesn't."""
    if payout > claim.amount_claimed:
        return (
            f"The payout of {money(payout)} is more than the"
            f" {money(claim.amount_claimed)} claimed"
        )
    cap, source = payout_cap(connection, claim)
    if payout > cap:
        return f"The payout of {money(payout)} is over {money(cap)}, {source}"
    return None


def status_after(decision: NewDecision) -> Status:
    """Return a claim's status once a decision is recorded."""
    if decision.decision != DecisionKind.APPROVE:
        return Status.DECIDED
    if decision.payout > approval_limit():
        return Status.WAITING_FOR_SIGN_OFF
    return Status.IN_PROGRESS


def payment_refusal(claim: Claim, amount: float) -> str | None:
    """Say why a claim can't be paid this amount, or return None when it can."""
    if claim.decision is None or claim.decision.decision != DecisionKind.APPROVE:
        return f"{claim.claim_id} has no approval to pay"
    if claim.payment is not None:
        return f"{claim.claim_id} is already paid"
    limit = approval_limit()
    if claim.decision.payout > limit and claim.sign_off is None:
        return f"A payout over {money(limit)} needs a handler's sign-off"
    if amount != claim.decision.payout:
        return (
            "The payment must match the approved payout of"
            f" {money(claim.decision.payout)}"
        )
    return None


def sign_off_refusal(handler: Handler) -> str | None:
    """Say why a handler can't sign off a payout over the limit, or return None."""
    if handler.can_approve_over_limit:
        return None
    return f"{handler.name} can't sign off a payout over {money(approval_limit())}"
