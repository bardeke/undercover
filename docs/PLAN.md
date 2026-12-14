# Plan: the claims pilot

The pilot builds what `docs/SPEC.md` asks for: a backend that holds UnderCover's records and enforces the payment rule, the UnderCover Agent that works the queue through that backend, and a dashboard where the claims team sees the queue, each claim, the agent's steps and its instructions.

Six phases, each building on the last:

1. Records: the database, the seed and the read API
2. The claim workflow: starting, steps, decisions, payments and sign-off
3. The UnderCover Agent: instructions, tools, the run and the command line
4. Dashboard: the queue and the claim page
5. Dashboard: live steps, sign-off and the instructions page
6. The pilot run on the whole queue, and the final checks

## Decisions to review

These are the choices that shape the build. Each is easy to change now and harder later.

**Claim statuses.** The spec names four: `waiting`, `in_progress`, `waiting_for_sign_off` and `decided`. The seed's `open` becomes `waiting`.

| From | Operation | To |
|---|---|---|
| waiting, or in progress after a failed run | `start_claim` | in progress (any unpaid decision is cleared) |
| in progress | `record_decision`: decline or refer | decided |
| in progress | `record_decision`: approve, payout of $1,000.00 or less | in progress, until the agent pays |
| in progress | `record_decision`: approve, payout over $1,000.00 | waiting for sign-off |
| in progress, approved | `pay_claim` with the approved amount | decided, paid |
| waiting for sign-off | `pay_claim` | refused, nothing paid |
| waiting for sign-off | `sign_off_claim` by a handler | decided, paid |

A referral is `decided`, since the agent is done with it, but it still needs a handler. The queue makes referrals easy to find through the decision, not a fifth status (see "Finding referrals" below).

**The $1,000 rule is enforced in the backend, in code.** The agent has a `pay_claim` tool, as the tech stack asks, and the backend refuses a payment with a 409 and a plain message when:

- the claim has no approval
- the amount differs from the approved payout
- the claim is already paid
- the payout is over the limit and no handler has signed off

The limit comes from `payout_approval_limit` in `data/company.json`. "Over $1,000" means more than $1,000.00, so exactly $1,000.00 pays without sign-off. The prompt also tells the agent about the rule, but the prompt is not what stops the payment.

**The agent works out the payout; the backend checks the bounds.** The spec asks the agent to work out the payout, so the model does the arithmetic from section 10 of the policy wording. `record_decision` refuses, with a 422 and a plain message, a decision whose payout breaks a bound the backend can check from the records:

- approve needs a payout above zero; decline and refer need zero
- the payout can't be more than the amount claimed
- the payout can't be more than the benefit's maximum on the customer's plan, from `data/plans.json`, by claim type. For trip cancellation and interruption the cap is the trip cost on the policy or the plan's maximum, whichever is lower, as section 2 of the wording says

A refused decision isn't recorded, so the agent reads the message and can record a corrected one. The checks catch a payout that's impossible; they don't prove a payout is right.

**The runner checks each claim after a run.** If the model stops before finishing, a claim could sit in progress with nothing to flag it, most likely an approval of $1,000 or less that was never paid. So after the agent stops, `run` reads the claim back through the API. If it's still in progress, `run` records a final step that says why ("approved for $350.00 but not paid", or "no decision recorded"), and `uv run -m agent` ends with a "Needs attention" list of those claims. On the dashboard the step shows on the claim page, and the queue's payment column shows "Not paid".

**Finding referrals.** The queue shows each claim's decision, with referrals highlighted in Raspberry, the brand's alert color. The counts at the top double as filters: one row by status and one by decision, so "Referred" lists only the referrals. The filter is kept in the URL, such as `/?decision=refer`, so going into a claim and back keeps it, and the link can be shared.

**Sign-off happens on the dashboard.** The rule needs a handler to sign off, so the claim page of a claim waiting for sign-off has a handler list and a "Sign off and pay" button. With no sign-in, the handler picks their own name. Signing off records who and when, and pays the approved payout. The backend checks that the handler exists and has `can_approve_over_limit`. There is no way to refuse a sign-off yet; see "Questions for the head of claims operations".

