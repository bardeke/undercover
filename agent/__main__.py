"""Work the claims queue: `uv run -m agent` for every waiting claim, or name one."""

import sys
import uuid
from typing import Any

from agent.main import api, money, run, unfinished


def line(claim: dict[str, Any]) -> str:
    """Describe where a claim stands in one line."""
    decision = claim["decision"]
    outcome = (
        "no decision"
        if decision is None
        else f"{decision['decision']} {money(decision['payout'])}"
    )
    return f"{claim['claim_id']}  {claim['status']:<20}  {outcome}"


def main(claim_ids: list[str]) -> None:
    """Work the named claims, or every waiting claim in queue order."""
    if not claim_ids:
        claims = api("GET", "/api/claims")
        claim_ids = [c["claim_id"] for c in claims if c["status"] == "waiting"]
    if not claim_ids:
        print("No claims waiting.")
        return
    attention = []
    for claim_id in claim_ids:
        claim = run(claim_id, str(uuid.uuid4()))
        print(line(claim), flush=True)
        reason = unfinished(claim)
        if reason:
            attention.append(f"{claim_id}: {reason}")
    if attention:
        print("\nNeeds attention:")
        print("\n".join(attention))


if __name__ == "__main__":
    main(sys.argv[1:])
