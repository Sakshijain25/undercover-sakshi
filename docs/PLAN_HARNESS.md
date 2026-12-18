# Plan: the agent's harness

This plan builds the brief in `docs/HARNESS.md`. The pilot's code organizes the agent's work: it feeds it one claim at a time with the whole policy wording, and a failed claim waits for a person. After this build the UnderCover Agent organizes its own work. One run works the queue up to a cap, plans as a to-do list the team can watch, hands each claim to a fresh helper, looks up the sections of the wording and the claims manual it needs, and puts problems right on its own.

It has five phases. Each one leaves the app working and checked, and builds on the one before.

## How it fits together

```
 Dashboard                                Backend (FastAPI, SQLite): every rule lives here
   queue page: "Work the queue"  ------>    POST /api/queue/run {limit}
     cap field, to-do list, summary            starts the queue agent in a background thread
   claim page: steps, sections read          cap, retries, "left for a handler", missed-claim check
   instructions page: both sets              to-do list and summary of the current run
                                                    ^
                                                    |  /api (httpx), as in the pilot
                                                    |
 Queue agent (create_agent)                         |
   instructions: backend/instructions/queue.md      |
   tools: list_waiting_claims, write_todos,  -------+
          work_claim, finish_run
            |
            | work_claim(claim_id): a fresh agent for one claim, a new thread, no shared messages
            v
 Claim agent (create_agent)  -- the pilot's agent, reworked
   instructions: backend/instructions/claim.md, plus the contents of the wording and the manual
   tools: get_claim, get_policy, get_customer, read_section, record_decision, pay_claim
   middleware: model retries, tool retries, a cap on model calls
   posts every step to its claim, as in the pilot
            |
            '--> work_claim returns one line built from the claim's record:
                 "CLM-1001: approved, paid $420.00"  or  "CLM-1007: failed (timeout), back in the queue, try 1 of 2"
```

## The main decisions, and why

1. **Two agents, both ours, both `create_agent`.** The queue agent plans and dispatches; the claim agent decides one claim. The subagent is just a tool on the queue agent, `work_claim`, that builds a new claim agent with a new thread id and runs it to the end. Nothing from one claim's conversation reaches the next, so every claim costs about the same however long the run. No new framework: LangChain's own middleware (`ModelRetryMiddleware`, `ToolRetryMiddleware`, `ModelCallLimitMiddleware`) covers retries and runaway loops, and the to-do list and the subagent are small tools of our own.

2. **The backend still owns every rule.** The model decides the order and keeps the to-do list, but the guarantees the brief asks for are enforced by the API, so they hold whatever the model does:
   - **The cap.** A queue run has a `limit`. The backend refuses to start a claim once the run has started `limit` different claims. Trying the same claim again doesn't count twice.
   - **Retries.** Each claim counts its failed runs (`failed_runs`). When a run ends with the claim still in progress, the backend puts it back to Waiting, or, on the second failure, moves it to a new status, **Left for a handler** (`needs_handler`). A restart that interrupts a run puts the claim back without counting it as a failure, since the claim isn't at fault.
   - **Never decided or paid twice.** Already enforced by the pilot: one decision per claim, one payment. One change: a failed run no longer clears an unpaid decision. The pilot deleted it so the claim could be decided again; now the decision stays, the claim goes back in the queue, and the next try finds the decision on the claim and only pays it. The claim instructions say so, and the backend refuses a second decision if the model forgets.
   - **The missed-claim check.** The queue agent ends its run with `finish_run(summary)`. The backend refuses it while a claim is waiting that the run should still work: one it already tried that went back in the queue, or any waiting claim while the run is under its cap. The refusal names the claims, so the agent goes back and works them. This is the check "before it finishes", done by the agent and backed by the API.

3. **One bad claim never stops the run.** `work_claim` catches whatever the claim agent raises and reports it as the claim's one line, so the queue agent always gets an answer and moves on. Under that, three layers keep most failures from happening at all: `ModelRetryMiddleware` retries the model on timeouts, rate limits, connection errors and 5xx errors from OpenRouter (three tries with backoff, then the error goes up and the claim's run fails); `ToolRetryMiddleware` retries a tool when the backend can't be reached; and `ModelCallLimitMiddleware` ends a claim run after 25 model calls, so a model stuck in a loop becomes a failed run rather than a stuck one. The OpenAI client's own retries are turned off so retries happen in one place.

