"""Middleware that puts problems right: retrying failed calls, passing on refusals."""

from typing import Any

from langchain.agents.middleware import (
    AgentMiddleware,
    ModelRetryMiddleware,
    ToolCallRequest,
    ToolErrorMiddleware,
    ToolRetryMiddleware,
)

from agent.api import Refused

RETRY_DELAY = 1.0


def refusal(error: Exception, _: ToolCallRequest) -> str | None:
    """Pass a refusal from the backend to the model as the tool's result."""
    return f"Refused: {error}" if isinstance(error, Refused) else None


def recovery() -> list[AgentMiddleware[Any, Any, Any]]:
    """Retry a model call three times and a backend call twice, with backoff.

    A refusal is the backend's answer, not a fault, so it goes to the model at once.
    """
    return [
        ModelRetryMiddleware(
            max_retries=3, on_failure="error", initial_delay=RETRY_DELAY
        ),
        ToolRetryMiddleware(
            max_retries=2, on_failure="continue", initial_delay=RETRY_DELAY
        ),
        ToolErrorMiddleware(refusal),
    ]
