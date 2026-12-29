"""How a try at a claim, and a run of the queue, ended, in words."""

from agent.records import ClaimSummary, DecisionKind, Status

DONE = {DecisionKind.DECLINE: "declined", DecisionKind.REFER: "referred"}
TALLY = {
    Status.DECIDED: "decided",
    Status.WAITING_FOR_SIGN_OFF: "waiting for sign-off",
    Status.LEFT_FOR_HANDLER: "left for a handler",
    Status.WAITING: "back in the queue",
}


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00.

    The agent formats amounts only here. Its twins are `money` in `backend/rules.py`
    and in `dashboard/src/format.ts`.
    """
    return f"${amount:,.2f}"


def unfinished(claim: ClaimSummary) -> str:
    """Say why a try left a claim in progress."""
    if claim.decision is None:
        return "no decision recorded"
    return f"approved for {money(claim.decision.payout)} but not paid"


def not_started(claim_id: str, reason: str) -> str:
    """Say in one line why a claim wasn't started."""
    return f"{claim_id} wasn't started: {reason}"


def capped(claim_id: str, cap: int | None) -> str:
    """Say in one line that the run's cap keeps a claim waiting."""
    return f"{claim_id} wasn't started: the run's cap of {cap} claims is reached"


def line(claim: ClaimSummary, reason: str | None) -> str:
    """Say in one line how a try at a claim ended."""
    claim_id, status, decision = claim.claim_id, claim.status, claim.decision
    if status == Status.WAITING:
        return f"{claim_id}: failed ({reason}), back in the queue"
    if status == Status.LEFT_FOR_HANDLER:
        return f"{claim_id}: failed twice ({reason}), left for a handler"
    if decision is None:
        return f"{claim_id}: {unfinished(claim)}"
    if status == Status.WAITING_FOR_SIGN_OFF:
        payout = money(decision.payout)
        return f"{claim_id}: approved for {payout}, waiting for sign-off"
    if claim.payment is not None:
        return f"{claim_id}: approved, {money(claim.payment.amount)} paid"
    return f"{claim_id}: {DONE[decision.decision]}"


def tally(claims: list[ClaimSummary], taken: set[str]) -> str:
    """Count how the claims a run took ended, and how many are still waiting."""
    worked = [claim for claim in claims if claim.claim_id in taken]
    counts = [
        f"{sum(claim.status == status for claim in worked)} {label}"
        for status, label in TALLY.items()
        if any(claim.status == status for claim in worked)
    ]
    waiting = sum(claim.status == Status.WAITING for claim in claims)
    plural = "claim" if len(worked) == 1 else "claims"
    return (
        f"Worked {len(worked)} {plural}: {', '.join(counts) or 'none finished'}."
        f" {waiting} still waiting."
    )
