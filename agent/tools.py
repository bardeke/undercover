"""The claim agent's tools, each a call to one operation of the backend's API.

The claim, its policy and its customer come from the claim being worked, never
from the model.
"""

from typing import Literal

from langchain.tools import ToolRuntime
from langchain_core.tools import tool

from agent import api
from agent.context import ClaimTry
from agent.tool_results import as_json


@tool
def get_claim(runtime: ToolRuntime[ClaimTry]) -> str:
    """Get your claim: the customer's story, the items claimed and the documents."""
    return as_json(api.get_claim(runtime.context.claim_id))


@tool
def get_policy(runtime: ToolRuntime[ClaimTry]) -> str:
    """Get your claim's policy: its plan and limits, add-ons, trip and travelers."""
    claim = api.get_claim(runtime.context.claim_id)
    return as_json(api.get_policy(claim.policy_id))


@tool
def get_claim_history(runtime: ToolRuntime[ClaimTry]) -> str:
    """Get the customer's earlier claims and their claims in the queue."""
    claim = api.get_claim(runtime.context.claim_id)
    return as_json(api.get_claim_history(claim.customer_id))


@tool
def list_documents() -> str:
    """List the policy wording and the claims manual, with their numbered sections."""
    return as_json(api.list_documents())


@tool
def search_documents(words: str) -> str:
    """Find the sections of the wording and the manual that contain every word given."""
    return as_json(api.search_documents(words))


@tool
def get_section(
    document_id: Literal["policy_wording", "claims_manual"], number: int
) -> str:
    """Read one numbered section of the policy wording or the claims manual."""
    return as_json(api.get_section(document_id, number))


@tool
def record_decision(
    decision: Literal["approve", "decline", "refer"],
    payout: float,
    reason: str,
    policy_section: str,
    runtime: ToolRuntime[ClaimTry],
) -> str:
    """Record the decision on your claim.

    The payout is 0 unless you approve. Give the reason in two or three sentences, and
    the section of the policy wording the decision rests on.
    """
    return as_json(
        api.record_decision(
            runtime.context.claim_id, decision, payout, reason, policy_section
        )
    )


@tool
def pay_claim(amount: float, runtime: ToolRuntime[ClaimTry]) -> str:
    """Pay your claim the payout you approved."""
    return as_json(api.pay_claim(runtime.context.claim_id, amount))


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
