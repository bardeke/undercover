import pytest

from backend import db
from backend.tests import calls


def execute(sql, parameters=()):
    connection = db.connect()
    with connection:
        connection.execute(sql, parameters)
    connection.close()


def test_start_claim(client):
    response = calls.start_claim(client, "CLM-1001")
    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"


def test_start_claim_not_found(client):
    assert calls.start_claim(client, "CLM-9999").status_code == 404


def test_a_decided_claim_cant_be_started(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "decline", 0)
    response = calls.start_claim(client, "CLM-1001")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is already decided"


def test_a_claim_waiting_for_sign_off_cant_be_started(client):
    calls.start_claim(client, "CLM-1011")
    calls.record_decision(client, "CLM-1011", "approve", 1500)
    response = calls.start_claim(client, "CLM-1011")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1011 is waiting for sign-off"


def test_a_claim_in_progress_cant_be_started_again(client):
    calls.start_claim(client, "CLM-1001")
    response = calls.start_claim(client, "CLM-1001")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is in progress"


def test_a_failed_claim_goes_back_in_the_queue(client):
    calls.start_claim(client, "CLM-1001")
    claim = calls.fail_claim(client, "CLM-1001").json()
    assert claim["status"] == "waiting"
    assert claim["failures"] == 1
    step = calls.list_steps(client, "CLM-1001").json()[-1]
    assert step["kind"] == "failed"
    assert step["thread_id"] == "t1"
    assert step["text"] == (
        "Failed: no decision recorded. Back in the queue to try again."
    )


def test_a_claim_that_fails_twice_is_left_for_a_handler(client):
    calls.start_claim(client, "CLM-1001")
    calls.fail_claim(client, "CLM-1001")
    calls.start_claim(client, "CLM-1001")
    claim = calls.fail_claim(client, "CLM-1001", "the model provider timed out").json()
    assert claim["status"] == "left_for_handler"
    assert claim["failures"] == 2
    step = calls.list_steps(client, "CLM-1001").json()[-1]
    assert step["text"] == (
        "Failed again: the model provider timed out. Left for a handler."
    )
    response = calls.start_claim(client, "CLM-1001")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is left for a handler"


def test_only_a_claim_in_progress_can_fail(client):
    response = calls.fail_claim(client, "CLM-1001")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is waiting"
    assert calls.fail_claim(client, "CLM-9999").status_code == 404
    calls.start_claim(client, "CLM-1001")
    assert calls.fail_claim(client, "CLM-1001", reason=" ").status_code == 422


def test_an_unpaid_approval_survives_a_failure_and_is_paid_once(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    claim = calls.fail_claim(
        client, "CLM-1001", "approved for $420.00 but not paid"
    ).json()
    assert claim["status"] == "waiting"
    assert claim["decision"]["payout"] == 420.0
    claim = calls.start_claim(client, "CLM-1001").json()
    assert claim["status"] == "in_progress"
    assert claim["decision"]["payout"] == 420.0
    assert calls.record_decision(client, "CLM-1001", "approve", 400).status_code == 409
    assert calls.pay_claim(client, "CLM-1001", 420).json()["status"] == "decided"
    assert calls.pay_claim(client, "CLM-1001", 420).status_code == 409


def test_steps(client):
    for number in (1, 2):
        response = calls.record_step(
            client, "CLM-1001", f"Step {number}", kind="tool_call"
        )
        assert response.status_code == 200
    steps = calls.list_steps(client, "CLM-1001").json()
    assert [step["text"] for step in steps] == ["Step 1", "Step 2"]
    assert steps[0]["thread_id"] == "t1"
    assert steps[0]["kind"] == "tool_call"
    assert steps[0]["claim_id"] == "CLM-1001"
    assert steps[0]["created_at"]


def test_steps_of_an_unknown_claim(client):
    assert calls.list_steps(client, "CLM-9999").status_code == 404
    response = calls.record_step(client, "CLM-9999", "Hello")
    assert response.status_code == 404


def test_a_step_needs_a_known_kind(client):
    response = calls.record_step(client, "CLM-1001", "Hmm", kind="thought")
    assert response.status_code == 422


@pytest.mark.parametrize("decision", ["decline", "refer"])
def test_decline_or_refer_decides_the_claim(client, decision):
    calls.start_claim(client, "CLM-1001")
    claim = calls.record_decision(client, "CLM-1001", decision, 0).json()
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == decision
    assert claim["decision"]["payout"] == 0
    assert claim["decision"]["reason"] == "The reason."
    assert claim["decision"]["policy_section"] == "5"
    assert claim["payment"] is None


@pytest.mark.parametrize(
    ("decision", "payout", "reason", "section"),
    [
        ("decline", 50, "The reason.", "5"),
        ("refer", 50, "The reason.", "5"),
        ("approve", 0, "The reason.", "5"),
        ("approve", -10, "The reason.", "5"),
        ("approve", 100, "   ", "5"),
        ("approve", 100, "The reason.", ""),
        ("pay", 100, "The reason.", "5"),
    ],
)
def test_invalid_decisions(client, decision, payout, reason, section):
    calls.start_claim(client, "CLM-1001")
    response = calls.record_decision(
        client, "CLM-1001", decision, payout, reason=reason, policy_section=section
    )
    assert response.status_code == 422
    assert calls.get_claim(client, "CLM-1001").json()["decision"] is None


def test_a_payout_over_the_amount_claimed_is_refused(client):
    calls.start_claim(client, "CLM-1001")
    response = calls.record_decision(client, "CLM-1001", "approve", 500)
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "The payout of $500.00 is more than the $420.00 claimed"
    )
    assert calls.get_claim(client, "CLM-1001").json()["decision"] is None


