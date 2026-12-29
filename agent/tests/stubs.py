"""A stub chat model and scripted replies, so that tests never call a model."""

import itertools

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_core.utils.function_calling import convert_to_openai_tool

CALL_IDS = itertools.count()


class StubModel(BaseChatModel):
    """A chat model that gives scripted replies, or raises scripted errors.

    It keeps the prompts it was given, and the tools as a real model would see them.
    """

    replies: list
    prompts: list = []
    tools: list = []

    @property
    def _llm_type(self):
        return "stub"

    def bind_tools(self, tools, **kwargs):
        self.tools = [convert_to_openai_tool(each) for each in tools]
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.prompts.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return ChatResult(generations=[ChatGeneration(message=reply)])


def stub(*replies):
    return StubModel(replies=list(replies))


def call(name, **args):
    return AIMessage(
        content="",
        tool_calls=[{"name": name, "args": args, "id": f"call-{next(CALL_IDS)}"}],
    )


def decide(decision, payout):
    return call(
        "record_decision",
        decision=decision,
        payout=payout,
        reason="The reason.",
        policy_section="Section 3, Trip Delay",
    )


def say(text):
    return AIMessage(content=text)


def plan(*items):
    """The queue agent writing its whole to-do list: (text, status) pairs."""
    return call(
        "write_todos",
        todos=[{"text": text, "status": status} for text, status in items],
    )


def claim_models(scripts):
    """Give each try at a claim the next stub model scripted for that claim."""
    return lambda claim_id: scripts[claim_id].pop(0)
