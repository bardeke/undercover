# Review of the harness build: fixes

A review of the code built from `docs/PLAN_HARNESS.md`, against `docs/CODE_STANDARDS.md`, on 2026-12-29. At review time `npm run check` was green: 105 Python tests at 99% coverage, 44 vitest tests, 11 end-to-end tests.

The code meets the written standards closely. The fixes below cover what the standards don't catch. Work them in the order given, following `docs/PROCESS.md`: tests with each change, stub models only, `npm run check` green, one commit per fix, and `docs/STATUS.md` kept up to date. Never lower a threshold or turn off a rule to get a green run.

## Must fix

### 1. The claim agent's tools take the claim id from the code, not the model

**Problem.** In `agent/tools.py`, `get_claim`, `record_decision` and `pay_claim` take `claim_id` as an input the model fills in. The backend accepts a decision or payment on any claim that's in progress, and the queue agent can hand out several claims at once, so several claims can be in progress together. A confused or manipulated model could decide or pay a claim other than the one it was given, and the backend would accept it. `RecordSteps` records the steps on the claim the agent was given (`ClaimTry.claim_id`), so the audit trail would show the steps on one claim and the change on another.

**Fix.** The claim being worked is already known: `ClaimTry.claim_id`, the claim agent's context. Remove `claim_id` from the tools' inputs and read it from `ToolRuntime[ClaimTry]`, as `agent/queue_tools.py` already does with `QueueRun`.

- Required: `get_claim`, `record_decision`, `pay_claim`.
- Also do: `get_policy` and `get_claim_history`. Their ids come from the claim, so the tool can read the claim and use its `policy_id` and `customer_id` rather than take ids from the model. Update `backend/instructions/claim.md` where it says the claim "gives the ids of the policy and the customer".
- Leave the document tools (`list_documents`, `search_documents`, `get_section`) as they are: which section to read is the model's choice.

**Done when.**

- [x] None of the claim agent's tools has a `claim_id`, `policy_id` or `customer_id` input; the tool schemas the model sees confirm it
- [x] A stub-model test runs one claim while a second claim is in progress, and the decision and payment land on the claim the agent was given; the other claim is unchanged
- [x] Existing stub-model tests are updated to the new tool inputs and pass
- [x] The instructions page still matches `backend/instructions/claim.md`

### 2. Rules on stored data are enforced in the write, not in a check before it

**Problem.** The backend checks a claim's state in Python, then writes with an `UPDATE` that doesn't repeat the condition. For example, `pay_claim` in `backend/claims.py` calls `payment_refusal` (which checks "already paid") and then runs `UPDATE claims SET … WHERE claim_id = ?`. FastAPI runs these routes on a thread pool, so two requests for the same claim can both pass the check before either writes. Ways that can happen: two claim agents side by side, or `ToolRetryMiddleware` resending a payment whose first attempt timed out but went through. The brief requires that no claim is ever decided or paid twice; today that holds only if requests never overlap. Not reproduced, since it depends on timing.

**Fix.** Put each state condition in the write's `WHERE` clause and refuse when no row changed (`cursor.rowcount == 0`), with the same status code and message as the check gives today. Keep the Python checks for their clear messages; the conditional write is what guarantees the rule.

| Operation | File | Condition to add to the write |
|---|---|---|
| `start_claim` | `backend/claims.py` | `status = 'waiting'` |
| `record_decision` | `backend/claims.py` | `status = 'in_progress' AND decision IS NULL` |
| `pay_claim` | `backend/claims.py` | `paid_amount IS NULL`, the approved status, and sign-off present when over the limit |
| `sign_off_claim` | `backend/claims.py` | `status = 'waiting_for_sign_off' AND paid_amount IS NULL` |
| `fail_claim` (`record_failure`) | `backend/failures.py` | `status = 'in_progress'` |
| `write_todos`, `finish_run` | `backend/runs.py` | `finished_at IS NULL` |

