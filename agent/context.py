"""What the agents' tools and middleware need to know about the work in hand."""

from collections.abc import Callable
from dataclasses import dataclass, field

from langchain_core.language_models import BaseChatModel


@dataclass(frozen=True)
class ClaimTry:
    """One try at one claim, and the thread its steps are recorded under."""

    claim_id: str
    thread_id: str


@dataclass
class QueueRun:
    """One run of the queue: its cap, the claims it has taken, and where to report.

    `claim_model` gives the model for each try at a claim; None means the default.
    """

    run_id: int
    cap: int | None
    announce: Callable[[str], None]
    claim_model: Callable[[str], BaseChatModel] | None = None
    taken: set[str] = field(default_factory=set)

    def take(self, claim_id: str) -> bool:
        """Take a claim if the cap allows; a claim already taken can be tried again."""
        if claim_id not in self.taken and self.room() == 0:
            return False
        self.taken.add(claim_id)
        return True

    def room(self) -> int | None:
        """Return how many more claims the run can take, or None with no cap."""
        return None if self.cap is None else self.cap - len(self.taken)
