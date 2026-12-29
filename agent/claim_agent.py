"""The claim agent: a new agent for each try at one claim, from a clean start."""

import uuid
from typing import Any

from langchain.agents import create_agent
from langchain.agents.middleware import AgentMiddleware, ModelCallLimitMiddleware
from langchain_core.language_models import BaseChatModel

from agent import api, report
from agent.api import Refused
from agent.context import ClaimTry
from agent.model import model
from agent.records import Status
from agent.recovery import recovery
from agent.steps import RecordSteps
from agent.tools import TOOLS

CALL_LIMIT = 30


def decide(claim_try: ClaimTry, llm: BaseChatModel | None) -> None:
    """Run a new claim agent on the claim; its middleware records each step."""
    middleware: list[AgentMiddleware[Any, Any, Any]] = [
        RecordSteps(),
        *recovery(),
        ModelCallLimitMiddleware(run_limit=CALL_LIMIT, exit_behavior="end"),
    ]
    agent = create_agent(
        llm or model(),
        tools=TOOLS,
        system_prompt=api.get_instructions().claim,
        middleware=middleware,
        context_schema=ClaimTry,
    )
    request = f"Work claim {claim_try.claim_id}."
    agent.invoke(
        {"messages": [{"role": "user", "content": request}]}, context=claim_try
    )


def settle(claim_try: ClaimTry, problem: str | None) -> str:
    """Record a failure if the try left the claim in progress; report how it ended."""
    claim = api.get_claim(claim_try.claim_id)
    if claim.status != Status.IN_PROGRESS:
        return report.line(claim, problem)
    reason = problem or report.unfinished(claim)
    failed = api.fail_claim(claim_try.claim_id, claim_try.thread_id, reason)
    return report.line(failed, reason)


def work(claim_id: str, llm: BaseChatModel | None = None) -> str:
    """Work one claim from a clean start, and report how it ended in one line.

    A try that fails, or leaves the claim in progress, is recorded as a failure,
    which sends the claim back to the queue or, the second time, to a handler.
    """
    try:
        api.start_claim(claim_id)
    except Refused as refusal:
        return report.not_started(claim_id, str(refusal))
    claim_try = ClaimTry(claim_id=claim_id, thread_id=str(uuid.uuid4()))
    try:
        decide(claim_try, llm)
    except Exception as error:  # one bad claim must never stop the run
        return settle(claim_try, f"{type(error).__name__}: {error}")
    return settle(claim_try, None)