**Done when.**

- [x] For each operation in the table, a test reads the record, changes it through another request (for example, pays the claim), then makes the write with the stale record, and the write is refused with nothing changed
- [x] A test pays a claim, then sends the same payment again, and the second is refused with the paid amount and time unchanged
- [x] All existing workflow tests pass unchanged

## Should fix

### 3. The agent's API client returns typed records, not `Any`

**Problem.** Every function in `agent/api.py` returns `Any`, and the agent reads fields by string, such as `claim["decision"]["payout"]` in `agent/report.py`. Pyright can't catch a misspelled or renamed field.

**Fix.** Give `agent/api.py` Pydantic models (or `TypedDict`s) for the records the agent reads, mirroring `backend/models.py`, and have each function return them. Callers use attributes or typed keys. `Any` stays only where JSON is parsed.

**Done when.**

- [x] No function in `agent/api.py` returns `Any`
- [x] Pyright passes with no new ignores

### 4. The dashboard's types come from the backend's OpenAPI

**Problem.** `dashboard/src/api.ts` repeats the backend's models by hand. A field changed in `backend/models.py` isn't flagged on the dashboard.

**Fix.** Generate the types from `/openapi.json` (for example with `openapi-typescript`) into a generated file that `api.ts` imports, with an `npm` script to regenerate it. Scripts must work on Windows (`docs/PROCESS.md`). Ask before adding the dependency if it isn't already in `package.json`.

**Done when.**

- [x] `api.ts` uses the generated types; no model is written out by hand
- [x] A check fails if the generated file is out of date with the backend

### 5. No side effects on import

**Problem.** `agent/model.py` calls `load_dotenv(override=True)` when imported, which replaces variables set in the terminal (such as `MODEL_NAME` for one run). `backend/rules.py` reads `company.json` on import.

**Fix.** Load `.env` once at the program's entry point (`agent/__main__.py`), without `override=True`, so the terminal wins. Read the approval limit through a function, or once at startup.

**Done when.**

- [x] `MODEL_NAME=openrouter/free uv run -m agent …` uses that model even when `.env` sets a different one
- [x] Importing `agent.model` or `backend.rules` reads no files

### 6. Smaller points

- **Money formatting is written twice in Python** (`agent/report.py` and `backend/rules.py`). Keep one per program, or say in each where its twin is. The dashboard's `format.ts` is its own program and stays.
- **Starting a queue run fails a claim being worked on its own.** `stop_earlier_runs` in `backend/runs.py` fails every claim in progress, including one being worked by `uv run -m agent CLM-…`, which isn't a run. `docs/STATUS.md` says "Starting a run fails any claim another run has in progress"; extend that line to cover single-claim work, or have single-claim work open a run too. Ask which.

## Not now

**Money as whole cents.** Amounts are stored as `REAL` and handled as `float`. `Money` in `backend/models.py` rounds to cents, so today's exact-match check on payments works. Moving to integer cents or `Decimal` touches the schema, the API and the dashboard; leave it for when the database moves (Week 2 Day 3, Supabase), and write new money code to the proposed standard below.

## Proposed standards

These would have caught the issues above. Add them to `docs/CODE_STANDARDS.md` only when instructed.

13. **The code supplies what it already knows.** A tool takes from the model only what the model has to decide. Ids, the current claim and the current run come from `ToolRuntime`.
14. **A rule on stored data is enforced in the write.** Put the condition in the `UPDATE`'s `WHERE` clause, or in a constraint. Never rely on a check made just before the write.
15. **Money is exact.** Store and compare whole cents, or use `Decimal`. Format amounts in one place per program.
16. **Types are written once.** In Python, no `Any` outside the code that turns JSON into typed objects. The API client returns typed models. The dashboard's types are generated from the backend's OpenAPI.
17. **No side effects on import.** Settings, files and `.env` are read when a function asks for them, not when a module is imported.
