import pytest

from agent import queue_agent
from agent.tests.stubs import call, claim_models, decide, plan, say, stub
from backend import instructions
from backend.tests import calls


def declines(claim_id):
    return stub(decide("decline", 0), say("Declined."))


def fails(times=4):
    return stub(*[RuntimeError("The model provider is down")] * times)


def text_of(prompt):
    return " ".join(str(message.content) for message in prompt)


def work(claim_id):
    return call("work_claim", claim_id=claim_id)


def test_a_capped_run_plans_works_and_sums_up(client):
    lines = []
    queue = stub(
        call("list_waiting_claims"),
        plan(("Work CLM-1003", "in_progress"), ("Work CLM-1001", "to_do")),
        work("CLM-1003"),
        plan(("Work CLM-1003", "done"), ("Work CLM-1001", "in_progress")),
        work("CLM-1001"),
        plan(("Work CLM-1003", "done"), ("Work CLM-1001", "done")),
        say("Two claims declined."),
    )
    helpers = {"CLM-1003": [declines("CLM-1003")], "CLM-1001": [declines("CLM-1001")]}
    first_helper = helpers["CLM-1003"][0]
    run, finished = queue_agent.run_queue(2, lines.append, queue, claim_models(helpers))
    assert lines == ["CLM-1003: declined", "CLM-1001: declined"]
    assert finished.summary == "Two claims declined."
    assert finished.finished_at
    assert [todo.model_dump() for todo in finished.todos] == [
        {"text": "Work CLM-1003", "status": "done"},
        {"text": "Work CLM-1001", "status": "done"},
    ]
    assert calls.get_current_run(client).json() == finished.model_dump()
    assert run.taken == {"CLM-1003", "CLM-1001"}
    threads = [
        {step["thread_id"] for step in calls.list_steps(client, claim_id).json()}
        for claim_id in ("CLM-1003", "CLM-1001")
    ]
    assert [len(thread) for thread in threads] == [1, 1]
    assert threads[0] != threads[1]
    assert len(queue.prompts) == 7
    last = text_of(queue.prompts[-1])
    assert "CLM-1003: declined" in last
    assert "CLM-1001: declined" in last
    assert "record_decision" not in last
    assert first_helper.prompts[0][1].content == "Work claim CLM-1003."
    assert len(first_helper.prompts[0]) == 2


def test_the_cap_keeps_the_other_claims_waiting(client):
    lines = []
    queue = stub(work("CLM-1001"), work("CLM-1002"), work("CLM-1003"), say("Done."))
    helpers = {"CLM-1001": [declines("CLM-1001")], "CLM-1002": [declines("CLM-1002")]}
    queue_agent.run_queue(2, lines.append, queue, claim_models(helpers))
    assert lines[2] == "CLM-1003 wasn't started: the run's cap of 2 claims is reached"
    assert calls.get_claim(client, "CLM-1003").json()["status"] == "waiting"
    assert calls.list_steps(client, "CLM-1003").json() == []
    claims = calls.list_claims(client).json()
    assert sum(claim["status"] == "waiting" for claim in claims) == 23


def test_a_failed_claim_doesnt_stop_the_run_and_twice_is_left_for_a_handler(
    client,
):
    lines = []
    queue = stub(
        work("CLM-1001"),
        work("CLM-1002"),
        say("Done."),
        work("CLM-1001"),
        say("One declined, one left for a handler."),
    )
    helpers = {"CLM-1001": [fails(), fails()], "CLM-1002": [declines("CLM-1002")]}
    _, finished = queue_agent.run_queue(2, lines.append, queue, claim_models(helpers))
    assert lines == [
        "CLM-1001: failed (RuntimeError: The model provider is down),"
        " back in the queue",
        "CLM-1002: declined",
        "CLM-1001: failed twice (RuntimeError: The model provider is down),"
        " left for a handler",
    ]
    assert finished.summary == "One declined, one left for a handler."
    assert calls.get_claim(client, "CLM-1001").json()["status"] == "left_for_handler"


def test_a_failed_claim_goes_back_in_the_queue_and_is_tried_again(client):
    lines = []
    queue = stub(work("CLM-1001"), say("Done."), work("CLM-1001"), say("Declined."))
    helpers = {"CLM-1001": [stub(say("Stopped early.")), declines("CLM-1001")]}
    run, _ = queue_agent.run_queue(1, lines.append, queue, claim_models(helpers))
    assert lines == [
        "CLM-1001: failed (no decision recorded), back in the queue",
        "CLM-1001: declined",
    ]
    claim = calls.get_claim(client, "CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["failures"] == 1
    assert run.taken == {"CLM-1001"}


def test_the_agent_is_sent_back_to_claims_it_missed(client):
    queue = stub(
        work("CLM-1001"),
        work("CLM-1002"),
        say("Done."),
        work("CLM-1003"),
        say("Three declined."),
    )
    helpers = {
        claim_id: [declines(claim_id)]
        for claim_id in ("CLM-1001", "CLM-1002", "CLM-1003")
    }
    run, finished = queue_agent.run_queue(3, print, queue, claim_models(helpers))
    reminder = queue.prompts[3][-1].content
    assert reminder.startswith(
        "Before you finish: these claims are waiting, and this run can still work"
        " them: CLM-1003, CLM-1004,"
    )
    assert run.taken == {"CLM-1001", "CLM-1002", "CLM-1003"}
    assert finished.summary == "Three declined."


def test_a_run_ends_after_two_reminders(client):
    queue = stub(work("CLM-1001"), say("Done."), say("Still done."), say("Done!"))
    helpers = {"CLM-1001": [declines("CLM-1001")]}
    _, finished = queue_agent.run_queue(3, print, queue, claim_models(helpers))
    assert finished.summary == "Done!"
    reminders = [
        message
        for message in queue.prompts[-1]
        if str(message.content).startswith("Before you finish")
    ]
    assert len(reminders) == 2


def test_a_queue_agent_that_keeps_failing_finishes_the_run(client):
    with pytest.raises(RuntimeError, match="The model provider is down"):
        queue_agent.run_queue(2, print, fails(), claim_models({}))
    run = calls.get_current_run(client).json()
    assert run["summary"] == (
        "The run stopped: RuntimeError: The model provider is down"
    )
    claims = calls.list_claims(client).json()
    assert all(claim["status"] != "in_progress" for claim in claims)


def test_both_agents_take_their_instructions_from_the_backend(
    client, tmp_path, monkeypatch
):
    (tmp_path / "queue.md").write_text("Queue instructions", encoding="utf-8")
    (tmp_path / "claim.md").write_text("Claim instructions", encoding="utf-8")
    monkeypatch.setattr(instructions, "FOLDER", tmp_path)
    queue = stub(work("CLM-1001"), say("Declined."))
    helper = declines("CLM-1001")
    queue_agent.run_queue(1, print, queue, claim_models({"CLM-1001": [helper]}))
    assert queue.prompts[0][0].content == "Queue instructions"
    assert queue.prompts[0][1].content == (
        "Work the queue. This run can work up to 1 claims."
    )
    assert helper.prompts[0][0].content == "Claim instructions"


def test_the_request_and_the_call_limit(client):
    assert queue_agent.request(None) == (
        "Work the queue. This run can work every waiting claim."
    )
    assert queue_agent.call_limit(5) == 30
    assert queue_agent.call_limit(None) == 110
