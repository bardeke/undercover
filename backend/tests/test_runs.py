import pytest

TODOS = [
    {"text": "Work CLM-1003", "status": "done"},
    {"text": "Work CLM-1001", "status": "in_progress"},
    {"text": "Work CLM-1007", "status": "left_for_handler"},
    {"text": "Check for missed claims", "status": "to_do"},
]


def start_run(client, cap):
    return client.post("/api/runs", json={"cap": cap})


def write(client, run_id, todos):
    return client.put(f"/api/runs/{run_id}/todos", json={"todos": todos})


def finish(client, run_id, summary="Five claims worked."):
    return client.post(f"/api/runs/{run_id}/finish", json={"summary": summary})


def test_there_is_no_run_at_first(client):
    response = client.get("/api/runs/current")
    assert response.status_code == 200
    assert response.json() is None


def test_start_run(client):
    run = start_run(client, 5).json()
    assert run["run_id"] == 1
    assert run["cap"] == 5
    assert run["started_at"]
    assert run["finished_at"] is None
    assert run["summary"] is None
    assert run["todos"] == []
    assert client.get("/api/runs/current").json() == run


def test_a_run_with_no_cap_works_the_whole_queue(client):
    assert start_run(client, None).json()["cap"] is None


@pytest.mark.parametrize("body", [{"cap": 0}, {"cap": -1}, {}])
def test_a_cap_is_at_least_one_or_none(client, body):
    assert client.post("/api/runs", json=body).status_code == 422


def test_write_todos_replaces_the_list(client):
    start_run(client, 5)
    write(client, 1, [{"text": "Plan", "status": "to_do"}])
    run = write(client, 1, TODOS).json()
    assert run["todos"] == TODOS
    assert client.get("/api/runs/current").json()["todos"] == TODOS


@pytest.mark.parametrize(
    "todo",
    [{"text": "Work CLM-1001", "status": "skipped"}, {"text": " ", "status": "done"}],
)
def test_a_todo_needs_a_known_status_and_some_text(client, todo):
    start_run(client, 5)
    assert write(client, 1, [todo]).status_code == 422


def test_todos_of_an_unknown_or_finished_run(client):
    response = write(client, 9, TODOS)
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no run 9"}
    start_run(client, 5)
    finish(client, 1)
    response = write(client, 1, TODOS)
    assert response.status_code == 409
    assert response.json() == {"detail": "Run 1 has finished"}


def test_finish_run(client):
    start_run(client, 5)
    run = finish(client, 1, "Three approved, one referred.").json()
    assert run["summary"] == "Three approved, one referred."
    assert run["finished_at"]
    assert finish(client, 1).status_code == 409
    assert finish(client, 2).status_code == 404


def test_the_current_run_is_the_latest(client):
    start_run(client, 5)
    start_run(client, 2)
    assert client.get("/api/runs/current").json()["run_id"] == 2


def test_a_new_run_cleans_up_after_one_that_stopped(client):
    start_run(client, 5)
    client.post("/api/claims/CLM-1001/start")
    run = start_run(client, 5).json()
    assert run["run_id"] == 2
    first = client.get("/api/runs/current").json()
    assert first["run_id"] == 2
    stopped = client.get("/api/claims").json()[0]
    assert stopped["status"] == "waiting"
    assert stopped["failures"] == 1
    step = client.get("/api/claims/CLM-1001/steps").json()[-1]
    assert step["kind"] == "failed"
    assert step["thread_id"] == "run-2"
    assert step["text"] == (
        "Failed: the run working it stopped. Back in the queue to try again."
    )
    assert finish(client, 1).status_code == 409


def test_a_new_run_leaves_decided_claims_alone(client):
    client.post("/api/claims/CLM-1001/start")
    client.post(
        "/api/claims/CLM-1001/decision",
        json={
            "decision": "decline",
            "payout": 0,
            "reason": "The reason.",
            "policy_section": "5",
        },
    )
    start_run(client, 5)
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["status"] == "decided"
    assert claim["failures"] == 0
