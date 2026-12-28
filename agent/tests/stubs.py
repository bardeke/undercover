"""A stub chat model and scripted replies, so that tests never call a model."""

import itertools

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

CALL_IDS = itertools.count()


class StubModel(BaseChatModel):
    """A chat model that gives scripted replies, or raises scripted errors."""

    replies: list
    prompts: list = []

    @property
    def _llm_type(self):
        return "stub"

    def bind_tools(self, tools, **kwargs):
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


def decide(claim_id, decision, payout):
    return call(
        "record_decision",
        claim_id=claim_id,
        decision=decision,
        payout=payout,
        reason="The reason.",
        policy_section="Section 3, Trip Delay",
    )


def say(text):
    return AIMessage(content=text)
