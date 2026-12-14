from fastapi.testclient import TestClient

from backend import db, seed
from backend.main import INSTRUCTIONS, app


def test_seed_counts(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("UNDERCOVER_DB", str(tmp_path / "undercover.db"))
    seed.main()
    assert capsys.readouterr().out == (
        "Seeded 25 claims, 50 policies, 49 customers and 3 handlers\n"
    )
    assert (tmp_path / "undercover.db").exists()


def test_seed_resets_the_database(client):
    connection = db.connect()
    with connection:
        connection.execute("UPDATE claims SET status = 'decided'")
    connection.close()
    seed.seed()
    assert client.get("/api/claims/CLM-1001").json()["status"] == "waiting"


def test_backend_seeds_on_first_start(tmp_path, monkeypatch):
    path = tmp_path / "new" / "undercover.db"
    monkeypatch.setenv("UNDERCOVER_DB", str(path))
    with TestClient(app) as client:
        assert len(client.get("/api/claims").json()) == 25
    assert path.exists()


def test_list_claims(client):
    claims = client.get("/api/claims").json()
    assert [claim["claim_id"] for claim in claims] == [
        f"CLM-{number}" for number in range(1001, 1026)
    ]
    assert {claim["status"] for claim in claims} == {"waiting"}
    assert claims[0] == {
        "claim_id": "CLM-1001",
        "customer_name": "Maya Patel",
        "claim_type": "trip_delay",
        "summary": "Flight home canceled by the airline, rebooked the next morning",
        "amount_claimed": 420.0,
        "submitted_on": "2026-06-24",
        "status": "waiting",
        "decision": None,
        "payment": None,
    }


def test_get_claim(client):
    claim = client.get("/api/claims/CLM-1001").json()
    assert claim["story"].startswith("My flight home from Rome")
    assert len(claim["items"]) == 3
    assert len(claim["documents"]) == 4
    assert claim["amount_claimed"] == 420.0
    assert claim["status"] == "waiting"
    assert claim["decision"] is None
    assert claim["sign_off"] is None
    assert claim["payment"] is None


def test_get_claim_not_found(client):
    response = client.get("/api/claims/CLM-9999")
    assert response.status_code == 404
    assert response.json() == {"detail": "There is no claim CLM-9999"}


def test_get_policy(client):
    policy = client.get("/api/policies/POL-2001").json()
    assert policy["plan"]["plan"] == "premium"
    assert policy["plan"]["trip_delay_max"] == 800.0
    assert policy["plan"]["trip_delay_waiting_hours"] == 6
    assert policy["plan"]["deductible"] == 50.0
    assert policy["trip"]["trip_cost"] == 3100.0
    assert policy["travelers"] == ["Maya Patel"]
    assert policy["add_ons"] == []


def test_get_policy_with_an_add_on(client):
    add_ons = client.get("/api/policies/POL-2009").json()["add_ons"]
    assert [add_on["add_on"] for add_on in add_ons] == ["electronics_plus"]
    assert add_ons[0]["electronics_per_item_limit"] == 1200.0


def test_get_policy_not_found(client):
    assert client.get("/api/policies/POL-9999").status_code == 404


def test_get_claim_history(client):
    history = client.get("/api/customers/CUS-3001/history").json()
    assert history["name"] == "Maya Patel"
    assert [claim["claim_id"] for claim in history["previous_claims"]] == ["CLM-0412"]
    assert set(history) == {"customer_id", "name", "customer_since", "previous_claims"}


def test_get_claim_history_not_found(client):
    assert client.get("/api/customers/CUS-9999/history").status_code == 404


def test_get_policy_wording(client):
    wording = client.get("/api/policy-wording").json()["markdown"]
    assert wording.startswith("# UnderCover Travel Insurance: Policy Wording")


def test_get_instructions(client):
    instructions = client.get("/api/instructions").json()["markdown"]
    assert instructions == INSTRUCTIONS.read_text(encoding="utf-8")
    assert instructions.startswith("# The UnderCover Agent")
