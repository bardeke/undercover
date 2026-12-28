"""The queue agent: one run that plans the queue and hands each claim to a helper."""

from collections.abc import Callable
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware
from langchain_core.language_models import BaseChatModel
from langgraph.graph.state import CompiledStateGraph

from agent import api
from agent.api import Status
from agent.context import QueueRun
from agent.missed_claims import CheckForMissedClaims
from agent.model import model
from agent.queue_tools import QUEUE_TOOLS
from agent.recovery import recovery

CALLS_PER_RUN = 10
CALLS_PER_CLAIM = 4
NO_SUMMARY = "The queue agent finished without a summary."


def request(cap: int | None) -> str:
    """Tell the queue agent what this run can work."""
    if cap is None:
        return "Work the queue. This run can work every waiting claim."
    return f"Work the queue. This run can work up to {cap} claims."


def call_limit(cap: int | None) -> int:
    """Return how many model calls the queue agent gets: enough to work, not to loop."""
    claims = cap or sum(c["status"] == Status.WAITING for c in api.list_claims())
    return CALLS_PER_RUN + CALLS_PER_CLAIM * claims


def build(llm: BaseChatModel, limit: int) -> CompiledStateGraph[Any, Any, Any, Any]:
    """Build the queue agent, with its tools, instructions and middleware."""
    middleware: list[AgentMiddleware[Any, Any, Any]] = [
        *recovery(),
        CheckForMissedClaims(),
        ModelCallLimitMiddleware(run_limit=limit, exit_behavior="end"),
    ]
    return create_agent(
        llm,
        tools=QUEUE_TOOLS,
        system_prompt=api.get_instructions()["queue"],
        middleware=middleware,
        context_schema=QueueRun,
    )


def drive(run: QueueRun, llm: BaseChatModel | None) -> str:
    """Let the queue agent work the run until it finishes, and return its summary."""
    agent = build(llm or model(), call_limit(run.cap))
    state = agent.invoke(
        {"messages": [{"role": "user", "content": request(run.cap)}]}, context=run
    )
    return str(state["messages"][-1].text) or NO_SUMMARY


def run_queue(
    cap: int | None,
    announce: Callable[[str], None],
    llm: BaseChatModel | None = None,
    claim_model: Callable[[str], BaseChatModel] | None = None,
) -> tuple[QueueRun, dict[str, Any]]:
    """Start a run, let the queue agent work it, and finish it with its summary.

    If the queue agent fails after its retries, the run is finished with the reason.
    """
    started = api.start_run(cap)
    run = QueueRun(
        run_id=started["run_id"], cap=cap, announce=announce, claim_model=claim_model
    )
    try:
        summary = drive(run, llm)
    except Exception as error:
        api.finish_run(run.run_id, f"The run stopped: {type(error).__name__}: {error}")
        raise
    return run, api.finish_run(run.run_id, summary)