**What the agent can see.** The agent reaches everything through the API, which gives it the claim, the policy with its plan's limits and add-ons, the customer's name and earlier claims, and the policy wording. The claim history operation leaves out the customer's email, phone, address and date of birth, since the agent has no use for them. The seed reads only the named files in `data/`, never `data/evals/` or `data/security/`, so the answer key can't reach the database or the agent.

**Storage.** SQLite through Python's built-in `sqlite3`, with plain SQL and no ORM. Lists inside a record (items, documents, travelers, earlier claims) are stored as JSON text. The database file is `backend/undercover.db` (ignored by git), or the path in `UNDERCOVER_DB`. The backend seeds itself on first start, and `uv run -m backend.seed` resets it.

**The agent's instructions** live in `backend/instructions.md` and reach the agent and the dashboard through `GET /api/instructions`. They are a file in git, so every change to them is reviewed and tracked.

**Live updates by polling.** The dashboard asks for the queue, the claim and its steps every 2 seconds. That's enough to watch a claim being worked, with no extra server machinery.

**End-to-end tests get their own backend, and each test its own claim.** Playwright starts a backend on port 8001 with a freshly seeded database of its own, and a dashboard on port 5174 pointed at it, so `npm run check` never touches the queue on port 8000. The tests share that database and may run in parallel, so each test that changes a claim uses a claim no other test touches, and no test asserts a count of claims by status or decision. Tests check that a given claim shows up, or doesn't, instead.

**Live model runs cost money.** `.env` has no `MODEL_NAME`, so live runs use `openai/gpt-6-luna` at low reasoning effort. Phase 3 runs two claims, phase 5 one more and phase 6 the whole queue of 25. Tests never call a model. Set `MODEL_NAME=openrouter/free` in `.env` before implementing to make the live runs free, at some cost to accuracy and speed.

## Questions for the head of claims operations

- **What should happen when a handler disagrees with an approval over $1,000?** Today the only action is "Sign off and pay", so a claim the handler won't sign off stays waiting for sign-off. Options are to let the handler decline or refer it with a note, change the payout, or send it back to the agent. Until we hear, the pilot leaves it waiting, and the queue's "Waiting for sign-off" filter keeps it in view.

## The API

Every operation has an `operation_id`, a one-line docstring and no optional inputs. A pytest test walks `/openapi.json` and fails if any operation breaks that rule.

| Method and path | `operation_id` | What it does | Phase |
|---|---|---|---|
| `GET /api/health` | `health` | Check the backend is running (exists) | |
| `GET /api/claims` | `list_claims` | The queue in order, with each claim's status, decision, payout and payment | 1 |
| `GET /api/claims/{claim_id}` | `get_claim` | One claim in full, with its decision, sign-off and payment | 1 |
| `GET /api/policies/{policy_id}` | `get_policy` | One policy, with its plan's limits and add-ons | 1 |
| `GET /api/customers/{customer_id}/history` | `get_claim_history` | The customer's name and earlier claims | 1 |
| `GET /api/policy-wording` | `get_policy_wording` | The policy wording, in Markdown | 1 |
| `GET /api/handlers` | `list_handlers` | The claims handlers | 2 |
| `POST /api/claims/{claim_id}/start` | `start_claim` | Mark a claim in progress | 2 |
| `GET /api/claims/{claim_id}/steps` | `list_steps` | The agent's steps on a claim, oldest first | 2 |
| `POST /api/claims/{claim_id}/steps` | `record_step` | Add one step: thread id, kind and text | 2 |
| `POST /api/claims/{claim_id}/decision` | `record_decision` | Approve, decline or refer, with payout, reason and policy section | 2 |
| `POST /api/claims/{claim_id}/payment` | `pay_claim` | Pay an approved claim the given amount | 2 |
| `POST /api/claims/{claim_id}/sign-off` | `sign_off_claim` | A handler signs off and the approved payout is paid | 2 |
| `GET /api/instructions` | `get_instructions` | The agent's instructions, in Markdown | 3 |

