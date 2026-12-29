"""Two requests that both pass a check before writing: only the first may write.

Each test reads a record, changes it through another request, then makes a write
with the record as it was read, as a request that passed its check just before the
other one wrote would. The rule in the write's `WHERE` clause refuses it.
"""

from contextlib import contextmanager

import pytest
from fastapi import HTTPException

from backend import runs
from backend.claim_records import claim_in_path
from backend.main import app
from backend.models import Claim, Run
from backend.runs import unfinished_run
from backend.stale_writes import refuse_stale
from backend.tests import calls


@contextmanager
def stale(dependency, record):
    """Give the routes `record` as it was read, whatever has happened to it since."""
    app.dependency_overrides[dependency] = lambda: record
    try:
        yield
    finally:
        del app.dependency_overrides[dependency]


def read_claim(client, claim_id):
    return Claim.model_validate(calls.get_claim(client, claim_id).json())


def read_run(client):
    return Run.model_validate(calls.get_current_run(client).json())


def refused(response, detail):
    assert response.status_code == 409
    assert response.json()["detail"] == detail


def test_a_stale_start_is_refused(client):
    claim = read_claim(client, "CLM-1001")
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "decline", 0)
    before = calls.get_claim(client, "CLM-1001").json()
    with stale(claim_in_path, claim):
        refused(calls.start_claim(client, "CLM-1001"), "CLM-1001 is already decided")
    assert calls.get_claim(client, "CLM-1001").json() == before


def test_a_stale_decision_is_refused(client):
    calls.start_claim(client, "CLM-1001")
    claim = read_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    before = calls.get_claim(client, "CLM-1001").json()
    with stale(claim_in_path, claim):
        response = calls.record_decision(client, "CLM-1001", "decline", 0)
    refused(response, "CLM-1001 already has a decision")
    assert calls.get_claim(client, "CLM-1001").json() == before


def test_the_same_payment_sent_twice_pays_once(client):
    calls.start_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "approve", 420)
    claim = read_claim(client, "CLM-1001")
    paid = calls.pay_claim(client, "CLM-1001", 420).json()
    refused(calls.pay_claim(client, "CLM-1001", 420), "CLM-1001 is already paid")
    with stale(claim_in_path, claim):
        response = calls.pay_claim(client, "CLM-1001", 420)
    refused(response, "CLM-1001 is already paid")
    assert calls.get_claim(client, "CLM-1001").json()["payment"] == paid["payment"]


def test_a_stale_sign_off_is_refused(client):
    calls.start_claim(client, "CLM-1011")
    calls.record_decision(client, "CLM-1011", "approve", 1500)
    claim = read_claim(client, "CLM-1011")
    calls.sign_off_claim(client, "CLM-1011", "HND-01")
    before = calls.get_claim(client, "CLM-1011").json()
    with stale(claim_in_path, claim):
        response = calls.sign_off_claim(client, "CLM-1011", "HND-02")
    refused(response, "CLM-1011 isn't waiting for sign-off")
    assert calls.get_claim(client, "CLM-1011").json() == before
    assert before["sign_off"]["handler_id"] == "HND-01"


def test_a_stale_failure_is_refused(client):
    calls.start_claim(client, "CLM-1001")
    claim = read_claim(client, "CLM-1001")
    calls.fail_claim(client, "CLM-1001")
    before = calls.get_claim(client, "CLM-1001").json()
    with stale(claim_in_path, claim):
        refused(calls.fail_claim(client, "CLM-1001"), "CLM-1001 is waiting")
    assert calls.get_claim(client, "CLM-1001").json() == before
    assert len(calls.list_steps(client, "CLM-1001").json()) == 1


def test_a_failure_counted_from_a_stale_record_is_refused(client):
    calls.start_claim(client, "CLM-1001")
    claim = read_claim(client, "CLM-1001")
    calls.fail_claim(client, "CLM-1001")
    calls.start_claim(client, "CLM-1001")
    before = calls.get_claim(client, "CLM-1001").json()
    assert (before["status"], before["failures"]) == ("in_progress", 1)
    with stale(claim_in_path, claim):
        response = calls.fail_claim(client, "CLM-1001")
    refused(response, "CLM-1001 changed while the request was made")
    assert calls.get_claim(client, "CLM-1001").json() == before


def test_a_stale_to_do_list_is_refused(client):
    calls.start_run(client, 5)
    run = read_run(client)
    calls.finish_run(client, run.run_id)
    before = calls.get_current_run(client).json()
    with stale(unfinished_run, run):
        response = calls.write_todos(
            client, run.run_id, [{"text": "Work CLM-1001", "status": "to_do"}]
        )
    refused(response, f"Run {run.run_id} has finished")
    assert calls.get_current_run(client).json() == before


def test_a_stale_finish_is_refused(client):
    calls.start_run(client, 5)
    run = read_run(client)
    calls.finish_run(client, run.run_id, "First summary.")
    before = calls.get_current_run(client).json()
    with stale(unfinished_run, run):
        response = calls.finish_run(client, run.run_id, "Second summary.")
    refused(response, f"Run {run.run_id} has finished")
    assert calls.get_current_run(client).json() == before


def test_a_run_leaves_alone_a_claim_that_moved_on(client, monkeypatch):
    calls.start_claim(client, "CLM-1001")
    claim = read_claim(client, "CLM-1001")
    calls.record_decision(client, "CLM-1001", "decline", 0)
    before = calls.get_claim(client, "CLM-1001").json()
    monkeypatch.setattr(runs, "claims_with_status", lambda connection, status: [claim])
    assert calls.start_run(client, 5).status_code == 200
    assert calls.get_claim(client, "CLM-1001").json() == before


def test_a_record_that_changed_back_is_still_refused():
    with pytest.raises(HTTPException) as refusal:
        refuse_stale("CLM-1001", lambda: None)
    assert refusal.value.status_code == 409
    assert refusal.value.detail == "CLM-1001 changed while the request was made"
