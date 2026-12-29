from agent import report
from agent.records import ClaimSummary, Status


def claim(claim_id, status):
    """A claim as the queue lists it, with only what the report reads."""
    return ClaimSummary.model_construct(
        claim_id=claim_id, status=status, decision=None, payment=None
    )


def test_tally_counts_how_the_claims_a_run_took_ended():
    claims = [
        claim("CLM-1001", Status.DECIDED),
        claim("CLM-1002", Status.DECIDED),
        claim("CLM-1003", Status.WAITING_FOR_SIGN_OFF),
        claim("CLM-1004", Status.LEFT_FOR_HANDLER),
        claim("CLM-1005", Status.WAITING),
        claim("CLM-1006", Status.WAITING),
    ]
    taken = {"CLM-1001", "CLM-1002", "CLM-1003", "CLM-1004", "CLM-1005"}
    assert report.tally(claims, taken) == (
        "Worked 5 claims: 2 decided, 1 waiting for sign-off, 1 left for a handler,"
        " 1 back in the queue. 2 still waiting."
    )


def test_tally_of_a_run_that_worked_nothing():
    claims = [claim("CLM-1001", Status.WAITING)]
    assert report.tally(claims, set()) == (
        "Worked 0 claims: none finished. 1 still waiting."
    )


def test_a_claim_with_no_decision_says_so():
    assert report.line(claim("CLM-1001", Status.IN_PROGRESS), None) == (
        "CLM-1001: no decision recorded"
    )
