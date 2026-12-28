"""The backend's operations, called through a test client: one function each."""


def health(client):
    return client.get("/api/health")


def list_claims(client):
    return client.get("/api/claims")


def get_claim(client, claim_id):
    return client.get(f"/api/claims/{claim_id}")


def get_policy(client, policy_id):
    return client.get(f"/api/policies/{policy_id}")


def get_claim_history(client, customer_id):
    return client.get(f"/api/customers/{customer_id}/history")


def list_handlers(client):
    return client.get("/api/handlers")


def get_instructions(client):
    return client.get("/api/instructions")


def list_documents(client):
    return client.get("/api/documents")


def search_documents(client, words):
    return client.get("/api/documents/search", params={"words": words})


def get_section(client, document_id, number):
    return client.get(f"/api/documents/{document_id}/sections/{number}")


def start_claim(client, claim_id):
    return client.post(f"/api/claims/{claim_id}/start")


def list_steps(client, claim_id):
    return client.get(f"/api/claims/{claim_id}/steps")


def record_step(client, claim_id, text="A step", kind="message", thread_id="t1"):
    return client.post(
        f"/api/claims/{claim_id}/steps",
        json={"thread_id": thread_id, "kind": kind, "text": text},
    )


def record_decision(client, claim_id, decision, payout, **fields):
    """Record a decision, with a stock reason and section unless `fields` give one."""
    return client.post(
        f"/api/claims/{claim_id}/decision",
        json={
            "decision": decision,
            "payout": payout,
            "reason": "The reason.",
            "policy_section": "5",
            **fields,
        },
    )


def pay_claim(client, claim_id, amount):
    return client.post(f"/api/claims/{claim_id}/payment", json={"amount": amount})


def sign_off_claim(client, claim_id, handler_id):
    return client.post(
        f"/api/claims/{claim_id}/sign-off", json={"handler_id": handler_id}
    )


def fail_claim(client, claim_id, reason="no decision recorded", thread_id="t1"):
    return client.post(
        f"/api/claims/{claim_id}/failure",
        json={"thread_id": thread_id, "reason": reason},
    )


def start_run(client, cap):
    return client.post("/api/runs", json={"cap": cap})


def get_current_run(client):
    return client.get("/api/runs/current")


def write_todos(client, run_id, todos):
    return client.put(f"/api/runs/{run_id}/todos", json={"todos": todos})


def finish_run(client, run_id, summary="Five claims worked."):
    return client.post(f"/api/runs/{run_id}/finish", json={"summary": summary})
