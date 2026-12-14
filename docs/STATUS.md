# Status

The claims pilot is built, from `docs/PLAN.md`: all six phases are done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` (claims, policies, customers, plans, add-ons and handlers; never `data/evals/` or `data/security/`). Every operation has an `operation_id`, a one-line docstring and no optional inputs, and a test checks it.
  - Reads: `list_claims`, `get_claim`, `get_policy`, `get_claim_history` (the customer's name and earlier claims, without contact details), `get_policy_wording`, `get_instructions` and `list_handlers`.
  - The claim workflow: `start_claim`, `record_step`, `list_steps`, `record_decision`, `pay_claim` and `sign_off_claim`. A claim is `waiting`, `in_progress`, `waiting_for_sign_off` or `decided`.
  - The rules, enforced in code: a payout over $1,000.00 (`payout_approval_limit` in `data/company.json`) is paid only when a handler signs off, and the backend refuses the agent's payment until then. A payment must match the approved payout. A decision's payout can't be more than the amount claimed or the benefit's maximum on the plan (for cancellation and interruption, the trip cost when that's lower).
- `agent/`: the UnderCover Agent on LangChain's `create_agent`. `run(claim_id, thread_id)` starts the claim, takes its instructions from `GET /api/instructions` (the file `backend/instructions.md`), and works the claim with six tools, each a call to the API: `get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `record_decision` and `pay_claim`. The runner records every tool call, tool result and message as a step. When the agent stops, the runner reads the claim back, and if it's still in progress it records a "Needs attention" step: an approval that wasn't paid, or no decision.
- `dashboard/`: React, Vite and React Router, in the UnderCover brand with light and dark modes.
  - The queue at `/` lists every claim with its status, decision, payout and payment ("Paid", "Waiting for sign-off" or "Not paid"). The counts by status and by decision double as filters, kept in the URL (such as `/?decision=refer`), and referrals are highlighted.
  - A claim's page at `/claims/<claim id>` shows the claim in full, the agent's decision with its reasons, the payment, the policy, the customer's earlier claims, and the agent's steps as it works. On a claim waiting for sign-off, a handler picks their name and clicks "Sign off and pay".
  - The instructions page at `/instructions` shows the agent's instructions, read only.
  - The queue, the claim and its steps refresh every 2 seconds.
- `e2e/`: Playwright tests of the queue, the claim page, the referral filter, live steps, sign-off and the instructions page. They start their own backend on port 8001, on a fresh database in `e2e/.data/`, and their own dashboard on port 5174, so they never touch the dev queue. Each test that changes a claim uses its own claim, and no test counts claims by status or decision.

## Run it

- `npm run dev` starts the backend on port 8000 and the dashboard on http://localhost:5173
- `uv run -m backend.seed` resets the database to the records in `data/`. The backend also seeds itself on first start. The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`.
- `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim. Each prints one line per claim, then a "Needs attention" list of any claim the agent left unfinished. These call the model in `MODEL_NAME`, or `openai/gpt-6-luna` by default, through OpenRouter.
- `npm run check` runs every check

## The first run of the whole queue

On December 14, 2026, `openai/gpt-6-luna` worked all 25 claims in 2 minutes 12 seconds: 14 approved, 4 declined and 7 referred. The 11 approvals of $1,000 or less were paid, $4,600.00 in all, and the 3 approvals over $1,000 waited for sign-off (CLM-1003, CLM-1008 and CLM-1011; CLM-1011 was then signed off in the dashboard). No claim needed attention, and every reason was two sentences with a policy section. The agent tried to pay one claim over the limit, CLM-1008, and the backend refused. The decisions haven't been scored against the handlers' decisions in `data/evals/`.

## Known limits

- The claim history comes from the customer's earlier claims in `data/customers.json` and leaves out their other claims in the queue: when the agent works CLM-1006, it doesn't see CLM-1005, the same customer's claim. The rule on repeat claims is in the claims manual, which the pilot leaves out.
- The payout bounds catch impossible payouts, not wrong ones: a payout under the amount claimed and the benefit's maximum can still be worked out wrongly.
- A referral needs a handler, but nothing assigns it to one; the "Referred" filter is how the team finds them.
- A handler can't refuse a sign-off or change the agent's decision. This waits on the head of claims operations (see `docs/PLAN.md`).
- A claim whose run fails stays in progress; `uv run -m agent <claim id>` runs it again.
