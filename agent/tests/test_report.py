from agent import report


def test_tally_counts_how_the_claims_a_run_took_ended():
    claims = [
        {"claim_id": "CLM-1001", "status": "decided"},
        {"claim_id": "CLM-1002", "status": "decided"},
        {"claim_id": "CLM-1003", "status": "waiting_for_sign_off"},
        {"claim_id": "CLM-1004", "status": "left_for_handler"},
        {"claim_id": "CLM-1005", "status": "waiting"},
        {"claim_id": "CLM-1006", "status": "waiting"},
    ]
    taken = {"CLM-1001", "CLM-1002", "CLM-1003", "CLM-1004", "CLM-1005"}
    assert report.tally(claims, taken) == (
        "Worked 5 claims: 2 decided, 1 waiting for sign-off, 1 left for a handler,"
        " 1 back in the queue. 2 still waiting."
    )


def test_tally_of_a_run_that_worked_nothing():
    claims = [{"claim_id": "CLM-1001", "status": "waiting"}]
    assert report.tally(claims, set()) == (
        "Worked 0 claims: none finished. 1 still waiting."
    )
