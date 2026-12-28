"""The agent's instructions, kept in git beside the backend and served read only."""

from pathlib import Path

from fastapi import APIRouter

from backend.models import Instructions

router = APIRouter()

FOLDER = Path(__file__).parent / "instructions"


def read(name: str) -> str:
    """Read one set of instructions, in Markdown."""
    return (FOLDER / name).read_text(encoding="utf-8")


@router.get("/instructions", operation_id="get_instructions")
def get_instructions() -> Instructions:
    """Get the agent's instructions for running the queue and for working a claim."""
    return Instructions(queue=read("queue.md"), claim=read("claim.md"))
