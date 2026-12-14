# Status

The pilot is being built from `docs/PLAN.md`. Phase 1 of 6 is done.

## Built

- `backend/`: FastAPI on SQLite. The database is seeded from `data/` (claims, policies, customers, plans, add-ons and handlers; never `data/evals/` or `data/security/`). Read operations: `list_claims`, `get_claim`, `get_policy`, `get_claim_history` and `get_policy_wording`. A test checks that every operation has an `operation_id`, a one-line docstring and no optional inputs.
- `agent/`: still the skeleton, `run(claim_id, thread_id)` with one tool that calls the health route
- `dashboard/`: still the skeleton, one page that shows whether the backend is up
- `e2e/`: one test of that page

## Run it

- `npm run dev` starts the backend on port 8000 and the dashboard on http://localhost:5173
- `uv run -m backend.seed` resets the database to the records in `data/`. The backend also seeds itself on first start. The database is `backend/undercover.db`, or the path in `UNDERCOVER_DB`.
- `npm run check` runs every check