4. **The one-line report comes from the claim's record, not the model.** After a claim run ends the backend applies the retry rule and returns the outcome as a line: the decision and payout, waiting for sign-off, or what went wrong and what happens next. It's accurate even when the claim agent's last words aren't, and it's short, which keeps the queue agent's context small.

5. **The manual and the wording are looked up, section by section.** The seed loads `data/claims_manual.md` beside the wording (it still never reads `data/evals/`). Two new operations serve the documents by section: `list_sections` (the contents) and `read_section` (one numbered section). The claim agent's system prompt holds its instructions and the two tables of contents, about 30 lines, rather than the whole wording, and it reads sections with `read_section`, the way a handler turns to the page they need. Each read is a step of a new kind, `read`, titled such as "Read claims manual 9. Repeat claims", and the claim page lists them under "What the agent read". A keyword search over the documents was considered and left out: with 26 numbered, well-titled sections the contents are enough, and a search tool is one more thing for a small model to misuse.

6. **The to-do list is the agent's, stored by the backend.** The queue agent's `write_todos` tool replaces the run's list each time, as LangChain's `TodoListMiddleware` does, but it saves the list through the API so the dashboard can show it. We use our own tool because the brief needs a fourth state that the built-in one lacks. Each item has text, an optional claim id and a status: `to_do`, `in_progress`, `done` or `left_for_handler`. The queue page shows the list for the current run (or the last one), with its summary once the run ends.

7. **The order is the agent's choice, guided by its instructions.** `list_waiting_claims` gives each waiting claim's id, type, amount and filing date, and the queue instructions suggest the oldest claim first, since the manual's 90-day filing rule and customers' patience both favor it. The backend doesn't check the order.

8. **Running one named claim stays.** "Run agent" on a claim page runs the claim agent alone, through the same start and end rules as a queue run, with no queue agent. It works on a waiting claim or one left for a handler, so a handler can give it another try after looking at it.

9. **The default model becomes DeepSeek V4.1 Flash.** `deepseek/deepseek-v4.1-flash` on OpenRouter with low reasoning effort, for both agents. `MODEL_NAME` still overrides it, as in the pilot.

