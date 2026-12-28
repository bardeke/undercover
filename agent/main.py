"""The UnderCover Agent, which works one claim through the backend's API."""

import json
import os
from collections.abc import Iterator
from typing import Any, Literal
from urllib.parse import urlencode

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
DOCUMENT_NAMES = {"policy_wording": "Policy wording", "claims_manual": "Claims manual"}


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def send(method: str, path: str, body: dict[str, Any] | None = None) -> httpx.Response:
    """Send one request to the backend."""
    with backend() as client:
        return client.request(method, path, json=body)


def api(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    """Call the backend and return its JSON, raising on any error."""
    response = send(method, path, body)
    response.raise_for_status()
    return response.json()


def ask(method: str, path: str, body: dict[str, Any] | None = None) -> Any:
    """Call the backend for a tool, passing a refusal back for the agent to read."""
    response = send(method, path, body)
    if response.is_client_error:
        return {"refused": response.json()["detail"]}
    response.raise_for_status()
    return response.json()


@tool
def get_claim(claim_id: str) -> Any:
    """Get a claim: the customer's story, the items claimed and the documents."""
    return ask("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> Any:
    """Get a policy: its plan and limits, its add-ons, the trip and the travelers."""
    return ask("GET", f"/api/policies/{policy_id}")


@tool
def get_claim_history(customer_id: str) -> Any:
    """Get a customer's earlier claims and their claims in the queue."""
    return ask("GET", f"/api/customers/{customer_id}/history")


@tool
def list_documents() -> Any:
    """List the policy wording and the claims manual, with their numbered sections."""
    return ask("GET", "/api/documents")


@tool
def search_documents(words: str) -> Any:
    """Find the sections of the wording and the manual that contain every word given."""
    return ask("GET", f"/api/documents/search?{urlencode({'words': words})}")


@tool
def get_section(
    document_id: Literal["policy_wording", "claims_manual"], number: int
) -> Any:
    """Read one numbered section of the policy wording or the claims manual."""
    return ask("GET", f"/api/documents/{document_id}/sections/{number}")


@tool
def record_decision(
    claim_id: str,
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reason: str,
    policy_section: str,
) -> Any:
    """Record the decision on a claim.

    The payout is 0 unless you approve. Give the reason in two or three sentences, and
    the section of the policy wording the decision rests on.
    """
    return ask(
        "POST",
        f"/api/claims/{claim_id}/decision",
        {
            "decision": decision,
            "payout": payout,
            "reason": reason,
            "policy_section": policy_section,
        },
    )


@tool
def pay_claim(claim_id: str, amount: float) -> Any:
    """Pay an approved claim the payout you approved."""
    return ask("POST", f"/api/claims/{claim_id}/payment", {"amount": amount})


TOOLS = [
    get_claim,
    get_policy,
    get_claim_history,
    list_documents,
    search_documents,
    get_section,
    record_decision,
    pay_claim,
]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or DeepSeek V4.1 Flash by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
    )


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def result(message: ToolMessage) -> tuple[str, str]:
    """Describe a tool's result as a step, or name the section the agent read."""
    if message.name == "get_section":
        section = json.loads(message.text)
        if "markdown" in section:
            document = DOCUMENT_NAMES[section["document_id"]]
            return (
                "read",
                f"{document}, section {section['number']}: {section['title']}",
            )
    return "tool_result", f"{message.name}: {message.text}"


def steps(message: AnyMessage) -> list[tuple[str, str]]:
    """Describe one message of the agent's run as steps for the dashboard."""
    if isinstance(message, ToolMessage):
        return [result(message)]
    found: list[tuple[str, str]] = (
        [("message", str(message.text))] if message.text else []
    )
    if isinstance(message, AIMessage):
        for call in message.tool_calls:
            args = ", ".join(f"{k}={json.dumps(v)}" for k, v in call["args"].items())
            found.append(("tool_call", f"{call['name']}({args})"))
    return found


def messages(updates: Iterator[Any]) -> Iterator[AnyMessage]:
    """Yield each new message from the agent's stream of updates."""
    for update in updates:
        for state in update.values():
            yield from (state or {}).get("messages", [])


def record(claim_id: str, thread_id: str, kind: str, text: str) -> None:
    """Record one step of the agent's work on a claim."""
    api(
        "POST",
        f"/api/claims/{claim_id}/steps",
        {"thread_id": thread_id, "kind": kind, "text": text},
    )


def unfinished(claim: dict[str, Any]) -> str | None:
    """Say why a claim the agent has stopped on is unfinished, or return None."""
    if claim["status"] != "in_progress":
        return None
    if claim["decision"] is None:
        return "no decision recorded"
    return f"approved for {money(claim['decision']['payout'])} but not paid"


def run(
    claim_id: str, thread_id: str, llm: BaseChatModel | None = None
) -> dict[str, Any]:
    """Work one claim, recording each step; return the claim as the agent left it."""
    api("POST", f"/api/claims/{claim_id}/start")
    instructions = api("GET", "/api/instructions")["markdown"]
    agent = create_agent(llm or model(), tools=TOOLS, system_prompt=instructions)
    updates = agent.stream(
        {"messages": [{"role": "user", "content": f"Work claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    )
    for message in messages(updates):
        for kind, text in steps(message):
            record(claim_id, thread_id, kind, text)
    claim = api("GET", f"/api/claims/{claim_id}")
    reason = unfinished(claim)
    if reason:
        record(claim_id, thread_id, "needs_attention", f"Needs attention: {reason}.")
    return claim
