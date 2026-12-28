# Plan: the agent's harness

This plan builds what `docs/HARNESS.md` asks for. One run works the whole queue, or a capped number of claims, and keeps a to-do list the dashboard shows. It hands each claim to a fresh helper. That helper looks up the sections of the policy wording and the claims manual it needs, and the claim page shows what it read. Failures are retried in code, and a claim that fails twice is left for a handler.

The plan was written from `docs/` and the code as it stands on `week1day3-barbaradekeyser`. It doesn't draw on Ed's branches or on `data/evals/`.

Five phases, each building on the last:

1. The wording and the manual, section by section
2. Failed claims go back in the queue
3. Runs and the to-do list, in the backend and on the queue page
4. The queue agent, with a fresh helper for each claim
5. The trial on five claims, and the final checks

## Decisions to review

**Two agents, both our own.** The *queue agent* runs the queue. It plans a to-do list, chooses the order and hands each claim to the *claim agent*, then writes the summary for the handlers. The claim agent is the subagent: a new `create_agent` for each try at a claim, starting from a clean message history, with its own instructions and tools. To the queue agent, it's one tool, `work_claim`, which returns a one-line report.

Both agents are built on LangChain's `create_agent`, using the retry and limit middleware that ships with LangChain. That's already in our stack, so the build adds no other agent framework. `deepagents` and `claude_agent_sdk` stay in `pyproject.toml` for the labs, and the product never imports them.

**What the code enforces, and what the model decides.** The code enforces the hard rules. The model makes the judgment calls, as a handler would.

| Enforced in code | Left to the model |
|---|---|
| The cap on a run, counted in claims | Which claims to work, and in what order |
| Retrying a model call or a tool call that fails | The to-do list and keeping it up to date |
| A failed claim goes back in the queue; a claim that fails twice is left for a handler | Which sections of the wording and the manual to read |
| No claim decided or paid twice (the backend refuses) | The decision, the payout and the reason |
| The $1,000 sign-off rule (the backend, as in the pilot) | The summary for the handlers |
| The check for missed claims before the run finishes | |
| Recording every step, and every section read, on its claim | |
| The one-line report from each claim | |

**The trade-offs.**
- *Who builds it:* we do. That's more code than a ready-made harness such as Deep Agents (Lab 2), but each piece is small and in our own repo.
- *Who decides the path:* the model, inside rules the code enforces.
- *Security:* the claim agent still reaches records only through the API, the documents API serves only the policy wording and the manual, and nothing reads `data/evals/`.
- *Lock-in:* none beyond LangChain, and any model on OpenRouter works.
- *Auditability:* every step and every section read is recorded on its claim, every failure is a step, and the to-do list and the summary are stored with the run.

**The to-do list is our own tool, stored in the backend.** The queue agent has a `write_todos` tool that replaces the run's list through the API, with each item's text and status: to do, in progress, done or left for a handler. LangChain's `TodoListMiddleware` keeps its list in the agent's memory, where the dashboard can't see it, and its statuses don't include "left for a handler".

**The cap counts claims, not tries.** `uv run -m agent --cap 5` lets the run start five different claims. Trying a failed claim again doesn't count as a new one. `work_claim` refuses a sixth claim, so the cap holds whatever the model does. The queue agent chooses which five. With no cap, the run can work every waiting claim.

**What counts as a failure.** A try at a claim fails when:
- the model or a tool still fails after its retries
- the claim agent hits its limit of 30 model calls
- the claim agent stops with the claim still in progress, either with no decision or with an approval of $1,000 or less that wasn't paid

These aren't failures:
- a claim refused at the start, because it isn't waiting
- a payment refused because it needs sign-off, which is expected

A failure is recorded by a new backend operation, `fail_claim`. It adds a "Failed" step to the claim and counts the failure. After the first failure the claim goes back to `waiting`. After the second it becomes **left for a handler**.

**"Left for a handler" is a fifth status**, shown in Raspberry, the brand's alert color. "Refer" would be wrong, because no decision was made. Leaving the claim as "waiting" would hide it from the handlers. The queue's status filter gains it, so the team can find these claims the same way they find referrals.

