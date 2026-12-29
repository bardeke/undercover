"""The queue agent's tools: the waiting claims, the to-do list, handing over a claim."""

from threading import Lock
from typing import Literal

from langchain.tools import ToolRuntime
from langchain_core.tools import tool
from pydantic import BaseModel

from agent import api, claim_agent, report
from agent.context import QueueRun
from agent.records import Status
from agent.tool_results import as_json

SHOWN = {"claim_id", "claim_type", "summary", "amount_claimed", "submitted_on"}
# The agent can hand over several claims at once, and they run side by side.
TAKING = Lock()


class Todo(BaseModel):
    text: str
    status: Literal["to_do", "in_progress", "done", "left_for_handler"]


@tool
def list_waiting_claims() -> str:
    """List the claims waiting in the queue, with how many tries at each have failed."""
    return as_json(
        [
            {**claim.model_dump(include=SHOWN), "failed_tries": claim.failures}
            for claim in api.list_claims()
            if claim.status == Status.WAITING
        ]
    )


@tool
def write_todos(todos: list[Todo], runtime: ToolRuntime[QueueRun]) -> str:
    """Replace your to-do list for this run with the whole list, as it now stands."""
    api.write_todos(runtime.context.run_id, [todo.model_dump() for todo in todos])
    return "Saved."


@tool
def work_claim(claim_id: str, runtime: ToolRuntime[QueueRun]) -> str:
    """Hand one waiting claim to a new claim agent; return how it ended, in a line."""
    run = runtime.context
    waiting = api.get_claim(claim_id).status == Status.WAITING
    with TAKING:
        capped = waiting and not run.take(claim_id)
    if capped:
        line = report.capped(claim_id, run.cap)
    else:
        model = run.claim_model(claim_id) if run.claim_model else None
        line = claim_agent.work(claim_id, model)
    run.announce(line)
    return line


QUEUE_TOOLS = [list_waiting_claims, write_todos, work_claim]