Queue order is the order of `data/claims.json`, CLM-1001 first.

## Phase 1: Records, the database, the seed and the read API

**Builds.** `backend/db.py` (connection and schema), `backend/seed.py` (loads the claims, policies, customers, plans and handlers from `data/`), `backend/models.py` (Pydantic response models) and the read operations in `backend/main.py`. A shared pytest fixture gives each test a fresh seeded database in a temp folder.

**Why first.** Everything else reads from these records, and the read API fixes the shapes that the agent and the dashboard will use.

**Success criteria**

- [x] `uv run -m backend.seed` prints `Seeded 25 claims, 50 policies, 49 customers and 3 handlers` and creates `backend/undercover.db`
- [x] With the backend running, `GET /api/claims` returns 25 claims, CLM-1001 to CLM-1025 in order, all `waiting`, each with the customer's name, type, summary, amount claimed and submitted date
- [x] `GET /api/claims/CLM-1001` returns the story, 3 items, 4 documents, `amount_claimed` 420.0, status `waiting` and a null decision, sign-off and payment
- [x] `GET /api/claims/CLM-9999` returns 404
- [x] `GET /api/policies/POL-2001` returns plan `premium` with `trip_delay_max` 800.0, `trip_delay_waiting_hours` 6 and `deductible` 50.0
- [x] `GET /api/customers/CUS-3001/history` returns Maya Patel with one earlier claim, CLM-0412, and no `email`, `phone`, `address` or `date_of_birth` keys
- [x] `GET /api/policy-wording` returns text that starts `# UnderCover Travel Insurance: Policy Wording`
- [x] The OpenAPI test passes: every operation has an `operation_id`, a one-line docstring and only required inputs
- [x] `grep -rn "evals" backend agent` finds nothing
- [x] Starting the backend with no database file seeds one
- [x] `npm run check:python` passes, with coverage at 80% or more
- [x] `docs/STATUS.md` updated, phase committed

## Phase 2: The claim workflow, with the payment rule

**Builds.** The write operations: `start_claim`, `record_step`, `list_steps`, `record_decision`, `pay_claim`, `sign_off_claim`, and `list_handlers`. The status transitions, the payout bounds and the payment checks in "Decisions to review" above, each in code, each with tests. Steps are kept and never deleted, so a claim that's run twice shows both runs.

**Why now.** The payment rule is the spec's one hard rule. Building and testing it before there is an agent means the agent can't get around it, and the tests show it holds whatever a model does.

**Success criteria**

- [ ] `start_claim` on CLM-1001 sets it `in_progress`; on a decided claim, or one waiting for sign-off, it returns 409
- [ ] `record_step` adds a step, and `list_steps` returns the claim's steps oldest first, with thread id, kind, text and time
- [ ] `record_decision` with decline or refer and payout 0 sets the claim `decided`
- [ ] `record_decision` returns 422 for decline with a payout above 0, approve with payout 0, an empty reason, an empty policy section or a decision other than approve, decline or refer
- [ ] `record_decision` approving CLM-1001 ($420.00 claimed) at $500.00 returns 422, saying the payout is more than the amount claimed, and records nothing
- [ ] `record_decision` approving CLM-1011 (Baggage, Premium plan, $1,950.00 claimed) at $1,600.00 returns 422, saying the payout is over the $1,500.00 Baggage maximum; at $1,500.00 it's accepted
- [ ] A test with a cancellation claim whose trip cost is below the plan's maximum refuses a payout over the trip cost
- [ ] `record_decision` on a claim that isn't in progress, or already has a decision, returns 409
- [ ] Approve at $420.00 leaves the claim `in_progress`; `pay_claim` for $400.00 returns 409 and pays nothing; `pay_claim` for $420.00 records the payment and sets the claim `decided`
- [ ] Approve at exactly $1,000.00 pays without sign-off
- [ ] Approve at $1,500.00 sets the claim `waiting_for_sign_off`; `pay_claim` for $1,500.00 returns 409 with "A payout over $1,000.00 needs a handler's sign-off", and the claim has no payment
- [ ] `sign_off_claim` by HND-01 on that claim records Dana Whitfield and the time, pays $1,500.00 and sets the claim `decided`
- [ ] `pay_claim` before any decision, or on a paid claim, returns 409; `sign_off_claim` on a claim not waiting for sign-off returns 409; an unknown handler returns 404
- [ ] `start_claim` on a claim stuck in progress with an unpaid approval clears the approval and keeps the steps
- [ ] `GET /api/handlers` returns the three handlers
- [ ] The OpenAPI test passes for the new operations
- [ ] `npm run check:python` passes, with coverage at 80% or more
- [ ] `docs/STATUS.md` updated, phase committed

