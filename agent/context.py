"""What the agents' tools and middleware need to know about the work in hand."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ClaimTry:
    """One try at one claim, and the thread its steps are recorded under."""

    claim_id: str
    thread_id: str
