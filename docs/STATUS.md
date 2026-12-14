# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 to 3 of 6 are done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` (claims, policies, customers, plans, add-ons and handlers; never `data/evals/` or `data/security/`). Read operations: `list_claims`, `get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording` and `list_handlers`. The claim workflow: `start_claim`, `record_step`, `list_steps`, `record_decision`, `pay_claim` and `sign_off_claim`. The backend enforces the payment rule: a payout over $1,000.00 is paid only when a handler signs off, and a payment must match the approved payout. A decision's payout can't be more than the amount claimed or the benefit's maximum on the plan. A test checks that every operation has an `operation_id`, a one-line docstring and no optional inputs.
- `agent/`: the UnderCover Agent on LangChain's `create_agent`. `run(claim_id, thread_id)` starts the claim, takes its instructions from `GET /api/instructions` (the file `backend/instructions.md`), and works the claim with six tools, each a call to the API: `get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `record_decision` and `pay_claim`. The runner records every tool call, tool result and message as a step. When the agent stops, the runner reads the claim back, and if it's still in progress it records a "Needs attention" step: an approval that wasn't paid, or no decision.
- `dashboard/`: still the skeleton, one page that shows whether the backend is up
- `e2e/`: one test of that page

## Run it

- `npm run dev` starts the backend on port 8000 and the dashboard on http://localhost:5173
- `uv run -m backend.seed` resets the database to the records in `data/`. The backend also seeds itself on first start. The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`.
- `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim. Each prints one line per claim, then a "Needs attention" list of any claim the agent left unfinished. These call the model in `MODEL_NAME`, or `openai/gpt-6-luna` by default, through OpenRouter.
- `npm run check` runs every check
