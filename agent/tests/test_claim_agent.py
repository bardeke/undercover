import httpx

from agent import api, claim_agent, model
from agent.tests.stubs import call, decide, say, stub
from backend import instructions
from backend.tests import calls


def reads():
    return [
        call("get_claim"),
        call("get_policy"),
        call("get_claim_history"),
        call("get_section", document_id="policy_wording", number=3),
    ]


def steps_of(client, claim_id):
    return calls.list_steps(client, claim_id).json()


def claim_of(client, claim_id):
    return calls.get_claim(client, claim_id).json()


def test_approve_and_pay(client):
    line = claim_agent.work(
        "CLM-1001",
        stub(
            *reads(),
            decide("approve", 420),
            call("pay_claim", amount=420),
            say("Approved CLM-1001 for $420.00."),
        ),
    )
    assert line == "CLM-1001: approved, $420.00 paid"
    claim = claim_of(client, "CLM-1001")
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    steps = steps_of(client, "CLM-1001")
    assert [
        (step["kind"], step["text"].split("(")[0].split(":")[0]) for step in steps
    ] == [
        ("tool_call", "get_claim"),
        ("tool_result", "get_claim"),
        ("tool_call", "get_policy"),
        ("tool_result", "get_policy"),
        ("tool_call", "get_claim_history"),
        ("tool_result", "get_claim_history"),
        ("tool_call", "get_section"),
        ("read", "Policy wording, section 3"),
        ("tool_call", "record_decision"),
        ("tool_result", "record_decision"),
        ("tool_call", "pay_claim"),
        ("tool_result", "pay_claim"),
        ("message", "Approved CLM-1001 for $420.00."),
    ]
    assert steps[2]["text"] == "get_policy()"
    assert '"policy_id": "POL-2001"' in steps[3]["text"]
    assert '"customer_id": "CUS-3001"' in steps[5]["text"]
    assert len({step["thread_id"] for step in steps}) == 1


def test_the_tools_take_no_ids_from_the_model(client):
    model = stub(say("Done."))
    claim_agent.work("CLM-1001", model)
    inputs = {
        each["function"]["name"]: set(each["function"]["parameters"]["properties"])
        for each in model.tools
    }
    assert inputs == {
        "get_claim": set(),
        "get_policy": set(),
        "get_claim_history": set(),
        "list_documents": set(),
        "search_documents": {"words"},
        "get_section": {"document_id", "number"},
        "record_decision": {"decision", "payout", "reason", "policy_section"},
        "pay_claim": {"amount"},
    }


def test_a_decision_lands_on_the_claim_given_while_another_is_in_progress(client):
    calls.start_claim(client, "CLM-1002")
    reason = "The reason."
    line = claim_agent.work(
        "CLM-1001",
        stub(
            call(
                "record_decision",
                claim_id="CLM-1002",
                decision="approve",
                payout=420,
                reason=reason,
                policy_section="Section 3, Trip Delay",
            ),
            call("pay_claim", claim_id="CLM-1002", amount=420),
            say("Approved."),
        ),
    )
    assert line == "CLM-1001: approved, $420.00 paid"
    assert claim_of(client, "CLM-1001")["payment"]["amount"] == 420.0
    other = claim_of(client, "CLM-1002")
    assert other["status"] == "in_progress"
    assert other["decision"] is None
    assert other["payment"] is None
    assert steps_of(client, "CLM-1002") == []


def test_the_sections_read_are_recorded_on_the_claim(client):
    claim_agent.work(
        "CLM-1020",
        stub(
            call("get_section", document_id="policy_wording", number=5),
            call("get_section", document_id="claims_manual", number=7),
            call("get_section", document_id="claims_manual", number=99),
            say("Read."),
        ),
    )
    steps = steps_of(client, "CLM-1020")
    assert [step["text"] for step in steps if step["kind"] == "read"] == [
        "Policy wording, section 5: Baggage and Personal Effects",
        "Claims manual, section 7: Interpretation notes",
    ]
    assert steps[5]["kind"] == "tool_result"
    assert steps[5]["text"] == (
        "get_section: Refused: There is no section 99 in claims_manual"
    )
    assert not any("## 7. Interpretation notes" in step["text"] for step in steps)


