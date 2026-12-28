"""The check for missed claims: middleware that sends the queue agent back to them."""

from typing import Any, NotRequired

from langchain.agents.middleware import AgentMiddleware, AgentState, hook_config
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.runtime import Runtime

from agent import api
from agent.api import Status
from agent.context import QueueRun

REMINDER_LIMIT = 2


class MissedClaimsState(AgentState[Any]):
    reminders: NotRequired[int]


def missed(run: QueueRun) -> list[str]:
    """Return the waiting claims the run could still work, in queue order.

    That's a claim it took that went back in the queue, or any waiting claim while
    the cap leaves room.
    """
    room = run.room()
    return [
        claim["claim_id"]
        for claim in api.list_claims()
        if claim["status"] == Status.WAITING
        and (claim["claim_id"] in run.taken or room is None or room > 0)
    ]


def reminder(claim_ids: list[str]) -> str:
    """Ask the queue agent to work the claims it missed before it finishes."""
    return (
        "Before you finish: these claims are waiting, and this run can still work"
        f" them: {', '.join(claim_ids)}. Work them, then finish."
    )


class CheckForMissedClaims(AgentMiddleware[MissedClaimsState, QueueRun, Any]):
    """When the queue agent is about to finish, send it back to any claim it missed.

    It reminds the agent at most twice, so a run always ends.
    """

    state_schema = MissedClaimsState

    @hook_config(can_jump_to=["model"])
    def after_model(
        self, state: MissedClaimsState, runtime: Runtime[QueueRun]
    ) -> dict[str, Any] | None:
        reply = state["messages"][-1]
        reminders = state.get("reminders", 0)
        if not isinstance(reply, AIMessage) or reply.tool_calls:
            return None
        if reminders >= REMINDER_LIMIT:
            return None
        claim_ids = missed(runtime.context)
        if not claim_ids:
            return None
        return {
            "messages": [HumanMessage(reminder(claim_ids))],
            "reminders": reminders + 1,
            "jump_to": "model",
        }