**No claim is decided or paid twice, enforced in the backend.** In the pilot, `start_claim` cleared an unpaid approval so that a claim could be run again. That changes:
- `start_claim` now starts only a waiting claim, and keeps any decision on it.
- `record_decision` already refuses a second decision.
- `pay_claim` already refuses a second payment.

So an approval left unpaid survives a failure, and the next try only pays it. The claim agent's instructions say so.

**Retries happen in one place: the middleware.** Both agents get `ModelRetryMiddleware`: three retries with backoff, then the error is raised. The model client's own retries are turned off, so retries don't pile up, and its timeout is 120 seconds, so a hung call fails and is retried.

The claim agent also gets:
- `ToolRetryMiddleware`: two retries of a backend call that fails, then the error goes to the model as the tool's result
- `ModelCallLimitMiddleware`: 30 model calls per try

The queue agent's limit is 10 model calls plus 4 for each claim it can work.

**The check for missed claims is middleware too.** When the queue agent replies without calling a tool, it's about to finish. A small `after_model` hook of our own then reads the queue through the API. If a waiting claim within the cap hasn't been worked, or is back in the queue after a failure, the hook names those claims in a message and sends the agent back to work them. It does this at most twice. After that the run finishes, and the command's last line shows what's still waiting.

**Sections, not whole documents.** The backend splits `data/policy_wording.md` and `data/claims_manual.md` at their `## ` headings into numbered sections. Splitting there loses nothing; I checked that the sections join back into each file exactly. The claim agent has three tools for them:
- `list_documents`: the contents of each document, with its title, version and section titles
- `search_documents`: the sections that contain every word given, so a search for "monkey" finds section 7 of the manual
- `get_section`: one section, in full

`GET /api/policy-wording` and the agent's `get_policy_wording` tool are removed. Each section read is recorded on the claim as a **read** step, such as "Claims manual, section 7: Interpretation notes", in place of the section's text. The claim page lists these under "What the agent read".

**The claim history includes the customer's claims in the queue.** Section 9 of the manual counts every claim in 12 months, "approved, declined or open", so `get_claim_history` adds the customer's claims in the queue, with each one's date, type, summary and status. This fixes a known limit of the pilot. I checked the data: it changes no claim in today's queue. CUS-3005 has two claims in the queue (CLM-1005 and CLM-1006) and no earlier ones, so neither is a third claim.

**Instructions in two files, written from the wording and the manual.**
- `backend/instructions/queue.md`: running the queue.
- `backend/instructions/claim.md`: working a claim. This is the pilot's file, moved and rewritten.

The claim instructions don't restate the manual's rules. They tell the agent to work the claim in the order section 4 of the manual gives, and to look up what applies, as a new handler would. `GET /api/instructions` returns both, and the instructions page shows both. I won't open `data/evals/`.

**A run that stopped is cleaned up by the next one.** If the process dies mid-run, for example on Ctrl-C, a claim can be left in progress. When a new run starts, the backend finishes any run still open and records a failure on every claim still in progress, so those claims go back in the queue. If the queue agent itself fails after its retries, the run is finished with the reason as its summary. Only one run works the queue at a time.

**Claims may be worked side by side.** If the queue agent hands out several claims in one turn, LangChain runs those tool calls at the same time. That's fine: each claim's steps go on that claim. The cap is counted under a lock, so two claims at once can't slip past it.

**The model and the cost.** The default becomes `deepseek/deepseek-v4.1-flash` at low reasoning effort, and `MODEL_NAME` still overrides it. Lab 2 put a five-claim run on this model at about 3 cents. There are three live runs:
- phase 1: one claim
- phase 4: a capped run of five claims
- phase 5: the trial, another capped run of five

Each live run starts with `uv run -m backend.seed`, as the brief asks. **That wipes the pilot's results in your dev database**, including the CLM-1011 sign-off. Tests never call a model.

## Questions for the head of claims operations

- **How should a handler act on a claim left for them, or on a referral?** The platform flags these claims, but there's still no way for a handler to record their own decision. This joins the pilot's open question on refusing a sign-off. Until we hear, the queue's filters are how the team finds these claims.

## The API, new and changed

Every operation keeps an `operation_id`, a one-line docstring and only required inputs, and the OpenAPI test checks the new ones.

