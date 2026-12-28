import itertools

import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage

from agent import main
from backend import main as backend


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    prompts: list = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.prompts.append(messages)
        return super()._generate(messages, stop, run_manager, **kwargs)


CALL_IDS = itertools.count()


def call(name, **args):
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": f"call-{next(CALL_IDS)}"}],
    )


def reads(claim_id, policy_id, customer_id):
    return [
        call("get_claim", claim_id=claim_id),
        call("get_policy", policy_id=policy_id),
        call("get_claim_history", customer_id=customer_id),
        call("get_section", document_id="policy_wording", number=3),
    ]


def decide(claim_id, decision, payout):
    return call(
        "record_decision",
        claim_id=claim_id,
        decision=decision,
        payout=payout,
        reason="The reason.",
        policy_section="Section 3, Trip Delay",
    )


def stub(*replies):
    return StubModel(messages=iter(replies))


def test_approve_and_pay(client):
    claim = main.run(
        "CLM-1001",
        "thread-1",
        stub(
            *reads("CLM-1001", "POL-2001", "CUS-3001"),
            decide("CLM-1001", "approve", 420),
            call("pay_claim", claim_id="CLM-1001", amount=420),
            AIMessage(content="Approved CLM-1001 for $420.00."),
        ),
    )
    assert claim["status"] == "decided"
    assert claim["payment"]["amount"] == 420.0
    steps = client.get("/api/claims/CLM-1001/steps").json()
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
    assert steps[2]["text"] == 'get_policy(policy_id="POL-2001")'
    assert {step["thread_id"] for step in steps} == {"thread-1"}


def test_the_sections_read_are_recorded_on_the_claim(client):
    main.run(
        "CLM-1020",
        "thread-1",
        stub(
            call("get_section", document_id="policy_wording", number=5),
            call("get_section", document_id="claims_manual", number=7),
            call("get_section", document_id="claims_manual", number=99),
            AIMessage(content="Read."),
        ),
    )
    steps = client.get("/api/claims/CLM-1020/steps").json()
    assert [step["text"] for step in steps if step["kind"] == "read"] == [
        "Policy wording, section 5: Baggage and Personal Effects",
        "Claims manual, section 7: Interpretation notes",
    ]
    assert steps[5] == {
        **steps[5],
        "kind": "tool_result",
        "text": 'get_section: {"refused": "There is no section 99 in claims_manual"}',
    }
    assert not any("## 7. Interpretation notes" in step["text"] for step in steps)


def test_the_contents_and_a_search_are_recorded_as_results(client):
    main.run(
        "CLM-1020",
        "thread-1",
        stub(
            call("list_documents"),
            call("search_documents", words="monkey"),
            AIMessage(content="Looked."),
        ),
    )
    steps = client.get("/api/claims/CLM-1020/steps").json()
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
    claim = main.run(
        "CLM-1011",
        "thread-1",
        stub(
            call("get_claim", claim_id="CLM-1011"),
            decide("CLM-1011", "approve", 1500),
            call("pay_claim", claim_id="CLM-1011", amount=1500),
            AIMessage(content="Approved; it waits for sign-off."),
        ),
    )
    assert claim["status"] == "waiting_for_sign_off"
    assert claim["payment"] is None
    steps = client.get("/api/claims/CLM-1011/steps").json()
    assert steps[-2]["text"] == (
        'pay_claim: {"refused": "A payout over $1,000.00 needs a handler\'s sign-off"}'
    )
    assert all(step["kind"] != "needs_attention" for step in steps)


def test_decline(client):
    claim = main.run(
        "CLM-1001",
        "thread-1",
        stub(decide("CLM-1001", "decline", 0), AIMessage(content="Declined.")),
    )
    assert claim["status"] == "decided"
    assert claim["decision"]["decision"] == "decline"
    assert claim["payment"] is None


def test_a_refused_payout_can_be_corrected(client):
    claim = main.run(
        "CLM-1001",
        "thread-1",
        stub(
            decide("CLM-1001", "approve", 500),
            decide("CLM-1001", "approve", 370),
            call("pay_claim", claim_id="CLM-1001", amount=370),
            AIMessage(content="Approved."),
        ),
    )
    assert claim["decision"]["payout"] == 370.0
    assert claim["payment"]["amount"] == 370.0
    steps = client.get("/api/claims/CLM-1001/steps").json()
    assert "is more than the $420.00 claimed" in steps[1]["text"]


def test_an_approval_left_unpaid_needs_attention(client):
    claim = main.run(
        "CLM-1001",
        "thread-1",
        stub(decide("CLM-1001", "approve", 420), AIMessage(content="Approved.")),
    )
    assert claim["status"] == "in_progress"
    assert main.unfinished(claim) == "approved for $420.00 but not paid"
    last = client.get("/api/claims/CLM-1001/steps").json()[-1]
    assert last["kind"] == "needs_attention"
    assert last["text"] == "Needs attention: approved for $420.00 but not paid."


def test_a_run_without_a_decision_needs_attention(client):
    claim = main.run("CLM-1001", "thread-1", stub(AIMessage(content="Done.")))
    assert main.unfinished(claim) == "no decision recorded"
    last = client.get("/api/claims/CLM-1001/steps").json()[-1]
    assert last["text"] == "Needs attention: no decision recorded."


def test_the_instructions_come_from_the_backend(client, tmp_path, monkeypatch):
    instructions = tmp_path / "instructions.md"
    instructions.write_text("Custom instructions", encoding="utf-8")
    monkeypatch.setattr(backend, "INSTRUCTIONS", instructions)
    model = stub(AIMessage(content="Done."))
    main.run("CLM-1001", "thread-1", model)
    assert model.prompts[0][0].content == "Custom instructions"


def test_a_decided_claim_cant_be_run_again(client):
    main.run(
        "CLM-1001",
        "thread-1",
        stub(decide("CLM-1001", "decline", 0), AIMessage(content="Declined.")),
    )
    with pytest.raises(Exception, match="409 Conflict"):
        main.run("CLM-1001", "thread-2", stub(AIMessage(content="Done.")))


def test_model_name(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")
    monkeypatch.delenv("MODEL_NAME", raising=False)
    default = main.model()
    assert default.model_name == "deepseek/deepseek-v4.1-flash"
    assert default.reasoning_effort == "low"
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    assert main.model().model_name == "openrouter/free"