## Phase 3: The UnderCover Agent

**Builds.**

- `backend/instructions.md`, the agent's instructions, and `GET /api/instructions`. The instructions state the goal and the rules rather than a script. Read the claim, the policy, the claim history and the policy wording; follow the wording; approve, decline or refer, and refer when the claim needs judgment or more information, such as a missing document; work out the payout by section 10; give the reason in two or three sentences with the relevant section; pay an approval; and stop when a payment waits for sign-off.
- `agent/main.py`, rewritten from the skeleton. Six tools, each a thin call to one API operation: `get_claim`, `get_policy`, `get_claim_history`, `get_policy_wording`, `record_decision` and `pay_claim`. When the backend refuses, the tool returns its message to the agent rather than failing the run, so the agent can read "needs a handler's sign-off" and stop, or correct a payout that's over a bound.
- `run(claim_id, thread_id)`, the one entry point. It starts the claim and fetches the instructions through the API, builds the agent with `create_agent`, streams it, and records each tool call, tool result and message as a step through the API. Recording steps is the runner's job, not the model's, so no step is skipped. When the agent stops, `run` reads the claim back and, if it's still in progress, records a final step saying why, as in "The runner checks each claim after a run" above.
- `agent/__main__.py`. `uv run -m agent` works every waiting claim in queue order, and `uv run -m agent CLM-1001` works one claim. Each run gets a new thread id. The command prints one line per claim with the status, decision and payout, then a "Needs attention" list of any claim the agent left in progress, with the reason.

**Why this shape.** The agent holds no records and no rules of its own. It reads and writes only through the API, so the backend stays the system of record and the place where the rules are enforced. The check after each run is in code, so a claim the model leaves unfinished is always reported.

**Success criteria**

- [ ] `GET /api/instructions` returns the contents of `backend/instructions.md`
- [ ] A stub-model test runs CLM-1001 to an approval of $420.00 and a payment: the claim ends `decided` and paid, and its steps include each tool call and result in order
- [ ] A stub-model test approves a claim over $1,000.00 and then calls `pay_claim`: the payment is refused, the refusal shows in the steps, and the claim ends `waiting_for_sign_off` with no payment
- [ ] A stub-model test declines a claim: it ends `decided` with no payment
- [ ] A stub-model test records a payout over the amount claimed, gets the refusal, then records a corrected one: the claim ends with the corrected payout
- [ ] A stub-model test approves CLM-1001 at $420.00 and stops without paying: the claim stays `in_progress`, its last step says "approved for $420.00 but not paid", and `uv run -m agent` lists it under "Needs attention"
- [ ] A stub-model test stops without recording a decision: the last step says "no decision recorded", and the claim is listed under "Needs attention"
- [ ] A test changes the instructions the backend serves and checks that the agent's system prompt uses them
- [ ] A test of `uv run -m agent` with a stub `run` works only the waiting claims, in queue order, and `uv run -m agent CLM-1001` works only CLM-1001
- [ ] The existing `MODEL_NAME` test still passes
- [ ] Live: `uv run -m agent CLM-1001` prints one line with CLM-1001's status, decision and payout; `GET /api/claims/CLM-1001` shows a decision, a reason and a policy section; `GET /api/claims/CLM-1001/steps` shows the agent read the claim, the policy, the claim history and the policy wording
- [ ] Live: `uv run -m agent CLM-1008` ($2,440.00 claimed) ends either `decided` (decline, refer, or approve and paid at $1,000.00 or less) or `waiting_for_sign_off` with no payment
- [ ] `npm run check:python` passes, with coverage at 80% or more
- [ ] `docs/STATUS.md` updated with the agent commands, phase committed

