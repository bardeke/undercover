"""The claims queue, and each claim's start, decision, payment and sign-off."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from backend.claim_records import (
    claim_in_path,
    claim_in_progress,
    every_claim,
    find_claim,
    waiting_claim,
)
from backend.clock import now
from backend.db import Database
from backend.handlers import find_handler
from backend.models import (
    Claim,
    ClaimSummary,
    DecisionKind,
    NewDecision,
    NewPayment,
    NewSignOff,
    Status,
)
from backend.rules import (
    approval_limit,
    payment_refusal,
    payout_refusal,
    sign_off_refusal,
    status_after,
)
from backend.stale_writes import refuse_stale

router = APIRouter()


def undecided(claim: Claim) -> Claim:
    """Return a claim that has no decision, or refuse with a 409."""
    if claim.decision is not None:
        raise HTTPException(409, f"{claim.claim_id} already has a decision")
    return claim


def payable(claim: Claim, amount: float) -> Claim:
    """Return a claim that can be paid this amount, or refuse with a 409."""
    refusal = payment_refusal(claim, amount)
    if refusal:
        raise HTTPException(409, refusal)
    return claim


def waiting_for_sign_off(claim: Claim) -> Claim:
    """Return a claim that is waiting for sign-off, or refuse with a 409."""
    if claim.status != Status.WAITING_FOR_SIGN_OFF:
        raise HTTPException(409, f"{claim.claim_id} isn't waiting for sign-off")
    return claim


@router.get("/claims", operation_id="list_claims")
def list_claims(connection: Database) -> list[ClaimSummary]:
    """List the claims queue in order, with each claim's status and decision."""
    return [ClaimSummary(**claim.model_dump()) for claim in every_claim(connection)]


@router.get("/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim: Annotated[Claim, Depends(claim_in_path)]) -> Claim:
    """Get one claim in full, with its decision, sign-off and payment."""
    return claim


@router.post("/claims/{claim_id}/start", operation_id="start_claim")
def start_claim(
    claim: Annotated[Claim, Depends(waiting_claim)], connection: Database
) -> Claim:
    """Mark a waiting claim in progress, keeping any decision from an earlier try."""
    with connection:
        cursor = connection.execute(
            "UPDATE claims SET status = ? WHERE claim_id = ? AND status = ?",
            (Status.IN_PROGRESS, claim.claim_id, Status.WAITING),
        )
    if cursor.rowcount == 0:
        refuse_stale(
            claim.claim_id,
            lambda: waiting_claim(find_claim(connection, claim.claim_id)),
        )
    return find_claim(connection, claim.claim_id)


@router.post("/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(
    claim: Annotated[Claim, Depends(claim_in_progress)],
    decision: NewDecision,
    connection: Database,
) -> Claim:
    """Approve, decline or refer a claim in progress, with the payout and the reason."""
    undecided(claim)
    refusal = payout_refusal(connection, claim, decision.payout)
    if refusal:
        raise HTTPException(422, refusal)
    with connection:
        cursor = connection.execute(
            "UPDATE claims SET status = ?, decision = ?, payout = ?, reason = ?,"
            " policy_section = ?, decided_at = ?"
            " WHERE claim_id = ? AND status = ? AND decision IS NULL",
            (
                status_after(decision),
                decision.decision,
                decision.payout,
                decision.reason,
                decision.policy_section,
                now(),
                claim.claim_id,
                Status.IN_PROGRESS,
            ),
        )
    if cursor.rowcount == 0:
        refuse_stale(
            claim.claim_id,
            lambda: undecided(
                claim_in_progress(find_claim(connection, claim.claim_id))
            ),
        )
    return find_claim(connection, claim.claim_id)


@router.post("/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(
    claim: Annotated[Claim, Depends(claim_in_path)],
    payment: NewPayment,
    connection: Database,
) -> Claim:
    """Pay an approved claim its payout; over the limit, only after a sign-off."""
    payable(claim, payment.amount)
    with connection:
        cursor = connection.execute(
            "UPDATE claims SET status = ?, paid_amount = ?, paid_at = ?"
            " WHERE claim_id = ? AND decision = ? AND paid_amount IS NULL"
            " AND (payout <= ? OR signed_off_by IS NOT NULL)",
            (
                Status.DECIDED,
                payment.amount,
                now(),
                claim.claim_id,
                DecisionKind.APPROVE,
                approval_limit(),
            ),
        )
    if cursor.rowcount == 0:
        refuse_stale(
            claim.claim_id,
            lambda: payable(find_claim(connection, claim.claim_id), payment.amount),
        )
    return find_claim(connection, claim.claim_id)


@router.post("/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(
    claim: Annotated[Claim, Depends(claim_in_path)],
    sign_off: NewSignOff,
    connection: Database,
) -> Claim:
    """Sign off a payout over the limit as a handler, which pays it."""
    waiting_for_sign_off(claim)
    handler = find_handler(connection, sign_off.handler_id)
    refusal = sign_off_refusal(handler)
    if refusal:
        raise HTTPException(403, refusal)
    signed_off_at = now()
    with connection:
        cursor = connection.execute(
            "UPDATE claims SET status = ?, signed_off_by = ?, signed_off_at = ?,"
            " paid_amount = payout, paid_at = ?"
            " WHERE claim_id = ? AND status = ? AND paid_amount IS NULL",
            (
                Status.DECIDED,
                handler.handler_id,
                signed_off_at,
                signed_off_at,
                claim.claim_id,
                Status.WAITING_FOR_SIGN_OFF,
            ),
        )
    if cursor.rowcount == 0:
        refuse_stale(
            claim.claim_id,
            lambda: waiting_for_sign_off(find_claim(connection, claim.claim_id)),
        )
    return find_claim(connection, claim.claim_id)
