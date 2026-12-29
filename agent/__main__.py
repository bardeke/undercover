"""Work the queue: `uv run -m agent`, with `--cap 5`, or name a claim: `CLM-1001`."""

import argparse
import sys
from pathlib import Path

from dotenv import load_dotenv

from agent import api, claim_agent, queue_agent, report
from agent.records import Status

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def announce(line: str) -> None:
    """Print a line as soon as it's known."""
    print(line, flush=True)


def work_one(claim_id: str) -> None:
    """Work one claim, and once more if it goes back in the queue."""
    announce(claim_agent.work(claim_id))
    if api.get_claim(claim_id).status == Status.WAITING:
        announce(claim_agent.work(claim_id))


def work_queue(cap: int | None) -> None:
    """Run the queue agent, then print its summary and a count of the claims."""
    run, finished = queue_agent.run_queue(cap, announce)
    announce(f"\nSummary:\n{finished.summary}\n")
    announce(report.tally(api.list_claims(), run.taken))


def main(argv: list[str]) -> None:
    """Work one named claim, or run the queue agent, capped or not.

    Settings in `.env` fill in what the terminal doesn't set; the terminal wins.
    """
    load_dotenv(ENV_FILE)
    parser = argparse.ArgumentParser(prog="uv run -m agent")
    parser.add_argument("claim_id", nargs="?", help="work only this claim")
    parser.add_argument("--cap", type=int, help="work at most this many claims")
    args = parser.parse_args(argv)
    if args.claim_id and args.cap:
        parser.error("name a claim or give a cap, not both")
    if args.claim_id:
        work_one(args.claim_id)
    else:
        work_queue(args.cap)


if __name__ == "__main__":
    main(sys.argv[1:])