def test_the_contents_and_a_search_are_recorded_as_results(client):
    claim_agent.work(
        "CLM-1020",
        stub(
            call("list_documents"),
            call("search_documents", words="monkey"),
            say("Looked."),
        ),
    )
    steps = steps_of(client, "CLM-1020")
    assert [step["kind"] for step in steps[:4]] == [
        "tool_call",
        "tool_result",
        "tool_call",
        "tool_result",
    ]
    assert steps[0]["text"] == "list_documents()"
    assert steps[1]["text"].startswith('list_documents: [{"document_id": "policy_')
    assert steps[2]["text"] == 'search_documents(words="monkey")'
    assert steps[3]["text"] == (
        'search_documents: [{"document_id": "claims_manual", "number": 7,'
        ' "title": "Interpretation notes"}]'
    )


def test_a_payment_over_the_limit_is_refused(client):
    line = claim_agent.work(
        "CLM-1011",
        stub(
            call("get_claim"),
            decide("approve", 1500),
            call("pay_claim", amount=1500),
            say("Approved; it waits for sign-off."),
        ),
    )
    assert line == "CLM-1011: approved for $1,500.00, waiting for sign-off"
    claim = claim_of(client, "CLM-1011")
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["payment"] is None
    steps = steps_of(client, "CLM-1011")
    assert steps[-2]["text"] == (
        "pay_claim: Refused: A payout over $1,000.00 needs a handler's sign-off"
    )
    assert all(step["kind"] != "failed" for step in steps)


def test_decline_and_refer(client):
    line = claim_agent.work("CLM-1001", stub(decide("decline", 0), say("No.")))
    assert line == "CLM-1001: declined"
    assert claim_of(client, "CLM-1001")["payment"] is None
    line = claim_agent.work("CLM-1002", stub(decide("refer", 0), say("Refer.")))
    assert line == "CLM-1002: referred"


def test_a_refused_payout_can_be_corrected(client):
    claim_agent.work(
        "CLM-1001",
        stub(
            decide("approve", 500),
            decide("approve", 370),
            call("pay_claim", amount=370),
            say("Approved."),
        ),
    )
    claim = claim_of(client, "CLM-1001")
    assert claim["decision"]["payout"] == 370.0
    assert claim["payment"]["amount"] == 370.0
    assert "is more than the $420.00 claimed" in steps_of(client, "CLM-1001")[1]["text"]


def test_a_try_without_a_decision_fails_and_goes_back_in_the_queue(client):
    line = claim_agent.work("CLM-1001", stub(say("Done.")))
    assert line == "CLM-1001: failed (no decision recorded), back in the queue"
    claim = claim_of(client, "CLM-1001")
    assert claim["status"] == "waiting"
    assert claim["failures"] == 1
    last = steps_of(client, "CLM-1001")[-1]
    assert last["kind"] == "failed"
    assert last["text"] == (
        "Failed: no decision recorded. Back in the queue to try again."
    )


def test_an_unpaid_approval_is_paid_once_on_the_next_try(client):
    line = claim_agent.work("CLM-1001", stub(decide("approve", 420), say("Ok.")))
    assert line == (
        "CLM-1001: failed (approved for $420.00 but not paid), back in the queue"
    )
    assert claim_of(client, "CLM-1001")["decision"]["payout"] == 420.0
    line = claim_agent.work(
        "CLM-1001",
        stub(
            decide("approve", 400),
            call("pay_claim", amount=420),
            say("Paid."),
        ),
    )
    assert line == "CLM-1001: approved, $420.00 paid"
    claim = claim_of(client, "CLM-1001")
    assert claim["decision"]["payout"] == 420.0
    steps = steps_of(client, "CLM-1001")
    assert "record_decision: Refused: CLM-1001 already has a decision" in [
        step["text"] for step in steps
    ]


