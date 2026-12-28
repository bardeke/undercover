"""The agent's instructions, kept in git beside the backend and served read only."""

from pathlib import Path

from fastapi import APIRouter

from backend.models import Text

router = APIRouter()

INSTRUCTIONS = Path(__file__).parent / "instructions.md"


@router.get("/instructions", operation_id="get_instructions")
def get_instructions() -> Text:
    """Get the agent's instructions, in Markdown."""
    return Text(markdown=INSTRUCTIONS.read_text(encoding="utf-8"))