| Method and path | `operation_id` | What it does | Phase |
|---|---|---|---|
| `GET /api/documents` | `list_documents` | The wording and the manual: title, version and numbered section titles | 1 |
| `GET /api/documents/search?words=` | `search_documents` | The sections that contain every word given | 1 |
| `GET /api/documents/{document_id}/sections/{number}` | `get_section` | One section, in Markdown | 1 |
| `GET /api/customers/{customer_id}/history` | `get_claim_history` | Changed: adds the customer's claims in the queue | 1 |
| `GET /api/policy-wording` | `get_policy_wording` | Removed | 1 |
| `POST /api/claims/{claim_id}/start` | `start_claim` | Changed: waiting claims only, and keeps any decision | 2 |
| `POST /api/claims/{claim_id}/failure` | `fail_claim` | Record a failed try: back to waiting, or left for a handler the second time | 2 |
| `POST /api/runs` | `start_run` | Start a run, capped or not, and clean up any run that stopped | 3 |
| `GET /api/runs/current` | `get_current_run` | The latest run, with its to-do list and summary, or null | 3 |
| `PUT /api/runs/{run_id}/todos` | `write_todos` | Replace the run's to-do list | 3 |
| `POST /api/runs/{run_id}/finish` | `finish_run` | Finish the run with its summary | 3 |
| `GET /api/instructions` | `get_instructions` | Changed: the queue agent's and the claim agent's instructions | 4 |

The document ids are `policy_wording` and `claims_manual`. A step's kind is now `tool_call`, `tool_result`, `message`, `read` or `failed`. `failed` replaces the pilot's `needs_attention`.

## Phase 1: The wording and the manual, section by section

**Builds.**
- `backend/documents.py`, which splits the wording and the manual into numbered sections, and the operations `list_documents`, `search_documents` and `get_section`. `GET /api/policy-wording` is removed.
- `get_claim_history` gains `claims_in_queue`.
- The claim agent's tools: `get_policy_wording` is replaced by `list_documents`, `search_documents` and `get_section`. The runner records each section read as a `read` step.
- The claim instructions, rewritten from the wording and the manual: work the claim in the order of section 4 of the manual, and find and read the sections that apply.
- The default model becomes `deepseek/deepseek-v4.1-flash` at low reasoning effort.
- Dashboard: a "What the agent read" panel on the claim page, and the "Read" label in the steps panel.
- `docs/SPEC.md`: the manual comes into scope, and decisions follow the wording and the manual.

**Why first.** The claims manual is the part of the brief that changes the decisions. The claim agent needs it before the harness around it is worth testing.

**Success criteria**

- [x] `GET /api/documents` returns `policy_wording`, version 2026.1, with 12 sections from "1. Your plan" to "12. Definitions", and `claims_manual`, version 2026.2, with 14 sections from "1. Purpose and scope" to "14. Records"
- [x] A test joins each document's sections back together and gets the file exactly
- [x] `GET /api/documents/claims_manual/sections/9` returns the title "Repeat claims" and Markdown that starts `## 9. Repeat claims`; section 15, and the document `handbook`, return 404
- [x] `GET /api/documents/search?words=monkey` returns only section 7 of the manual; `words=Meals RECEIPTS` returns wording section 3 and manual sections 5 and 10
- [x] `GET /api/policy-wording` returns 404
- [x] `GET /api/customers/CUS-3005/history` lists CLM-1005 and CLM-1006 under `claims_in_queue`, with dates, types and status, and still has no contact details
- [x] A stub-model test reads wording section 5 and manual section 7: the claim's steps include the read steps "Policy wording, section 5: Baggage and Personal Effects" and "Claims manual, section 7: Interpretation notes", and no step holds a section's text
- [x] A stub-model test of the contents and a search records each as a tool call and its result
- [x] The model test: the default is `deepseek/deepseek-v4.1-flash` at low reasoning effort, and `MODEL_NAME` overrides it
- [x] `grep -rn "evals\|deepagents\|claude_agent_sdk" backend agent` finds nothing
- [x] vitest: the claim page lists the sections read, in order and each once, and the steps panel labels them "Read"
- [x] e2e: a read step recorded through the API on CLM-1015 shows under "What the agent read"
- [x] `docs/SPEC.md` no longer lists the manual under "Not for now", and says decisions follow the policy wording and the claims manual
- [x] Live, after `uv run -m backend.seed`: `uv run -m agent CLM-1020`, a claim where a monkey took the customer's sunglasses, ends decided or waiting for sign-off. Its steps show sections read from both documents. The report says which sections, and whether section 7 of the manual was one of them
- [x] Playwright MCP: CLM-1020's page shows "What the agent read" with those sections
- [x] `npm run check:python`, `npm run check:ts` and `npm run e2e` pass
- [x] `docs/STATUS.md` updated, phase committed

