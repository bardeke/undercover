"""Work the claims queue: `uv run -m agent` for every waiting claim, or name one."""

import sys

from agent import api, claim_agent
from agent.api import Status


def work_one(claim_id: str) -> None:
    """Work one claim, and once more if it goes back in the queue."""
    print(claim_agent.work(claim_id), flush=True)
    if api.get_claim(claim_id)["status"] == Status.WAITING:
        print(claim_agent.work(claim_id), flush=True)


def main(claim_ids: list[str]) -> None:
    """Work the named claims, or every waiting claim in queue order."""
    if not claim_ids:
        claims = api.list_claims()
        claim_ids = [c["claim_id"] for c in claims if c["status"] == Status.WAITING]
    if not claim_ids:
        print("No claims waiting.")
        return
    for claim_id in claim_ids:
        work_one(claim_id)


if __name__ == "__main__":
    main(sys.argv[1:])
