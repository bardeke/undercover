import importlib

from agent import api, claim_agent

cli = importlib.import_module("agent.__main__")


def worked(monkeypatch, queue, tries):
    """Stub the backend and the claim agent: each claim's tries end as scripted."""
    done = []
    statuses = {claim["claim_id"]: claim["status"] for claim in queue}

    def work(claim_id):
        done.append(claim_id)
        line, statuses[claim_id] = tries[claim_id].pop(0)
        return line

    monkeypatch.setattr(api, "list_claims", lambda: queue)
    monkeypatch.setattr(
        api, "get_claim", lambda claim_id: {"status": statuses[claim_id]}
    )
    monkeypatch.setattr(claim_agent, "work", work)
    return done


def test_works_every_waiting_claim_in_queue_order(monkeypatch, capsys):
    queue = [
        {"claim_id": "CLM-1001", "status": "waiting"},
        {"claim_id": "CLM-1002", "status": "decided"},
        {"claim_id": "CLM-1003", "status": "waiting"},
    ]
    tries = {
        "CLM-1001": [("CLM-1001: declined", "decided")],
        "CLM-1003": [("CLM-1003: referred", "decided")],
    }
    done = worked(monkeypatch, queue, tries)
    cli.main([])
    assert done == ["CLM-1001", "CLM-1003"]
    assert capsys.readouterr().out == "CLM-1001: declined\nCLM-1003: referred\n"


def test_a_named_claim_that_fails_is_tried_once_more(monkeypatch, capsys):
    tries = {
        "CLM-1007": [
            ("CLM-1007: failed (no decision recorded), back in the queue", "waiting"),
            ("CLM-1007: approved, $99.00 paid", "decided"),
        ]
    }
    done = worked(monkeypatch, [{"claim_id": "CLM-1007", "status": "waiting"}], tries)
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
    done = worked(monkeypatch, [{"claim_id": "CLM-1007", "status": "waiting"}], tries)
    cli.main(["CLM-1007"])
    assert done == ["CLM-1007", "CLM-1007"]


def test_says_when_no_claims_are_waiting(monkeypatch, capsys):
    done = worked(monkeypatch, [{"claim_id": "CLM-1001", "status": "decided"}], {})
    cli.main([])
    assert done == []
    assert capsys.readouterr().out == "No claims waiting.\n"