## Phase 2: Failed claims go back in the queue

**Builds.**
- Backend:
  - a failure count on each claim, and the status `left_for_handler`
  - `fail_claim`, which records a failed step and sends the claim back to waiting, or leaves it for a handler the second time
  - `start_claim` for waiting claims only, keeping any decision
  - the `failed` step kind in place of `needs_attention`
- Agent: `work(claim_id)` replaces the pilot's `run`. It:
  - starts the claim, and runs a new claim agent from a clean start, recording each step on the claim
  - when the agent stops or raises, reads the claim back, and calls `fail_claim` if the try failed
  - returns the one-line report, built in code from the claim:
    - "CLM-1001: approved, $420.00 paid"
    - "CLM-1003: approved for $3,750.00, waiting for sign-off"
    - "CLM-1005: declined"
    - "CLM-1019: referred"
    - "CLM-1007: failed (no decision recorded), back in the queue"
    - "CLM-1007: failed twice (…), left for a handler"
- The claim agent's middleware: model retries, tool retries and the 30-call limit. The model client gets a 120-second timeout and no retries of its own.
- The claim instructions: a claim that already has a decision from an earlier try isn't decided again, and an unpaid approval is paid.
- `uv run -m agent CLM-1001` works the claim, tries once more if it fails, and prints a report line for each try.
- Dashboard: "Left for a handler" in Raspberry, as a badge and in the status filter, and "Failed" steps highlighted.
- `docs/SPEC.md`: the queue shows "left for a handler" among where a claim stands.

**Why now.** Each later piece leans on this. The queue agent can only hand out claims safely once one bad claim can't stop the run or get stuck.

**Success criteria**

- [ ] `fail_claim` on CLM-1001 in progress sets it `waiting` with 1 failure, and adds the step "Failed: no decision recorded. Back in the queue to try again."
- [ ] Started and failed again, it becomes `left_for_handler` with 2 failures, and the step says it's left for a handler. `start_claim` on it returns 409
- [ ] `fail_claim` on a claim that isn't in progress returns 409; `start_claim` on a claim in progress returns 409
- [ ] CLM-1001 approved at $420.00 and then failed goes back to waiting with the approval kept. `start_claim` keeps it, `record_decision` returns 409, `pay_claim` for $420.00 pays it, and a second `pay_claim` returns 409
- [ ] Stub model that fails once: the call is retried, the claim is decided, and no failure is recorded
- [ ] Stub model that fails on every call: `work` returns "CLM-1001: failed (…), back in the queue", and the claim is waiting with 1 failure and a "Failed" step
- [ ] Stub test, an approval left unpaid: the first try fails with "approved for $420.00 but not paid"; the second try's attempt to decide again is refused; it pays, and the claim is paid once
- [ ] Stub test, two failed tries: the claim is left for a handler, and the report says so
- [ ] Stub test: a backend call that fails is retried, then its error goes to the model as the tool's result, and the run goes on
- [ ] Stub test: a claim agent that never stops is cut off after 30 model calls, and the try counts as a failure
- [ ] `work` on a decided claim reports why it wasn't started and records no failure
- [ ] CLI test: `uv run -m agent CLM-1001` with a first try that fails and a second that succeeds prints both lines
- [ ] vitest: the "Left for a handler" badge and filter, and the "Failed" step
- [ ] e2e: CLM-1016, failed twice through the API, shows "Left for a handler" in the queue and under that filter, and its page shows both failures
- [ ] Playwright MCP: the new badge is readable in light and dark mode
- [ ] `npm run check:python`, `npm run check:ts` and `npm run e2e` pass
- [ ] `docs/STATUS.md` updated, phase committed

