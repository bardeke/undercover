"""Recording the claim agent's steps on its claim, as middleware around each call."""

import json
from collections.abc import Callable
from typing import Any, cast

from langchain.agents.middleware import AgentMiddleware, AgentState, ToolCallRequest
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.runtime import Runtime
from langgraph.types import Command

from agent import api
from agent.context import ClaimTry
from agent.records import DocumentId, Section, StepKind

DOCUMENT_NAMES = {
    DocumentId.POLICY_WORDING: "Policy wording",
    DocumentId.CLAIMS_MANUAL: "Claims manual",
}


def reply_steps(message: AIMessage) -> list[tuple[StepKind, str]]:
    """Describe a reply from the model: its text, then each tool it calls."""
    found = [(StepKind.MESSAGE, str(message.text))] if message.text else []
    for call in message.tool_calls:
        args = ", ".join(f"{k}={json.dumps(v)}" for k, v in call["args"].items())
        found.append((StepKind.TOOL_CALL, f"{call['name']}({args})"))
    return found


def result_step(message: ToolMessage) -> tuple[StepKind, str]:
    """Describe a tool's result, or name the section the agent read."""
    if message.name == "get_section" and message.status == "success":
        section = Section.model_validate_json(message.text)
        document = DOCUMENT_NAMES[section.document_id]
        return StepKind.READ, f"{document}, section {section.number}: {section.title}"
    return StepKind.TOOL_RESULT, f"{message.name}: {message.text}"


class RecordSteps(AgentMiddleware[AgentState[Any], ClaimTry, Any]):
    """Record each reply from the model and each tool's result on the claim."""

    def after_model(
        self, state: AgentState[Any], runtime: Runtime[ClaimTry]
    ) -> dict[str, Any] | None:
        reply = state["messages"][-1]
        if isinstance(reply, AIMessage):
            for kind, text in reply_steps(reply):
                record(runtime.context, kind, text)
        return None

    def wrap_tool_call(
        self,
        request: ToolCallRequest,
        handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]],
    ) -> ToolMessage | Command[Any]:
        result = handler(request)
        if isinstance(result, ToolMessage):
            claim_try = cast(ClaimTry, request.runtime.context)
            record(claim_try, *result_step(result))
        return result


def record(claim_try: ClaimTry, kind: StepKind, text: str) -> None:
    """Record one step on the claim being tried."""
    api.record_step(claim_try.claim_id, claim_try.thread_id, kind, text)
