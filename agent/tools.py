"""The claim agent's tools, each a call to one operation of the backend's API."""

from typing import Any, Literal

from langchain_core.tools import tool

from agent import api


@tool
def get_claim(claim_id: str) -> Any:
    """Get a claim: the customer's story, the items claimed and the documents."""
    return api.get_claim(claim_id)


@tool
def get_policy(policy_id: str) -> Any:
    """Get a policy: its plan and limits, its add-ons, the trip and the travelers."""
    return api.get_policy(policy_id)


@tool
def get_claim_history(customer_id: str) -> Any:
    """Get a customer's earlier claims and their claims in the queue."""
    return api.get_claim_history(customer_id)


@tool
def list_documents() -> Any:
    """List the policy wording and the claims manual, with their numbered sections."""
    return api.list_documents()


@tool
def search_documents(words: str) -> Any:
    """Find the sections of the wording and the manual that contain every word given."""
    return api.search_documents(words)


@tool
def get_section(
    document_id: Literal["policy_wording", "claims_manual"], number: int
) -> Any:
    """Read one numbered section of the policy wording or the claims manual."""
    return api.get_section(document_id, number)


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
    return api.record_decision(claim_id, decision, payout, reason, policy_section)


@tool
def pay_claim(claim_id: str, amount: float) -> Any:
    """Pay an approved claim the payout you approved."""
    return api.pay_claim(claim_id, amount)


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
