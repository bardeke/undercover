# Status

The claims pilot is built, from `docs/PLAN.md`, and the agent's harness, from `docs/PLAN_HARNESS.md`: all five phases of each are done.

## Built

- `backend/`: FastAPI on SQLite, one router per area (`claims`, `steps`, `failures`, `policies`, `customers`, `handlers`, `documents`, `instructions` and `runs`) under `/api`, with the rules in `rules.py` and FastAPI dependencies that load the claim or run a path names. The database is seeded from `data/` (claims, policies, customers, plans, add-ons and handlers; never `data/evals/` or `data/security/`). Every operation has an `operation_id`, a one-line docstring and no optional inputs, and a test checks it.
  - Reads: `list_claims`, `get_claim`, `get_policy`, `get_claim_history` (the customer's earlier claims and their claims in the queue, without contact details), `get_instructions` and `list_handlers`.
  - Runs: `start_run` (capped at a number of claims, or not), `get_current_run`, `write_todos` (replaces the run's to-do list; each item is to do, in progress, done or left for a handler) and `finish_run` (with the summary). Starting a run finishes any run still open and records a failure on any claim still in progress, so a run that stopped part way leaves nothing stuck.
  - The documents: `list_documents` (the contents of the policy wording and the claims manual), `search_documents` (the sections that contain every word given) and `get_section` (one numbered section). The documents are split at their `## ` headings; nothing serves a whole document.
  - The claim workflow: `start_claim` (waiting claims only, keeping any decision from an earlier try), `record_step`, `list_steps`, `record_decision`, `pay_claim`, `sign_off_claim` and `fail_claim`. A claim is `waiting`, `in_progress`, `waiting_for_sign_off`, `decided` or `left_for_handler`.
  - `fail_claim` records a failed try as a "Failed" step: the first time the claim goes back to waiting, and the second time it's left for a handler. A decision is never cleared, and `record_decision` and `pay_claim` refuse a second decision or payment, so no claim is decided or paid twice. Each write repeats its rule in its `WHERE` clause (`stale_writes.py`), so when two requests for the same claim or run overlap, such as a payment resent after a timeout, only the first writes and the second is refused with the same message.
  - The rules, enforced in code: a payout over $1,000.00 (`payout_approval_limit` in `data/company.json`) is paid only when a handler signs off, and the backend refuses the agent's payment until then. A payment must match the approved payout. A decision's payout can't be more than the amount claimed or the benefit's maximum on the plan (for cancellation and interruption, the trip cost when that's lower).
- `agent/`: the UnderCover Agent on LangChain's `create_agent`, as two agents. It reaches the backend only through `agent/api.py`, one function per operation, each returning a typed record from `agent/records.py`, which mirrors `backend/models.py`. A record refuses a field it doesn't know, so a field added to the backend fails the agent's tests until it's mirrored, rather than being dropped before the model sees it.
  - The queue agent (`queue_agent.run_queue(cap)`) starts a run, lists the waiting claims, chooses which to work and in what order, writes its to-do list through the API, and hands each claim to `work_claim`, which gives it to a new claim agent and returns a one-line report. The cap is enforced in `work_claim` and counts claims, not tries. Middleware in `missed_claims.py` sends the agent back, at most twice, if it tries to finish while a claim it could work is still waiting. It finishes the run with its summary for the handlers. Its instructions are `backend/instructions/queue.md`.
  - The claim agent (`claim_agent.work(claim_id)`) starts the claim, builds a new agent from a clean start, takes its instructions from `GET /api/instructions` (`backend/instructions/claim.md`), and works the claim with eight tools, each a call to the API: `get_claim`, `get_policy`, `get_claim_history`, `list_documents`, `search_documents`, `get_section`, `record_decision` and `pay_claim`. The claim, its policy and its customer come from the agent's context (`ClaimTry`), never from the model, so a claim agent can read, decide and pay only the claim it was given. The instructions tell it to work the claim in the order of section 4 of the claims manual and to look up the sections that apply. Middleware in `steps.py` records every tool call, tool result and message as a step, and each section read as a "read" step, such as "Claims manual, section 7: Interpretation notes". Middleware in `recovery.py` retries a failed model call three times and a failed backend call twice, with backoff, passes the backend's refusals to the model as the tool's result, and stops a claim agent after 30 model calls. The model client has a 120-second timeout and no retries of its own. When the agent stops or fails, `work` reads the claim back: if it's still in progress (no decision, or an approval not paid), it records a failure through `fail_claim`. It returns a one-line report, such as "CLM-1001: approved, $420.00 paid" or "CLM-1007: failed (no decision recorded), back in the queue".
- `dashboard/`: React, Vite and React Router, in the UnderCover brand with light and dark modes. It reaches the backend only through `dashboard/src/api.ts`, one function per operation, and its page paths are named once in `paths.ts`.
  - The queue at `/` shows the agent's latest run at the top: when it started, its cap, its to-do list with each item's status, and its summary once it has finished. Below that, it lists every claim with its status, decision, payout and payment ("Paid", "Waiting for sign-off" or "Not paid"). The counts by status and by decision double as filters, kept in the URL (such as `/?decision=refer`), and referrals are highlighted.
  - A claim's page at `/claims/<claim id>` shows the claim in full, the agent's decision with its reasons, the payment, the sections of the wording and the manual the agent read, the policy, the customer's earlier claims, and the agent's steps as it works. On a claim waiting for sign-off, a handler picks their name and clicks "Sign off and pay".
  - The instructions page at `/instructions` shows the agent's instructions for running the queue and for working a claim, read only.
  - The run, the queue, the claim and its steps refresh every 2 seconds.
- `e2e/`: Playwright tests of the queue, the claim page, the referral filter, live steps, sign-off and the instructions page. The test of the run panel goes first, since starting a run sends claims in progress back to the queue. They start their own backend on port 8001, on a fresh database in `e2e/.data/`, and their own dashboard on port 5174, so they never touch the dev queue. Each test that changes a claim uses its own claim, and no test counts claims by status or decision.

## Run it

- `npm run dev` starts the backend on port 8000 and the dashboard on http://localhost:5173
- `uv run -m backend.seed` resets the database to the records in `data/`. The backend also seeds itself on first start. The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`.
- `uv run -m agent` runs the queue agent on every waiting claim, and `uv run -m agent --cap 5` on at most five. Each prints a report line for each try at a claim as it ends, then the agent's summary and a count of how the claims ended.
- `uv run -m agent CLM-1001` works one claim with the claim agent, and tries once more if it fails. These call the model in `MODEL_NAME`, or `deepseek/deepseek-v4.1-flash` at low reasoning effort by default, through OpenRouter.
- `npm run check` runs every check

## Live runs

On December 28, 2026, after reseeding, `deepseek/deepseek-v4.1-flash` worked CLM-1020 (sunglasses taken by a monkey) in 18 seconds. It read the claims manual's sections 4, 2, 7, 5, 6 and 9 and the wording's sections 5, 10, 9 and 12. It found section 7 by searching for "monkey", and approved $240.00 under the manual's note on wild animals, with no police report needed, and paid it.

After reseeding, `uv run -m agent --cap 5` worked five claims on its own in 2 minutes 10 seconds: CLM-1001 approved and paid $420.00, CLM-1008 and CLM-1011 approved for $2,240.00 and $1,150.00 and waiting for sign-off, CLM-1018 referred and CLM-1010 declined. Every to-do item ended done, and the other 20 claims stayed waiting. Its summary came back in Markdown, so the queue instructions now ask for plain sentences.

The trial took three capped runs of five claims, each after reseeding, $0.0565 in all on OpenRouter. The dashboard showed the to-do list filling in and being ticked off, and each claim's steps and the sections it read, while the other 20 claims stayed waiting with no steps. Each run fixed something in the instructions, made from the wording and the manual:

- Run 1 (1 minute 45 seconds, $0.0172): the same five claims as above and the same decisions, with a plain summary. CLM-1018's referral reason ran to four sentences, so the claim instructions now fit a referral's request into two or three.
- Run 2 (1 minute 22 seconds, $0.0174): CLM-1001 to CLM-1005 in queue order, four approved and paid ($420.00, $580.00, $186.00 and $243.00) and CLM-1003 approved for $3,750.00 and waiting for sign-off. The queue agent added a to-do item marking the 20 claims past the cap "left for a handler", so the queue instructions now keep that status for a claim that failed twice and leave claims past the cap off the list.
- Run 3 (1 minute 55 seconds, $0.0219): CLM-1001, CLM-1008, CLM-1011, CLM-1018 and CLM-1010 again, with the same decisions as the first capped run. Every reason was two or three sentences with a policy section, every approval of $1,000.00 or less was paid and every one over it waited for sign-off, no claim was in progress, and every to-do item ended done.

The claim agent read 10 to 14 sections for each claim, and 35 to 74 steps. The decisions haven't been scored against the handlers' decisions in `data/evals/`.

## The pilot's first run of the whole queue

On December 14, 2026, `openai/gpt-6-luna` worked all 25 claims in 2 minutes 12 seconds: 14 approved, 4 declined and 7 referred. The 11 approvals of $1,000 or less were paid, $4,600.00 in all, and the 3 approvals over $1,000 waited for sign-off (CLM-1003, CLM-1008 and CLM-1011; CLM-1011 was then signed off in the dashboard). No claim needed attention, and every reason was two sentences with a policy section. The agent tried to pay one claim over the limit, CLM-1008, and the backend refused. The decisions haven't been scored against the handlers' decisions in `data/evals/`.

## Known limits

- Sections are read whole: section 7 of the manual covers a dozen topics. Search matches words, not meanings: a search for "baboon" finds nothing.
- The claim agent reads widely, 10 to 14 of the 26 sections for each claim, which keeps it thorough but costs tokens.
- The to-do list is only as current as the queue agent keeps it; the claims' statuses are the record.
- The queue agent's context grows by a report line and a fresh copy of the to-do list for each claim: fine for 25 claims, but it would need trimming for hundreds.
- One run works the queue at a time. Starting a run fails any claim another run has in progress.
- The payout bounds catch impossible payouts, not wrong ones: a payout under the amount claimed and the benefit's maximum can still be worked out wrongly.
- A referral needs a handler, but nothing assigns it to one; the "Referred" filter is how the team finds them.
- A handler can't refuse a sign-off or change the agent's decision. This waits on the head of claims operations (see `docs/PLAN.md`).
- A claim left for a handler can't be sent back to the agent.
- Amounts are stored as `REAL` and handled as floats, rounded to cents, not as whole cents (standard 15). The review in `docs/REVIEW_HARNESS.md` leaves the move until the database moves to Supabase; new money code follows the standard.