## Phase 3: Runs and the to-do list, in the backend and on the queue page

**Builds.**
- Backend: a `runs` table with the cap, the start and finish times, the to-do list (as JSON text, like the other lists) and the summary, plus `start_run`, `get_current_run`, `write_todos` and `finish_run`.
- `start_run` cleans up after a run that stopped: it finishes any run still open and records a failure on each claim still in progress, saying "the run working it stopped".
- Dashboard: an "Agent run" panel at the top of the queue page. It shows:
  - when the run started, and its cap ("Up to 5 claims" or "The whole queue")
  - whether it's running or finished
  - the to-do list, each item with its status: To do in Cerulean, In progress in Marigold, Done in Sea Green, Left for a handler in Raspberry, matching the claim statuses
  - the summary, once there is one

  It refreshes every 2 seconds. Before the first run, it says "The agent hasn't run yet."
- `docs/SPEC.md`: the team sees the to-do list for the current run.

**Why before the agent.** As with the payment rule in the pilot, the run's records and the queue page can be built and tested through the API before an agent drives them.

**Success criteria**

- [ ] `start_run` with cap 5 returns a run with cap 5, an empty to-do list and no finish time, and `get_current_run` returns it; before any run, `get_current_run` returns null; cap 0 returns 422, and cap null means the whole queue
- [ ] `write_todos` replaces the list. A status other than the four returns 422, as does an empty item. A finished run returns 409, and an unknown run 404
- [ ] `finish_run` records the summary and the time; finishing again returns 409
- [ ] With CLM-1001 in progress, `start_run` finishes the earlier run, and CLM-1001 is waiting with 1 failure and a "Failed" step that says the run working it stopped
- [ ] The OpenAPI test passes for the new operations
- [ ] vitest: the run panel shows each item with its status, shows the summary once the run is finished, says "The agent hasn't run yet." with no run, and updates on the next poll
- [ ] e2e, the only test that touches runs: a run started through the API, with three items, shows them on the queue page. An item changed to done shows without reloading, and the summary shows after `finish_run`
- [ ] Playwright MCP: the run panel in light and dark mode, with all four statuses
- [ ] `npm run check:python`, `npm run check:ts` and `npm run e2e` pass
- [ ] `docs/STATUS.md` updated, phase committed

## Phase 4: The queue agent, with a fresh helper for each claim

**Builds.**
- `run_queue(cap)` starts a run and builds the queue agent, then sends it "Work the queue. This run can work up to 5 claims." or "…every waiting claim." It streams the agent, finishes the run with the agent's last message as the summary, and returns the run.
- The queue agent's tools:
  - `list_waiting_claims`: each waiting claim's id, type, summary, amount claimed, submitted date and failures, but not its story, to keep the context small
  - `write_todos`
  - `work_claim`: enforces the cap, calls `work` with a new thread id and returns the one-line report
- The queue agent's middleware: model and tool retries, its call limit, and the check for missed claims.
- If the queue agent fails after its retries, the run is finished with "The run stopped: …" as its summary, and no claim is left in progress.
- `backend/instructions/queue.md`, written from the brief, the wording and the manual, and `backend/instructions/claim.md`, moved from `backend/instructions.md`. `GET /api/instructions` returns both. The instructions page shows them under "Running the queue" and "Working a claim".
- The command, which prints each report line as it comes, then the summary, then a line counted in code, such as "Worked 5 claims: 3 decided, 1 waiting for sign-off, 1 left for a handler. 20 claims still waiting.":
  - `uv run -m agent` works the whole queue
  - `uv run -m agent --cap 5` works up to five claims
  - `uv run -m agent CLM-1001` works one claim, as in phase 2
- `docs/TECH_STACK.md`: the two agents, the middleware and the new default model.

**Why this shape.** The queue agent's context grows by one report line per claim, not by every step of every claim, so each claim costs about the same early in the run and late. The rules around it are in code, so a weak or distracted model can't break the cap, skip a claim or leave one stuck.

**Success criteria**

