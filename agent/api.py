"""The UnderCover backend's API, as the agent reaches it: one function per operation."""

from enum import StrEnum
from typing import Any

import httpx

BASE_URL = "http://localhost:8000/api"


class Status(StrEnum):
    """Where a claim stands, as the backend names it."""

    WAITING = "waiting"
    IN_PROGRESS = "in_progress"
    WAITING_FOR_SIGN_OFF = "waiting_for_sign_off"
    DECIDED = "decided"
    LEFT_FOR_HANDLER = "left_for_handler"


class StepKind(StrEnum):
    """The kinds of step the backend records on a claim."""

    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    MESSAGE = "message"
    READ = "read"


class Refused(Exception):
    """The backend refused a request, and says why."""


def client() -> httpx.Client:
    """Return a client for the backend."""
    return httpx.Client(base_url=BASE_URL, timeout=30)


def call(
    method: str,
    path: str,
    body: dict[str, Any] | None = None,
    params: dict[str, str] | None = None,
) -> Any:
    """Send one request and return its JSON; raise Refused when the backend says no."""
    with client() as backend:
        response = backend.request(method, path, json=body, params=params)
    if response.is_client_error:
        raise Refused(response.json()["detail"])
    response.raise_for_status()
    return response.json()


def list_claims() -> Any:
    return call("GET", "/claims")


def get_claim(claim_id: str) -> Any:
    return call("GET", f"/claims/{claim_id}")


def get_policy(policy_id: str) -> Any:
    return call("GET", f"/policies/{policy_id}")


def get_claim_history(customer_id: str) -> Any:
    return call("GET", f"/customers/{customer_id}/history")


def list_documents() -> Any:
    return call("GET", "/documents")


def search_documents(words: str) -> Any:
    return call("GET", "/documents/search", params={"words": words})


def get_section(document_id: str, number: int) -> Any:
    return call("GET", f"/documents/{document_id}/sections/{number}")


def get_instructions() -> Any:
    return call("GET", "/instructions")


def start_claim(claim_id: str) -> Any:
    return call("POST", f"/claims/{claim_id}/start")


def record_step(claim_id: str, thread_id: str, kind: StepKind, text: str) -> Any:
    return call(
        "POST",
        f"/claims/{claim_id}/steps",
        {"thread_id": thread_id, "kind": kind, "text": text},
    )


def record_decision(
    claim_id: str, decision: str, payout: float, reason: str, policy_section: str
) -> Any:
    return call(
        "POST",
        f"/claims/{claim_id}/decision",
        {
            "decision": decision,
            "payout": payout,
            "reason": reason,
            "policy_section": policy_section,
        },
    )


def pay_claim(claim_id: str, amount: float) -> Any:
    return call("POST", f"/claims/{claim_id}/payment", {"amount": amount})


def fail_claim(claim_id: str, thread_id: str, reason: str) -> Any:
    return call(
        "POST",
        f"/claims/{claim_id}/failure",
        {"thread_id": thread_id, "reason": reason},
    )


def start_run(cap: int | None) -> Any:
    return call("POST", "/runs", {"cap": cap})


def write_todos(run_id: int, todos: list[dict[str, str]]) -> Any:
    return call("PUT", f"/runs/{run_id}/todos", {"todos": todos})


def finish_run(run_id: int, summary: str) -> Any:
    return call("POST", f"/runs/{run_id}/finish", {"summary": summary})