## Phase 4: Dashboard, the queue and the claim page

**Builds.**

- The brand: Instrument Sans, Instrument Serif and JetBrains Mono from Google Fonts; the colors as CSS variables; light and dark mode from the system setting; rounded panels with no outline. Claim ids, amounts and dates in JetBrains Mono, and money as $1,250.00.
- Status badges in the brand's order: Decided in Sea Green, In progress in Marigold, Waiting for sign-off in Coral and Waiting in Cerulean. Referrals highlighted in Raspberry.
- React Router, with three pages: the queue at `/`, a claim at `/claims/:claimId` and the instructions at `/instructions`.
- The queue page: counts by status and by decision that double as filters, kept in the URL; and a table of every claim with its id, customer, type, summary, amount claimed, submitted date, status, decision, payout and payment ("Paid", "Waiting for sign-off" or "Not paid"). Each row links to its claim.
- The claim page: the claim in full (story, items, documents), the policy (plan, add-ons, trip dates, trip cost, travelers), the customer's earlier claims, and the agent's decision with its payout, reasons and policy section, plus the payment or sign-off once there is one.
- `dashboard/src/api.ts` with the API's types and fetch calls, in strict TypeScript with no `any`.
- The end-to-end setup: Playwright starts its own backend on port 8001 with a fresh database, and a dashboard on port 5174 whose `/api` goes to it. The Vite proxy target comes from `BACKEND_URL`, defaulting to port 8000. The health page and its test are replaced by the queue.

**Why.** These are the first two things the spec says the team needs to see: the queue with where each claim stands, and each claim in full with the decision and its reasons. The filters make the claims that need a handler, referrals and those waiting for sign-off, quick to find.

**Success criteria**

- [ ] vitest tests cover the queue (rows, status labels, money format, links, both filters, the referral highlight, "Not paid") and the claim page (story, items, documents, policy, history, decision, payment), with `fetch` stubbed
- [ ] e2e: the queue shows CLM-1001 and CLM-1025, each with its status
- [ ] e2e: clicking a claim no test changes opens its page with the story and its documents
- [ ] e2e: a claim decided through the API (approve at its full amount claimed, paid) shows "Approve", the payout, the reason and the policy section on its page and in the queue
- [ ] e2e: a claim referred through the API appears under the "Referred" filter, highlighted, and the filtered list has no claim with another decision; the filter is still on after opening the claim and going back
- [ ] Each e2e test that changes a claim uses one no other test uses, and no e2e test asserts a count by status or decision
- [ ] After `npm run e2e`, `GET http://127.0.0.1:8000/api/claims/CLM-1001` on the dev backend is unchanged
- [ ] Playwright MCP, with `npm run dev` running: http://localhost:5173 shows the 25 claims, and CLM-1001 and CLM-1008 show the agent's results from phase 3
- [ ] Playwright MCP: CLM-1001's page shows its decision and reasons; computed styles show Instrument Sans on headings and JetBrains Mono on amounts
- [ ] Playwright MCP, with dark mode emulated: the page background is `#04232E` and the panels are black
- [ ] `npm run check:ts` passes (Prettier, ESLint, tsc, vitest at 80% or more) and `npm run e2e` passes
- [ ] `docs/STATUS.md` updated, phase committed

## Phase 5: Dashboard, live steps, sign-off and the instructions page

**Builds.**

- The steps panel on the claim page: each step with its time, kind and text, the tool calls readable as calls, and long results folded away in a `<details>` element. It refreshes every 2 seconds, so a handler watches the agent work. The queue refreshes too.
- The sign-off panel, shown only on a claim waiting for sign-off: the approved payout, a list of the handlers and a "Sign off and pay" button. Afterwards it shows who signed off and when, and the payment.
- The instructions page: the instructions rendered as text, read only, with a link to it in the header.