- [ ] Stub test, a run capped at 2. The queue agent writes its to-do list, works CLM-1003 and then CLM-1001, ticks them off and finishes with a summary:
  - the stored list and summary match what it wrote
  - both claims are decided, and each claim's steps carry their own thread id
  - the queue agent's last prompt holds the two report lines and none of the claims' tool results
- [ ] Stub test: each claim agent's first prompt is its instructions and "Work claim …", and nothing from another claim
- [ ] The cap: a stub that tries a third claim in a run capped at 2 is refused; that claim stays waiting with no steps, and so do the other claims
- [ ] A failed claim doesn't stop the run: one claim's model fails on every call, the next claim is still decided, and the run finishes with a summary
- [ ] A failed claim goes back in the queue and is tried again: it fails once, the queue agent works it again and it's decided, with 1 failure on record, and the cap counts it once
- [ ] A claim that fails twice is left for a handler, the report says so, and the run carries on
- [ ] The check for missed claims:
  - in a run capped at 3, a stub that stops after 2 is sent back with a message naming the waiting claims; it works a third, and the run ends with 3 worked
  - a stub that ignores two reminders finishes anyway, and the count line shows the claims still waiting
  - no reminder is sent once the cap is reached
- [ ] The queue agent failing after its retries finishes the run with "The run stopped", and no claim is in progress
- [ ] A test changes both instruction files and checks that each agent's system prompt uses them
- [ ] CLI tests: no arguments runs with no cap, `--cap 5` with cap 5, and a claim id works only that claim
- [ ] vitest and e2e: the instructions page shows both sets, read only
- [ ] Live, after `uv run -m backend.seed`, `uv run -m agent --cap 5`:
  - works five claims on its own
  - prints a line for each try, a summary and the count line
  - `GET /api/runs/current` shows every item done or left for a handler
  - the other 20 claims stay waiting, and none is in progress
- [ ] `npm run check:python`, `npm run check:ts` and `npm run e2e` pass
- [ ] `docs/STATUS.md` updated, phase committed

## Phase 5: The trial on five claims, and the final checks

**Builds.** No new features. Phase 5 is the trial the brief describes, any fixes to the instructions the trial calls for (made from the wording and the manual), the final documents and a full check.

**Why.** It shows the pieces working together on the default model, on the dashboard the team will use.

**Success criteria**

- [ ] `uv run -m backend.seed`, then, with the queue page open in the Playwright MCP browser, `uv run -m agent --cap 5` works five claims on its own. Screenshots show the to-do list filling in and being ticked off
- [ ] Each of the five claims' pages shows its steps and "What the agent read"; the other 20 claims stay waiting, with no steps
- [ ] Every approval of $1,000.00 or less is paid, and every approval over $1,000.00 waits for sign-off; no claim is in progress
- [ ] Every decided claim has a reason of two or three sentences and a policy section, checked by a short `uv run` script over the API
- [ ] The results are counted for the report, with the cost and time of the run and the sections each claim read
- [ ] `docs/SPEC.md`, `docs/TECH_STACK.md` and `docs/STATUS.md` describe the product as it now is. STATUS covers the commands (`uv run -m agent`, `--cap 5`, `CLM-1001`) and the known limits
- [ ] `npm run check` passes, and the results are reported
- [ ] Phase committed

## Not in this build

- Handlers acting on a claim left for them, a referral or a sign-off they disagree with. See the question above.
- Sending a claim left for a handler back to the agent.
- Scoring the agent against `data/evals/`, which the plan never opens.
- Storing the queue agent's own messages. Its to-do list and summary are stored, and each claim's steps are on the claim.
- More than one run at a time.

## Known limits

- **Sections are read whole.** Section 7 of the manual, the interpretation notes, covers a dozen topics. A search for "monkey" leads to it, and the agent reads all of it.
- **Search matches words, not meanings.** A search for "baboon" finds nothing, and the agent has to search for "wild animal" or browse the contents instead.
- **The to-do list is only as current as the queue agent keeps it.** The claims' statuses are the record.
- **The queue agent's context still grows**, by a report line and a new copy of the to-do list for each claim. That's fine for 25 claims, but it would need trimming for hundreds.
- **The payout bounds catch impossible payouts, not wrong ones**, as in the pilot.
