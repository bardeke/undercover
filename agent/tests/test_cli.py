import importlib
import os

import pytest

from agent import api, claim_agent, model, queue_agent
from agent.context import QueueRun
from agent.records import Claim, ClaimSummary, Run, Status

cli = importlib.import_module("agent.__main__")


def worked(monkeypatch, tries):
    """Stub the claim agent and the backend: each claim's tries end as scripted."""
    done = []
    statuses = {}

    def work(claim_id):
        done.append(claim_id)
        line, statuses[claim_id] = tries[claim_id].pop(0)
        return line

    monkeypatch.setattr(
        api,
        "get_claim",
        lambda claim_id: Claim.model_construct(status=statuses[claim_id]),
    )
    monkeypatch.setattr(claim_agent, "work", work)
    return done


def queued(monkeypatch):
    """Stub the queue agent: record each run's cap, and report two claims."""
    caps = []

    def run_queue(cap, announce):
        caps.append(cap)
        announce("CLM-1001: declined")
        run = QueueRun(run_id=1, cap=cap, announce=announce, taken={"CLM-1001"})
        return run, Run.model_construct(summary="One claim declined.")

    monkeypatch.setattr(queue_agent, "run_queue", run_queue)
    monkeypatch.setattr(
        api,
        "list_claims",
        lambda: [
            ClaimSummary.model_construct(claim_id="CLM-1001", status=Status.DECIDED),
            ClaimSummary.model_construct(claim_id="CLM-1002", status=Status.WAITING),
        ],
    )
    return caps


def test_runs_the_queue_agent_on_the_whole_queue(monkeypatch, capsys):
    caps = queued(monkeypatch)
    cli.main([])
    assert caps == [None]
    assert capsys.readouterr().out == (
        "CLM-1001: declined\n"
        "\nSummary:\nOne claim declined.\n\n"
        "Worked 1 claim: 1 decided. 1 still waiting.\n"
    )


def test_caps_a_run(monkeypatch):
    caps = queued(monkeypatch)
    cli.main(["--cap", "5"])
    assert caps == [5]


def test_a_named_claim_that_fails_is_tried_once_more(monkeypatch, capsys):
    tries = {
        "CLM-1007": [
            ("CLM-1007: failed (no decision recorded), back in the queue", "waiting"),
            ("CLM-1007: approved, $99.00 paid", "decided"),
        ]
    }
    done = worked(monkeypatch, tries)
    cli.main(["CLM-1007"])
    assert done == ["CLM-1007", "CLM-1007"]
    assert capsys.readouterr().out == (
        "CLM-1007: failed (no decision recorded), back in the queue\n"
        "CLM-1007: approved, $99.00 paid\n"
    )


def test_a_named_claim_is_tried_at_most_twice(monkeypatch):
    tries = {
        "CLM-1007": [
            ("CLM-1007: failed (…), back in the queue", "waiting"),
            ("CLM-1007: failed (…), back in the queue", "waiting"),
        ]
    }
    done = worked(monkeypatch, tries)
    cli.main(["CLM-1007"])
    assert done == ["CLM-1007", "CLM-1007"]


def test_a_named_claim_and_a_cap_dont_go_together(monkeypatch):
    queued(monkeypatch)
    with pytest.raises(SystemExit):
        cli.main(["CLM-1007", "--cap", "5"])


def model_for_a_run(monkeypatch, env_file):
    """Run the queue from the command line with this `.env`; return its model."""
    monkeypatch.setattr(os, "environ", os.environ.copy())
    cli.ENV_FILE.write_text(env_file, encoding="utf-8")
    names = []

    def run_queue(cap, announce):
        names.append(model.model().model_name)
        run = QueueRun(run_id=1, cap=cap, announce=announce)
        return run, Run.model_construct(summary="Done.")

    monkeypatch.setattr(queue_agent, "run_queue", run_queue)
    monkeypatch.setattr(api, "list_claims", list)
    cli.main([])
    return names[0]


def test_settings_come_from_env(monkeypatch):
    monkeypatch.delenv("MODEL_NAME", raising=False)
    env_file = "MODEL_NAME=deepseek/deepseek-v4-pro\nOPENROUTER_API_KEY=test-key\n"
    assert model_for_a_run(monkeypatch, env_file) == "deepseek/deepseek-v4-pro"


def test_a_model_named_in_the_terminal_wins_over_env(monkeypatch):
    monkeypatch.setenv("MODEL_NAME", "openrouter/free")
    env_file = "MODEL_NAME=deepseek/deepseek-v4-pro\nOPENROUTER_API_KEY=test-key\n"
    assert model_for_a_run(monkeypatch, env_file) == "openrouter/free"