def test_a_claim_that_fails_twice_is_left_for_a_handler(client):
    claim_agent.work("CLM-1001", stub(say("Done.")))
    line = claim_agent.work("CLM-1001", stub(say("Done again.")))
    assert line == "CLM-1001: failed twice (no decision recorded), left for a handler"
    claim = claim_of(client, "CLM-1001")
    assert claim["status"] == "left_for_handler"
    assert claim["failures"] == 2


def test_a_model_call_that_fails_is_retried(client):
    model = stub(
        RuntimeError("The model provider timed out"),
        decide("decline", 0),
        say("Declined."),
    )
    assert claim_agent.work("CLM-1001", model) == "CLM-1001: declined"
    assert claim_of(client, "CLM-1001")["failures"] == 0
    assert len(model.prompts) == 3


def test_a_model_that_keeps_failing_fails_the_try(client):
    model = stub(*[RuntimeError("The model provider is down")] * 4)
    line = claim_agent.work("CLM-1001", model)
    assert line == (
        "CLM-1001: failed (RuntimeError: The model provider is down), back in the queue"
    )
    assert len(model.prompts) == 4
    assert claim_of(client, "CLM-1001")["status"] == "waiting"


def test_a_backend_call_that_fails_is_retried_then_passed_to_the_model(
    client, monkeypatch
):
    call_backend = api.call
    tries = []

    def flaky(record, method, path, body=None, params=None):
        if path.startswith("/policies/"):
            tries.append(path)
            raise httpx.ConnectError("The backend is down")
        return call_backend(record, method, path, body, params)

    monkeypatch.setattr(api, "call", flaky)
    line = claim_agent.work(
        "CLM-1001",
        stub(
            call("get_policy"),
            decide("refer", 0),
            say("Referred."),
        ),
    )
    assert line == "CLM-1001: referred"
    assert len(tries) == 3
    result = steps_of(client, "CLM-1001")[1]
    assert result["kind"] == "tool_result"
    assert "The backend is down" in result["text"]


def test_a_claim_agent_that_never_stops_is_cut_off(client, monkeypatch):
    monkeypatch.setattr(claim_agent, "CALL_LIMIT", 3)
    model = stub(*[call("get_claim") for _ in range(5)])
    line = claim_agent.work("CLM-1001", model)
    assert line == "CLM-1001: failed (no decision recorded), back in the queue"
    assert len(model.prompts) == 3


def test_a_claim_that_isnt_waiting_isnt_started(client):
    claim_agent.work("CLM-1001", stub(decide("decline", 0), say("No.")))
    line = claim_agent.work("CLM-1001", stub(say("Done.")))
    assert line == "CLM-1001 wasn't started: CLM-1001 is already decided"
    assert claim_of(client, "CLM-1001")["failures"] == 0
    assert all(step["kind"] != "failed" for step in steps_of(client, "CLM-1001"))


def test_the_instructions_come_from_the_backend(client, tmp_path, monkeypatch):
    (tmp_path / "claim.md").write_text("Custom instructions", encoding="utf-8")
    (tmp_path / "queue.md").write_text("Queue instructions", encoding="utf-8")
    monkeypatch.setattr(instructions, "FOLDER", tmp_path)
    model = stub(say("Done."))
    claim_agent.work("CLM-1001", model)
    assert model.prompts[0][0].content == "Custom instructions"
    assert model.prompts[0][1].content == "Work claim CLM-1001."
    assert len(model.prompts[0]) == 2


def test_model(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    default = model.model()
    assert default.model_name == "deepseek/deepseek-v4.1-flash"
    assert default.reasoning_effort == "low"
    assert default.request_timeout == 120
    assert default.max_retries == 0
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert model.model().model_name == "openrouter/free"