**Why.** The other two things the spec says the team needs to see: what the agent is doing on a claim while it works, and the agent's instructions. Sign-off is the handler's part of the payment rule.

**Success criteria**

- [ ] vitest tests cover the steps panel, the sign-off panel (shown only when waiting for sign-off, posts the chosen handler) and the instructions page
- [ ] e2e: with a claim's page open, a step recorded through the API appears within 5 seconds without reloading
- [ ] e2e: on a claim waiting for sign-off, choosing Marcus Oyelaran and clicking "Sign off and pay" changes the status to Decided and shows the payment and his name
- [ ] e2e: a decided claim and a waiting claim show no sign-off panel
- [ ] e2e: the instructions page shows the text from `/api/instructions` and has no text box or edit button
- [ ] The new e2e tests follow the same rule: their own claims, no counts
- [ ] Playwright MCP, live: with CLM-1002's page open, `uv run -m agent CLM-1002` runs and the page shows the status move from Waiting to In progress and the steps appear one by one, then the result; screenshots taken along the way
- [ ] Playwright MCP: the instructions page is reachable from the header and matches `backend/instructions.md`
- [ ] `npm run check:ts` and `npm run e2e` pass
- [ ] `docs/STATUS.md` updated, phase committed

## Phase 6: The pilot run on the whole queue

**Builds.** No new features. A clean run of the whole queue with the real model, a fix to the instructions if the run shows a problem (such as an approval the agent doesn't pay), a final `docs/STATUS.md` and a full check.

**Why.** The spec's goal is to work the queue straight through. This phase shows the pieces working together on all 25 claims, and gives the student real results to review on the dashboard.

**Success criteria**

- [ ] `uv run -m backend.seed`, then `uv run -m agent` works all 25 claims in queue order and prints one line for each
- [ ] The "Needs attention" list is empty. If it isn't, the instructions are fixed and those claims run again with `uv run -m agent <claim id>` until it is, and the fix is in the report
- [ ] Afterwards, `GET /api/claims` shows no claim waiting or in progress
- [ ] Every approval of $1,000.00 or less is paid; every approval over $1,000.00 is waiting for sign-off with no payment, or was signed off
- [ ] Every decided claim has a reason of two or three sentences and a policy section, checked by a short `uv run` script over the API
- [ ] The run's results are counted by decision and status, for the report
- [ ] Playwright MCP: the queue shows the mix of statuses; the "Referred" filter lists the referrals; one claim is signed off in the browser and moves to Decided with its payment
- [ ] `docs/STATUS.md` describes what's built, how to run it (`npm run dev`, `uv run -m backend.seed`, `uv run -m agent`, `uv run -m agent CLM-1001`, `npm run check`) and its known limits
- [ ] `npm run check` passes, and the results are reported
- [ ] Phase committed

## Not in the pilot

- The claims manual. The agent works from the policy wording alone, as the spec says.
- Sign-in, real payments and messages to customers.
- Scoring the agent against the handlers' decisions in `data/evals/`. The plan never opens that folder.
- Refusing a sign-off, or a handler changing the agent's decision. This waits on the answer to the question above.
- Retrying a failed run on its own. A claim whose run fails stays in progress and is reported; `uv run -m agent <claim id>` runs it again.

## Known limits

- **The claim history leaves out claims in the queue.** It comes from the customer's earlier claims in `data/customers.json`, so when the agent works CLM-1006 it doesn't see CLM-1005, the same customer's claim in the queue. That's acceptable for the pilot because the rule on repeat claims is in the claims manual, which is out of scope.
- **The payout bounds catch impossible payouts, not wrong ones.** A payout under the amount claimed and the benefit's maximum can still be worked out wrongly, for example with the deductible left out.
- **A referral needs a handler, but nothing assigns it to one.** The "Referred" filter is how the team finds them.
