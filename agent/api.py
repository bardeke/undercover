"""The UnderCover backend's API, as the agent reaches it: one function per operation.

Each function returns the backend's record, typed as `agent/records.py` mirrors it.
"""

import httpx
from pydantic import TypeAdapter

from agent.records import (
    Claim,
    ClaimHistory,
    ClaimSummary,
    Contents,
    Instructions,
    Policy,
    Run,
    Section,
    SectionTitle,
    Step,
    StepKind,
)

BASE_URL = "http://localhost:8000/api"


class Refused(Exception):
    """The backend refused a request, and says why."""


def client() -> httpx.Client:
    """Return a client for the backend."""
    return httpx.Client(base_url=BASE_URL, timeout=30)


def call[T](
    record: type[T],
    method: str,
    path: str,
    body: dict[str, object] | None = None,
    params: dict[str, str] | None = None,
) -> T:
    """Send one request and return its record; raise Refused if the backend says no."""
    with client() as backend:
        response = backend.request(method, path, json=body, params=params)
    if response.is_client_error:
        raise Refused(response.json()["detail"])
    response.raise_for_status()
    return TypeAdapter(record).validate_json(response.content)


def list_claims() -> list[ClaimSummary]:
    return call(list[ClaimSummary], "GET", "/claims")


def get_claim(claim_id: str) -> Claim:
    return call(Claim, "GET", f"/claims/{claim_id}")


def get_policy(policy_id: str) -> Policy:
    return call(Policy, "GET", f"/policies/{policy_id}")


def get_claim_history(customer_id: str) -> ClaimHistory:
    return call(ClaimHistory, "GET", f"/customers/{customer_id}/history")


def list_documents() -> list[Contents]:
    return call(list[Contents], "GET", "/documents")


def search_documents(words: str) -> list[SectionTitle]:
    return call(list[SectionTitle], "GET", "/documents/search", params={"words": words})


def get_section(document_id: str, number: int) -> Section:
    return call(Section, "GET", f"/documents/{document_id}/sections/{number}")


def get_instructions() -> Instructions:
    return call(Instructions, "GET", "/instructions")


def start_claim(claim_id: str) -> Claim:
    return call(Claim, "POST", f"/claims/{claim_id}/start")


def record_step(claim_id: str, thread_id: str, kind: StepKind, text: str) -> Step:
    return call(
        Step,
        "POST",
        f"/claims/{claim_id}/steps",
        {"thread_id": thread_id, "kind": kind, "text": text},
    )


def record_decision(
    claim_id: str, decision: str, payout: float, reason: str, policy_section: str
) -> Claim:
    return call(
        Claim,
        "POST",
        f"/claims/{claim_id}/decision",
        {
            "decision": decision,
            "payout": payout,
            "reason": reason,
            "policy_section": policy_section,
        },
    )


def pay_claim(claim_id: str, amount: float) -> Claim:
    return call(Claim, "POST", f"/claims/{claim_id}/payment", {"amount": amount})


def fail_claim(claim_id: str, thread_id: str, reason: str) -> Claim:
    return call(
        Claim,
        "POST",
        f"/claims/{claim_id}/failure",
        {"thread_id": thread_id, "reason": reason},
    )


def start_run(cap: int | None) -> Run:
    return call(Run, "POST", "/runs", {"cap": cap})


def write_todos(run_id: int, todos: list[dict[str, str]]) -> Run:
    return call(Run, "PUT", f"/runs/{run_id}/todos", {"todos": todos})


def finish_run(run_id: int, summary: str) -> Run:
    return call(Run, "POST", f"/runs/{run_id}/finish", {"summary": summary})
