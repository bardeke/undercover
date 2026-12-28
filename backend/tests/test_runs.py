import pytest

from backend.tests import calls

TODOS = [
    {"text": "Work CLM-1003", "status": "done"},
    {"text": "Work CLM-1001", "status": "in_progress"},
    {"text": "Work CLM-1007", "status": "left_for_handler"},
    {"text": "Check for missed claims", "status": "to_do"},
]


def test_there_is_no_run_at_first(client):
    response = calls.get_current_run(client)
    assert response.status_code == 200
    assert response.json() is None


def test_start_run(client):
    run = calls.start_run(client, 5).json()
    assert run["run_id"] == 1
    assert run["cap"] == 5
    assert run["started_at"]
    assert run["finished_at"] is None
    assert run["summary"] is None
    assert run["todos"] == []
    assert calls.get_current_run(client).json() == run


def test_a_run_with_no_cap_works_the_whole_queue(client):
    assert calls.start_run(client, None).json()["cap"] is None


@pytest.mark.parametrize("cap", [0, -1])
def test_a_cap_is_at_least_one_or_none(client, cap):
    assert calls.start_run(client, cap).status_code == 422


def test_write_todos_replaces_the_list(client):
    calls.start_run(client, 5)
    calls.write_todos(client, 1, [{"text": "Plan", "status": "to_do"}])
    run = calls.write_todos(client, 1, TODOS).json()
    assert run["todos"] == TODOS
    assert calls.get_current_run(client).json()["todos"] == TODOS


@pytest.mark.parametrize(
    "todo",
    [{"text": "Work CLM-1001", "status": "skipped"}, {"text": " ", "status": "done"}],
)
def test_a_todo_needs_a_known_status_and_some_text(client, todo):
    calls.start_run(client, 5)
    assert calls.write_todos(client, 1, [todo]).status_code == 422


def test_todos_of_an_unknown_or_finished_run(client):
    response = calls.write_todos(client, 9, TODOS)
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no run 9"}
    calls.start_run(client, 5)
    calls.finish_run(client, 1)
    response = calls.write_todos(client, 1, TODOS)
    assert response.status_code == 409
    assert response.json() == {"detail": "Run 1 has finished"}


def test_finish_run(client):
    calls.start_run(client, 5)
    run = calls.finish_run(client, 1, "Three approved, one referred.").json()
    assert run["summary"] == "Three approved, one referred."
    assert run["finished_at"]
    assert calls.finish_run(client, 1).status_code == 409
    assert calls.finish_run(client, 2).status_code == 404


def test_the_current_run_is_the_latest(client):
    calls.start_run(client, 5)
    calls.start_run(client, 2)
    assert calls.get_current_run(client).json()["run_id"] == 2


def test_a_new_run_cleans_up_after_one_that_stopped(client):
    calls.start_run(client, 5)
    calls.start_claim(client, "CLM-1001")
    run = calls.start_run(client, 5).json()
    assert run["run_id"] == 2
    first = calls.get_current_run(client).json()
    assert first["run_id"] == 2
    stopped = calls.list_claims(client).json()[0]
    assert stopped["status"] == "waiting"
    assert stopped["failures"] == 1
    step = calls.list_steps(client, "CLM-1001").json()[-1]
    assert step["kind"] == "failed"
    assert step["thread_id"] == "run-2"
    assert step["text"] == (
        "Failed: the run working it stopped. Back in the queue to try again."
    )
    assert calls.finish_run(client, 1).status_code == 409


def test_a_new_run_leaves_decided_claims_alone(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "decline", 0)
    calls.start_run(client, 5)
    claim = calls.get_claim(client, "CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["failures"] == 0