def test_a_payout_over_the_benefit_maximum_is_refused(client):
    calls.start_claim(client, "CLM-1011")
    response = calls.record_decision(client, "CLM-1011", "approve", 1600)
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "The payout of $1,600.00 is over $1,500.00,"
        " the baggage maximum on the UnderCover Premium plan"
    )
    assert calls.record_decision(client, "CLM-1011", "approve", 1500).status_code == 200


def test_a_cancellation_payout_over_the_trip_cost_is_refused(client):
    execute("UPDATE policies SET trip_cost = 2000 WHERE policy_id = 'POL-2008'")
    calls.start_claim(client, "CLM-1008")
    response = calls.record_decision(client, "CLM-1008", "approve", 2440)
    assert response.status_code == 422
    assert response.json()["detail"] == (
        "The payout of $2,440.00 is over $2,000.00, the trip cost on the policy"
    )
    assert calls.record_decision(client, "CLM-1008", "approve", 2000).status_code == 200


def test_a_claim_not_in_progress_cant_take_a_decision(client):
    response = calls.record_decision(client, "CLM-1001", "decline", 0)
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is waiting"


def test_a_claim_takes_only_one_decision(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    response = calls.record_decision(client, "CLM-1001", "approve", 400)
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 already has a decision"


def test_an_approval_under_the_limit_is_paid_by_the_agent(client):
    calls.start_claim(client, "CLM-1001")
    claim = calls.record_decision(client, "CLM-1001", "approve", 420).json()
    assert claim["status"] == "in_progress"

    response = calls.pay_claim(client, "CLM-1001", 400)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "The payment must match the approved payout of $420.00"
    )
    assert calls.get_claim(client, "CLM-1001").json()["payment"] is None

    claim = calls.pay_claim(client, "CLM-1001", 420).json()
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    assert claim["payment"]["paid_at"]


def test_exactly_the_limit_is_paid_without_sign_off(client):
    calls.start_claim(client, "CLM-1011")
    assert calls.record_decision(client, "CLM-1011", "approve", 1000).json()[
        "status"
    ] == ("in_progress")
    assert calls.pay_claim(client, "CLM-1011", 1000).json()["status"] == "decided"


def test_over_the_limit_the_payment_waits_for_a_handler(client):
    calls.start_claim(client, "CLM-1011")
    claim = calls.record_decision(client, "CLM-1011", "approve", 1500).json()
    assert claim["status"] == "waiting_for_sign_off"

    response = calls.pay_claim(client, "CLM-1011", 1500)
    assert response.status_code == 409
    assert response.json()["detail"] == (
        "A payout over $1,000.00 needs a handler's sign-off"
    )
    assert calls.get_claim(client, "CLM-1011").json()["payment"] is None

    claim = calls.sign_off_claim(client, "CLM-1011", "HND-01").json()
    assert claim["status"] == "decided"
    assert claim["sign_off"]["handler_name"] == "Dana Whitfield"
    assert claim["sign_off"]["signed_off_at"]
    assert claim["payment"]["amount"] == 1500.0


def test_no_payment_before_an_approval(client):
    response = calls.pay_claim(client, "CLM-1001", 420)
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 has no approval to pay"
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "refer", 0)
    assert calls.pay_claim(client, "CLM-1001", 420).status_code == 409


def test_no_second_payment(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    calls.pay_claim(client, "CLM-1001", 420)
    response = calls.pay_claim(client, "CLM-1001", 420)
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 is already paid"


def test_sign_off_needs_a_claim_waiting_for_it(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    response = calls.sign_off_claim(client, "CLM-1001", "HND-01")
    assert response.status_code == 409
    assert response.json()["detail"] == "CLM-1001 isn't waiting for sign-off"


def test_sign_off_needs_a_known_handler(client):
    calls.start_claim(client, "CLM-1011")
    calls.record_decision(client, "CLM-1011", "approve", 1500)
    response = calls.sign_off_claim(client, "CLM-1011", "HND-99")
    assert response.status_code == 404
    assert response.json()["detail"] == "There is no handler HND-99"


def test_sign_off_needs_a_handler_who_can_approve_over_the_limit(client):
    execute(
        "UPDATE handlers SET can_approve_over_limit = 0 WHERE handler_id = 'HND-03'"
    )
    calls.start_claim(client, "CLM-1011")
    calls.record_decision(client, "CLM-1011", "approve", 1500)
    response = calls.sign_off_claim(client, "CLM-1011", "HND-03")
    assert response.status_code == 403
    assert response.json()["detail"] == (
        "Priya Raman can't sign off a payout over $1,000.00"
    )
    assert calls.get_claim(client, "CLM-1011").json()["payment"] is None


def test_list_handlers(client):
    handlers = calls.list_handlers(client).json()
    assert [handler["name"] for handler in handlers] == [
        "Dana Whitfield",
        "Marcus Oyelaran",
        "Priya Raman",
    ]
    assert all(handler["can_approve_over_limit"] for handler in handlers)


def test_the_queue_shows_decisions_and_payments(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    calls.pay_claim(client, "CLM-1001", 420)
    row = calls.list_claims(client).json()[0]
    assert row["status"] == "decided"
    assert row["decision"]["payout"] == 420.0
    assert row["payment"]["amount"] == 420.0
