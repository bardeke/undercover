import importlib

cli = importlib.import_module("agent.__main__")


def claim(claim_id, status, decision=None, payout=0.0):
    return {
        "claim_id": claim_id,
        "status": status,
        "decision": None
        if decision is None
        else {"decision": decision, "payout": payout},
    }


def worked(monkeypatch, queue, results):
    done = []
    monkeypatch.setattr(cli, "api", lambda method, path: queue)

    def run(claim_id, thread_id):
        done.append(claim_id)
        return results.get(claim_id, claim(claim_id, "decided", "decline"))

    monkeypatch.setattr(cli, "run", run)
    return done


def test_works_every_waiting_claim_in_queue_order(monkeypatch, capsys):
    queue = [
        claim("CLM-1001", "waiting"),
        claim("CLM-1002", "decided", "refer"),
        claim("CLM-1003", "waiting"),
        claim("CLM-1004", "in_progress"),
    ]
    done = worked(monkeypatch, queue, {})
    cli.main([])
    assert done == ["CLM-1001", "CLM-1003"]
    assert capsys.readouterr().out == (
        "CLM-1001  decided               decline $0.00\n"
        "CLM-1003  decided               decline $0.00\n"
    )


def test_works_one_named_claim(monkeypatch):
    done = worked(monkeypatch, [], {})
    cli.main(["CLM-1007"])
    assert done == ["CLM-1007"]


def test_lists_the_claims_that_need_attention(monkeypatch, capsys):
    results = {
        "CLM-1001": claim("CLM-1001", "in_progress", "approve", 420),
        "CLM-1002": claim("CLM-1002", "in_progress"),
        "CLM-1003": claim("CLM-1003", "waiting_for_sign_off", "approve", 1500),
    }
    worked(monkeypatch, [], results)
    cli.main(["CLM-1001", "CLM-1002", "CLM-1003"])
    assert capsys.readouterr().out == (
        "CLM-1001  in_progress           approve $420.00\n"
        "CLM-1002  in_progress           no decision\n"
        "CLM-1003  waiting_for_sign_off  approve $1,500.00\n"
        "\n"
        "Needs attention:\n"
        "CLM-1001: approved for $420.00 but not paid\n"
        "CLM-1002: no decision recorded\n"
    )


def test_says_when_no_claims_are_waiting(monkeypatch, capsys):
    done = worked(monkeypatch, [claim("CLM-1001", "decided", "decline")], {})
    cli.main([])
    assert done == []
    assert capsys.readouterr().out == "No claims waiting.\n"
