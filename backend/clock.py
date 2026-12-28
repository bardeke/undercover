"""The time, as the backend records it."""

from datetime import UTC, datetime


def now() -> str:
    """Return the time now in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")