10. **Two sets of instructions, written from the wording and the manual.** `backend/instructions/queue.md` (plan the run, keep the list, work each claim with `work_claim`, retry a claim that came back, finish with a summary for the handlers) and `backend/instructions/claim.md` (the pilot's instructions, reworked: look up the sections you need, always check the manual's repeat-claims rule and document requirements, and if the claim already has a decision, don't decide again, only pay it). They're written from `data/policy_wording.md` and `data/claims_manual.md` only. `data/evals/` stays closed. `get_instructions` returns both, and the instructions page shows both.

11. **Tests never call a model.** The stub model from the pilot drives both agents: a test gives the queue agent one script and each claim agent its own, through a stub `model()` that hands out scripts in order. The end-to-end tests set up outcomes through the API, and mock the queue's response for the to-do list, since they never start the agent. Live checks use a reseeded database and a cap of five.

## A claim's journey

| Status | Shown as | How it gets there |
|---|---|---|
| `waiting` | Waiting | Seeded, or put back after a first failed run or a restart. A decision recorded before the failure stays. |
| `in_progress` | In progress | A run starts on it. An approval of $1,000 or less stays here until it's paid. |
| `waiting_for_sign_off` | Waiting for sign-off | The agent approves a payout over $1,000. |
| `decided` | Decided | Declined, referred, or paid. |
| `needs_handler` | Left for a handler | Its second failed run. "Run agent" can still try it again. |

Colors follow `docs/BRAND.md`: the new status is fifth, so Rose. The to-do list uses Periwinkle (to do), Butter (in progress), Mint (done) and Rose (left for a handler).

## The API changes

Every operation keeps an `operation_id`, a one-line docstring and no optional inputs.

| `operation_id` | Route | Phase | What it does |
|---|---|---|---|
| `list_sections` | `GET /api/documents/{document}/sections` | 1 | The numbered sections of `policy-wording` or `claims-manual` |
| `read_section` | `GET /api/documents/{document}/sections/{number}` | 1 | One section's text |
| `get_instructions` | `GET /api/agent/instructions` | 1, 3 | Now a list: each set's name, title and text |
| `start_claim_run` | `POST /api/claims/{claim_id}/runs` | 2 | Moves a waiting claim (or one left for a handler, for a single run) to in progress for a new run; takes the queue run's id, or `""` for a single run, and refuses past the cap |
| `end_claim_run` | `POST /api/claims/{claim_id}/runs/{run_id}/end` | 2 | Ends a claim run with its error, or `""`; applies the retry rule and returns the one-line outcome |
| `work_queue` | `POST /api/queue/run` | 3 | Now takes `limit`, creates a queue run and starts the queue agent |
| `get_queue` | `GET /api/queue` | 3 | The current or last queue run: running, limit, claims started, to-do list, summary, and the number waiting |
| `write_todos` | `PUT /api/queue/runs/{run_id}/todos` | 3 | Replaces the run's to-do list |
| `finish_queue_run` | `POST /api/queue/runs/{run_id}/finish` | 3 | Records the summary and ends the run, unless the missed-claim check refuses |
| `end_queue_run` | `POST /api/queue/runs/{run_id}/end` | 3 | Stops a run the queue agent left without finishing, with its error if it raised |

`get_policy_wording` stays for the dashboard and tests; the agent no longer uses it. Claims gain `failed_runs`, and the new tables are `documents` (by section) and `queue_runs`.

---

## Phase 1: The manual, looked up by section, and the new model

**Builds:**

- The seed loads both documents and splits them into numbered sections (`## 9. Repeat claims` becomes section 9), with the text before section 1 kept as section 0, the preamble. `list_sections` and `read_section`, with `404` for an unknown document or section.
- The claim agent's `read_section(document, number)` tool and the new `read` step kind. The system prompt now holds the claim instructions and both tables of contents, not the wording.
- `backend/instructions/claim.md`, from the pilot's instructions plus the manual: look up the benefit's section of the wording, the manual's documents table (5), payout rules (6), interpretation notes (7), story-and-document conflicts (8), repeat claims (9) and meals without receipts (10) as the claim needs them. `get_instructions` returns it as the one set for now.
- `DEFAULT_MODEL` becomes `deepseek/deepseek-v4.1-flash`, still with low reasoning effort unless `MODEL_NAME` is set.
- `docs/SPEC.md`: decisions follow the policy wording and the claims manual, and the manual leaves "Not for now". The pilot's test that no backend code mentions `claims_manual` changes to check only `evals`, since the brief now asks for the manual; this is the requirement changing, not a rule turned off.

**Why first:** the claim agent is what everything else in this build hands work to. Getting what it reads right, and making it cheaper per claim, comes before running many of them.

**Success criteria**

- [x] `npm run seed` loads both documents; `curl -s localhost:8000/api/documents/claims-manual/sections` lists sections 0 to 14 with "9. Repeat claims" among them, and `.../policy-wording/sections` lists 0 to 12.
- [x] `curl -s localhost:8000/api/documents/claims-manual/sections/10` returns the meals section, starting `## 10. Meals without receipts`; section 99 returns `404`, and document `evals` returns `422`, since the route takes only the two document names.
- [x] A stub-model test: the claim agent reads manual section 9 and wording section 3, decides and pays CLM-1001; its steps include "Read claims manual 9. Repeat claims" and "Read policy wording 3. Trip Delay" with kind `read`.
- [x] A test checks the claim agent's system prompt holds the claim instructions and both tables of contents, and does not hold the text of any section, such as the wording's "We pay when your carrier delays you".
- [x] A test checks the default model is `deepseek/deepseek-v4.1-flash` with low reasoning effort, and that `MODEL_NAME` overrides it.
- [x] `grep -rn "evals" backend agent --include=*.py` finds nothing outside the test that checks for it; `grep -n "evals" backend/instructions/*.md` finds nothing.
- [x] `docs/SPEC.md` no longer lists the manual under "Not for now".
- [x] `npm run check:python` passes with coverage at 80% or more.

## Phase 2: Failed runs put right, and claims left for a handler

**Builds:**

- `failed_runs` on claims and the `needs_handler` status.
- `start_claim_run` and `end_claim_run` in the backend, holding the rules in decision 2. The pilot's `runs.finish` and `put_back` move into `end_claim_run`; unpaid decisions are kept, not deleted. `recover()` on startup puts interrupted claims back without counting a failure.
- The claim agent's middleware: `ModelRetryMiddleware` (three tries, backoff, on timeouts, rate limits, connection and 5xx errors), `ToolRetryMiddleware` on `httpx.TransportError`, `ModelCallLimitMiddleware` (25 calls per claim run). The OpenAI client's `max_retries` set to 0.
- `agent.work_claim(claim_id, queue_run_id)`: start the claim run through the API, run a fresh claim agent, end the run through the API with any error, and return the one-line outcome. "Run agent" on a claim page uses it with no queue run.
- The claim instructions: if the claim already has a decision, don't decide it again; pay it if it's an unpaid approval.

**Why now, before the queue agent:** the queue agent's whole job rests on `work_claim` always coming back with an answer and never leaving a claim stuck. Proving that with one claim at a time first keeps Phase 3's tests about planning, not plumbing.

**Success criteria**

- [x] A stub model that raises on CLM-1003: `work_claim` returns a line such as "CLM-1003: failed (RuntimeError: The model is unavailable), back in the queue after 1 of 2 tries"; the claim is `waiting` with `failed_runs` 1 and an error step.
- [x] The same claim failing a second time is `needs_handler`, and the line says it's left for a handler.
- [x] A stub model that approves CLM-1001 for $420.00 and stops without paying: the claim goes back to `waiting` with the decision kept and no payment. A second run whose stub only pays ends `decided` with one payment of $420.00. A stub that tries to record a second decision is refused with `409` and the first decision is unchanged.
- [x] A stub model that raises a retryable error (an `openai.APITimeoutError`) twice and then works: the claim is decided in one run, with no failure counted. (The middleware's wait is set to zero in tests.)
- [x] A stub model that keeps calling `get_claim` stops after 25 model calls, and the run counts as a failure.
- [x] `start_claim_run` refuses a decided claim with `409`; a single run on a `needs_handler` claim is allowed.
- [x] Starting the backend with a claim `in_progress` puts it back to `waiting` with "Interrupted by a restart" and `failed_runs` unchanged.
- [x] `curl -X POST localhost:8000/api/claims/CLM-1001/runs -d '{"queue_run_id": ""}'` then `.../runs/<id>/end -d '{"error": "boom"}'` returns the failure line and leaves the claim `waiting`; the same calls with `curl` match the tests.
- [x] `npm run check:python` passes with coverage at 80% or more.

## Phase 3: The queue agent, its to-do list and the cap

**Builds:**

- The `queue_runs` table (id, limit, started, finished, status, to-do list, summary), `work_queue` with `limit` (a whole number of 1 or more; `409` if a run is going or nothing is waiting), `get_queue`, `write_todos` and `finish_queue_run` with the missed-claim check. `start_claim_run` enforces the run's cap. On startup a queue run left `running` is marked interrupted.
- The queue agent in `agent/queue_agent.py`: `run_queue(queue_run_id)` with four tools, `list_waiting_claims`, `write_todos`, `work_claim` and `finish_run`, plus `ModelRetryMiddleware` and a model-call cap of ten plus five per claim in the limit. If it stops without a summary, or raises, the run ends as "Stopped without a summary" or with the error, and no claim is left in progress.
- `backend/instructions/queue.md`, and `get_instructions` returning both sets.

**Why this approach:** the queue agent only plans and dispatches, so its tools are few and its context holds one line per claim. Everything the brief promises (the cap, retries, no claim missed) is already a backend rule, so a confused queue agent can waste a call but can't break one.

**Success criteria**

- [x] With stub models, a queue run with `limit` 3 works three claims and the other 22 stay `waiting`; the queue agent's attempt to start a fourth claim is refused with "This run's limit of 3 claims is reached".
- [x] The run's to-do list is stored at each `write_todos`: `get_queue` shows it as the stub left it, items with `to_do`, `in_progress`, `done` and `left_for_handler`.
- [x] A run of 3 where the second claim's model raises: the first and third claims are decided, and the run finishes with a summary.
- [x] A run where a claim fails once: the queue agent's `finish_run` is refused, naming that claim; it works the claim again, the claim is decided, and the run finishes.
- [x] A run where a claim fails twice: it ends `needs_handler`, the item is `left_for_handler`, and the run finishes.
- [x] A run of `limit` 5 whose queue agent works only three claims and calls `finish_run` is refused with the waiting claims named; a run that reached its cap may finish with claims still waiting.
- [x] A test checks each claim agent starts fresh: the first prompt for the second claim holds no message from the first.
- [x] `work_queue` with `limit` 0 returns `422`; a second `work_queue` while one runs returns `409`; `run_agent` on one claim still works.
- [x] `curl -s localhost:8000/api/agent/instructions` returns two sets, "Running the queue" and "Working a claim", and `grep -rn "evals" backend/instructions` finds nothing.
- [x] `npm run check:python` passes with coverage at 80% or more.

## Phase 4: The dashboard

**Builds:**

- **The queue page:** "Work the queue" with a "Claims to work" number field, set to the number waiting, so a handler can cap a trial at five. A "This run" card with the to-do list, each item with its status pill and claim link, "N of M claims worked", and the summary once the run ends. It polls every two seconds while a run is going, as now. "Left for a handler" joins the status filters.
- **The claim page:** "What the agent read", the sections from its `read` steps, run by run, with read steps shown in the timeline too. "Failed runs: 1 of 2" beside "Last run failed". "Run agent" also on a claim left for a handler.
- **The instructions page:** both sets, each under its title, still read only.

**Success criteria**

- [x] Vitest tests with mocked API calls: Work the queue posts the number in the field; the to-do list shows each status with its label and color; the summary appears when the run ends; the Left for a handler filter; the sections read on a claim; Run agent on a claim left for a handler; both sets of instructions.
- [x] In the browser (a Playwright script, since the Playwright MCP server isn't connected in this session) after `npm run seed`: the queue shows 25 Waiting, the field reads 25, and the page has no "This run" card yet.
- [x] After a claim is set up with `curl` as having read steps and a decision, its page lists the sections read.
- [x] Screenshots in light and dark mode of the to-do list (on a sample run put straight into the dev database, then reseeded) follow the brand: pastel pills with Ink text, rounded cards, no edge borders.
- [x] `npm run check:ts` passes with coverage at 80% or more.

## Phase 5: End-to-end tests, a live run of five, and handover

**Builds:** Playwright tests for the to-do list (with `get_queue` mocked by `page.route`), the cap field, a claim left for a handler and the sections read, alongside the pilot's tests updated for the changes. `docs/SPEC.md`, `docs/TECH_STACK.md` (two agents, the middleware, the new default model, the two entry points: one named claim, and the queue with a limit) and `docs/STATUS.md` brought up to date.

**Success criteria**

- [x] `npm run e2e` passes, covering the new pieces and the pilot's.
- [x] **Live, five claims, on the default model, in the browser (a Playwright script):** `npm run seed`, `npm run dev`, then Work the queue with 5. The to-do list appears and items move from to do through in progress to done (or left for a handler); five claims leave Waiting and twenty stay Waiting; the run ends with a summary. Each of the five claim pages shows its steps, including "What the agent read". Any approval over $1,000 waits for sign-off.
- [x] `npm run seed` afterwards, so the queue starts fresh.
- [x] `docs/SPEC.md`, `docs/TECH_STACK.md` and `docs/STATUS.md` describe the product as it now is.
- [x] `npm run check` passes, and its results are reported.

## Not in this build

Working claims in parallel (one at a time keeps SQLite and the steps simple, and the brief doesn't ask for speed), a search over the documents, scoring against `data/evals/`, and anything from later briefs, such as durable state or evaluations.
