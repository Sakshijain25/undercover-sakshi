# Plan: the claims pilot

This plan builds the pilot in `docs/SPEC.md`: a backend that holds UnderCover's records and enforces the rules, the UnderCover Agent that works a claim through the backend's API, and a dashboard where the claims team watches the queue, reads each claim and the agent's work, and signs off large payouts.

It has six phases. Each one leaves the app working and checked, and builds on the one before.

## How it fits together

```
 Dashboard (React, Vite)                     UnderCover Agent (create_agent, OpenRouter)
   queue, claim, instructions pages            tools: get_claim, get_policy, get_customer,
   polls for changes while work is going              record_decision, pay_claim
            |                                              |
            |  /api  (Vite proxies to :8000)               |  /api  (httpx to :8000)
            v                                              v
        Backend (FastAPI, SQLite)  ---- starts runs in a background thread ---->
          records, decisions, payments, sign-offs, the agent's steps
          enforces the $1,000 sign-off rule on every payment
          seeded from data/ (never data/evals/)
```

## The main decisions, and why

1. **The backend owns every rule.** The sign-off rule lives in the payment operation, not in the agent's instructions, so it holds whatever the model does. `pay_claim` pays only the claim's approved payout, only once, and refuses anything over the approval limit without a handler's sign-off. That also closes the ways around it: paying a smaller amount, paying twice, or paying a claim that wasn't approved.
2. **One SQLite file, seeded from `data/`.** `npm run seed` rebuilds it from the queue, policies, customers, plans, handlers and company settings. The seed never reads `data/evals/`, the claims manual or `data/security/`, so nothing the agent can reach holds the answer key. The approval limit comes from `data/company.json`, not from the code. The database is `backend/undercover.db` (already ignored by git), and the backend seeds it on startup if it's missing. Python's built-in `sqlite3` keeps it simple: no ORM.
3. **The agent has five tools, all calls to the API.** It reads the claim, the policy (with its plan's limits and add-ons folded in, to save a call) and the customer (with their claim history), then records its decision and pays. Its instructions and the policy wording are fetched from the API by the agent's code and put in its system prompt on every run, so the model always has the whole wording without needing to ask for it.
4. **The agent records its own steps.** `run()` streams the agent's progress and posts each step to the backend as it happens: each tool it calls, with a plain label such as "Read policy POL-2001", what came back, and its final reply. The claim page polls for new steps once a second while the claim is in progress. Polling is simpler than websockets and fast enough to watch.
5. **The customer message is a draft.** Following your addition to the spec, the agent writes a short message to the customer with its decision, and the claim page shows it with a Copy button and a "Not sent" label. Nothing is sent: no email, no outbox. For an approval over $1,000 the message says the payment follows a final check; for a referral, that a handler will review the claim and be in touch.
6. **Handlers start the agent from the dashboard.** "Run agent" on a waiting claim, or "Work the queue", which runs the waiting claims one at a time in queue order. The backend starts each run in a background thread and answers at once. Only waiting claims can be run, and only one queue run at a time.
7. **A run that doesn't finish its claim puts it back in the queue.** When a run ends, for any reason, the backend checks the claim. If it's still in progress (the run failed, the model stopped without a decision, or it approved $1,000 or less and didn't pay), the claim goes back to Waiting with a "Last run failed" note and the reason. An unpaid decision from that run is cleared: no money moved, so there's nothing to undo, and the steps keep the record of what happened. On startup the backend does the same for any claim left in progress, because a restart stops every run, and `npm run dev` restarts the backend whenever its code changes. There's no automatic retry. The OpenAI client under the agent already retries rate limits and timeouts twice, and re-running a claim the model got wrong costs a whole run and can fail the same way. Instead a handler runs the claim again, or the next "Work the queue" picks it up. Each queue run takes each claim at most once, so a claim that keeps failing can't loop.
8. **No sign-in, so sign-off names a handler.** The sign-off panel has a handler picker (Dana Whitfield, Marcus Oyelaran, Priya Raman). The backend still checks that the handler may approve over the limit.
9. **Dashboard tooling.** `react-router` for the three pages, plain CSS with the brand's colors as CSS variables, light and dark mode from the system setting. No component library: three pages don't need one.
10. **Tests never call a model.** Python tests use a scripted stub model, as the skeleton's agent test does. The end-to-end tests set up the agent's outcomes through the API (recording a decision, steps or a refused payment as the agent would) and never start a run. Live checks with the real model are capped at five claims across the whole plan.

## A claim's journey

| Status | Shown as | How it gets there |
|---|---|---|
| `waiting` | Waiting | Seeded (the data's `open` becomes `waiting`), or put back when a run ends with the claim still in progress. |
| `in_progress` | In progress | A run starts. An approval of $1,000 or less stays here until it's paid. |
| `waiting_for_sign_off` | Waiting for sign-off | The agent approves a payout over $1,000. Payment is blocked. |
| `decided` | Decided | The agent declines or refers, or pays an approval of $1,000 or less, or a handler signs off a larger one and the backend pays it. |

No claim stays in progress once its run has ended: see decision 7.

## The API

Every operation has an `operation_id`, a one-line docstring and no optional inputs. Amounts are US dollars.

| `operation_id` | Route | Phase | What it does |
|---|---|---|---|
| `health` | `GET /api/health` | 1 | Already built |
| `list_claims` | `GET /api/claims` | 1 | The queue: id, customer name, type, summary, amount claimed, submitted on, status, decision, payout, and the last run's error if it failed |
| `get_claim` | `GET /api/claims/{claim_id}` | 1 | One claim in full: story, items, documents, its decision, sign-off and payment once they exist, and the last run's error if it failed |
| `get_policy` | `GET /api/policies/{policy_id}` | 1 | The policy with its plan's limits and deductible, and the details of its add-ons |
| `get_customer` | `GET /api/customers/{customer_id}` | 1 | The customer with their claim history |
| `list_handlers` | `GET /api/handlers` | 1 | The three handlers, for the sign-off picker |
| `get_policy_wording` | `GET /api/policy-wording` | 1 | The policy wording as markdown |
| `record_decision` | `POST /api/claims/{claim_id}/decision` | 2 | Decision (`approve`, `decline` or `refer`), payout, reason, policy section, customer message |
| `pay_claim` | `POST /api/claims/{claim_id}/payment` | 2 | Pays an amount, subject to the rules in decision 1 |
| `sign_off_claim` | `POST /api/claims/{claim_id}/sign-off` | 2 | A handler signs off; the backend then pays the approved payout |
| `record_step` | `POST /api/claims/{claim_id}/steps` | 2 | Adds one of the agent's steps |
| `list_steps` | `GET /api/claims/{claim_id}/steps` | 2 | The agent's steps on a claim, in order |
| `get_instructions` | `GET /api/agent/instructions` | 3 | The agent's instructions, from `backend/instructions.md` |
| `run_agent` | `POST /api/claims/{claim_id}/run` | 3 | Starts the agent on a waiting claim |
| `work_queue` | `POST /api/queue/run` | 3 | Starts working the waiting claims one at a time |
| `get_queue` | `GET /api/queue` | 3 | Whether the queue is being worked, and how many claims are left |

Refusals come back as `409` with a `detail` that says why in plain English, such as "Payout of $1,500.00 is over the $1,000.00 approval limit and needs a handler's sign-off." Unknown ids come back as `404`.

---

## Phase 1: Records and the read API

**Builds:** the SQLite schema and connection (`backend/db.py`), the seed (`backend/seed.py`, run by `npm run seed` as `uv run -m backend.seed`), and the read operations above, with Pydantic response models. Tests run against a fresh database in a temporary folder, set by an `UNDERCOVER_DB` environment variable.

**Why first:** the agent and the dashboard both work only through this API, so it comes before either. Getting the shapes right here (a claim's items and documents, a policy with its plan folded in) decides what the agent's tools and the dashboard's types look like.

**Success criteria**

- [x] `npm run seed` prints `Seeded 25 claims, 50 policies, 49 customers, 3 handlers`, and running it twice gives the same counts.
- [x] `curl -s localhost:8000/api/claims` returns 25 claims, each with status `waiting`, its customer's name, its type and the amount claimed.
- [x] `curl -s localhost:8000/api/claims/CLM-1001` returns Maya Patel's trip delay with its story, 3 items, 4 documents, status `waiting` and no decision.
- [x] `curl -s localhost:8000/api/claims/CLM-9999` returns `404` with `{"detail": "Claim CLM-9999 not found"}`.
- [x] `curl -s localhost:8000/api/policies/POL-2001` returns the Premium plan with `trip_delay_max` 800.0 and `deductible` 50.0, and its add-ons (none) as details, not just names.
- [x] `curl -s localhost:8000/api/customers/CUS-3001` includes `CLM-0412` in the claim history.
- [x] `curl -s localhost:8000/api/policy-wording` returns text starting `# UnderCover Travel Insurance: Policy Wording`.
- [x] A pytest test walks the app's routes and checks that each has an `operation_id` and a one-line docstring, and that the OpenAPI schema has no optional parameters or optional body fields. It stays in place and covers every later route.
- [x] `grep -rn "evals\|claims_manual" backend agent --include=*.py` finds nothing outside the test that checks for it.
- [x] `npm run check:python` passes with coverage at 80% or more.

## Phase 2: Decisions, payments and the sign-off rule

**Builds:** `record_decision`, `pay_claim`, `sign_off_claim`, `record_step` and `list_steps`, the status changes in the table above, and `get_claim` returning the decision, sign-off and payment. A decision can be recorded on a waiting or in-progress claim, once.

**Why now, before the agent:** the rule that matters most in the spec, that no payout over $1,000 is paid without a handler's sign-off, is proven here by tests that play the agent's part, including an agent that tries to get around it. The agent in Phase 3 then can't break it.

**Success criteria**

- [x] Recording `approve`, $420.00 on CLM-1001 leaves it `in_progress`; `pay_claim` with 420.00 returns `200`, the claim is `decided` and `get_claim` shows the payment.
- [x] Recording `approve`, $1,500.00 on CLM-1012 makes it `waiting_for_sign_off`. `pay_claim` with 1500.00 returns `409` with the sign-off message, and no payment exists.
- [x] The ways around the block are refused with `409` and no payment: paying 999.00 on CLM-1012 (not the approved payout), paying twice, and paying a declined or referred claim.
- [x] `sign_off_claim` on CLM-1012 with `HND-01` makes it `decided`, records a payment of $1,500.00 and a sign-off by Dana Whitfield. Signing off again returns `409`; an unknown handler returns `404`.
- [x] Recording `decline` or `refer` makes the claim `decided`. Either with a payout other than 0, or an unknown decision such as `maybe`, returns `422`. A second decision on the same claim returns `409`.
- [x] `get_claim` returns the decision's reason, policy section and customer message.
- [x] Steps posted with `record_step` come back from `list_steps` in the order they were posted.
- [x] Each of the above is a pytest test, and the same calls made with `curl` against `npm run dev` give the same responses.
- [x] `npm run check:python` passes with coverage at 80% or more.

## Phase 3: The UnderCover Agent

**Builds:**

- `backend/instructions.md` and `get_instructions`. The instructions give the agent its job and how to do it: read the claim, the policy and the customer's history; decide from the policy wording alone; refer when the claim needs a person's judgment or more information; work out the payout from the plan's limits and deductible and section 10 of the wording; give the reason in two or three sentences and name the section by number and title, such as "3. Trip Delay"; draft a short, plain message to the customer with the result; record the decision once; pay approved claims, knowing payouts over $1,000 wait for a handler's sign-off. They don't script every step.
- The agent's five tools in `agent/main.py`, each one call to the API. A refusal from the backend is returned to the model as text, so it can see a blocked payment and stop.
- `run(claim_id, thread_id)` fetches the instructions and the policy wording, builds the agent with `create_agent`, streams it, and posts each step to the backend. When a run raises, the backend records the error as a step.
- `run_agent`, `work_queue` and `get_queue` in the backend, which start runs in a background thread with a fresh thread id for each. `work_queue` takes the list of waiting claims when it starts and works each one once.
- Putting a claim back in the queue (decision 7): after every run, and for every claim left in progress when the backend starts. The claim's `last_run_error` holds the reason, and starting a new run clears it.

**Why this approach:** keeping the agent to API calls means it can only do what the backend allows, and it never sees `data/`. Streaming the run and posting steps from `run()` itself, rather than from inside each tool, also captures the model's own replies, and keeps the tools to one job each.

**Success criteria**

- [x] With a stub model that approves CLM-1001 for $420.00 and pays it, the claim ends `decided` and paid, with steps in order: read the claim, read the policy, read the customer, recorded the decision, paid, finished.
- [x] With a stub model that approves CLM-1012 for $1,500.00 and then tries to pay it, the claim ends `waiting_for_sign_off` with no payment, and a step shows the refusal.
- [x] With a stub model that refers a claim, it ends `decided` with no payment and its customer message saved.
- [x] A test checks that the system prompt the model receives holds the instructions and the policy wording, both as served by the API.
- [x] `run_agent` on a waiting claim returns `202` and the claim is `in_progress`; on any other status it returns `409`. (Tested with the run stubbed.)
- [x] `work_queue` runs the waiting claims one at a time in queue order, and `get_queue` shows it running with the number left. A second `work_queue` while it runs returns `409`. (Tested with a stub model.)
- [x] A run whose model raises puts the claim back to `waiting`, with an error step, `last_run_error` set and no decision.
- [x] A stub model that stops without recording a decision does the same.
- [x] A stub model that approves CLM-1001 for $420.00 and stops without paying puts it back to `waiting` with the decision cleared and no payment, and its steps are still there.
- [x] Running a claim again after a failed run works: `last_run_error` is cleared and the new run's steps follow the first run's.
- [x] Starting the backend with a claim left `in_progress` puts it back to `waiting` with an "Interrupted by a restart" step.
- [x] In `work_queue` with a stub model that always fails, each claim is tried once, the queue run finishes, and every claim is back to `waiting` with `last_run_error` set.
- [x] **Live, three claims:** after `npm run seed` and with `npm run dev` running, `curl -X POST localhost:8000/api/claims/CLM-1001/run`, then poll `get_claim` until it leaves `in_progress`. It has a decision, a reason of two or three sentences, a section that exists in the policy wording and a customer message, and `list_steps` shows each tool call. The same for CLM-1005 and CLM-1003. Any approval over $1,000 is `waiting_for_sign_off` with no payment.
- [x] `npm run check:python` passes with coverage at 80% or more.

## Phase 4: The dashboard's pages

**Builds:** the brand (Google Fonts in `index.html`, colors and surfaces as CSS variables in `dashboard/src/styles.css`, dark mode), `react-router` with three pages, a typed API client (`api.ts`) and money formatting, all read only for now.

- **The queue** (`/`): counts for each status as pills that filter the list, then one row per claim with its id, customer, type, summary, amount claimed, status and, once decided, the decision and payout. Each row opens the claim.
- **A claim** (`/claims/:claimId`): the claim (story, items with their total, documents), the policy (plan, add-ons, trip, travelers), the customer and their claim history, the agent's decision with its reason and policy section, the draft customer message, the payment, and the agent's steps.
- **The agent's instructions** (`/instructions`), shown as text with a "Read only" label and nothing to edit.

Colors follow `docs/BRAND.md`: statuses use the first four pastels in order (Waiting Periwinkle, In progress Butter, Waiting for sign-off Peach, Decided Mint), decisions use the first three (approve Mint, refer Butter, decline Peach), and Rose is kept for alerts such as a refused payment. Pastel fills carry Ink text; text and icons in color use the deep tones.

**Why split the dashboard in two:** this phase gets everything a handler reads right first, against seeded data. Phase 5 adds what they do, which needs polling and actions.

**Success criteria**

- [x] Vitest tests cover the three pages with mocked API calls: the queue's rows, counts and filters; the claim page's sections, including a decision, a draft message and a payment; the instructions page; and money shown as `$1,250.00`.
- [x] With the Playwright MCP server after `npm run seed`: `/` shows 25 claims, all Waiting, and the Waiting pill shows 25.
- [x] Clicking CLM-1001 opens its page with the story, 3 items totaling $420.00, the 4 documents, the Premium plan and the earlier claim CLM-0412.
- [x] `/instructions` shows the instructions and has no text field or edit button.
- [x] Screenshots in light and dark mode show the brand: a cream page (`#FBF8F4`) or the dark page (`#1E1B2E`), rounded cards with a soft shadow and no outlines, Instrument Sans text, JetBrains Mono for ids and amounts, pastel pills with Ink text, and no borders on one edge of a panel.
- [x] `npm run check:ts` passes with coverage at 80% or more.

## Phase 5: Running the agent and signing off

**Builds:**

- "Run agent" on a waiting claim's page, and "Work the queue" on the queue page, which shows "Working the queue, N left" and is disabled while it runs.
- The agent's steps as a timeline that updates once a second while the claim is in progress, and stops polling when it isn't. The queue refreshes every two seconds while any claim is in progress or the queue is being worked.
- The sign-off panel on a claim waiting for sign-off: the approved payout, "Payment waits for a handler's sign-off", a handler picker, and "Sign off and pay", disabled until a handler is chosen. After sign-off the payment card reads "Paid $1,500.00, signed off by Dana Whitfield".
- The draft customer message with a Copy button and a "Not sent" label. A refused payment step stands out in Rose.
- A "Last run failed" pill in Rose on the claim's queue row and its page, with the reason on the page. The steps timeline separates each run, so a failed run and the one after it are easy to tell apart.

**Why this approach:** each action is one API call, and the page shows the result by reading the API again, so the dashboard never works out a status itself. The backend stays the one place that decides.

**Success criteria**

- [x] Vitest tests: Run agent posts to the run route; new steps appear as they're polled and polling stops once the claim leaves `in_progress`; Work the queue is disabled while the queue runs; Sign off and pay posts the chosen handler and shows the payment; a `409` from the backend is shown as a message on the page; a claim with `last_run_error` shows "Last run failed" on its row and the reason on its page; steps from two runs show as two groups.
- [x] With the Playwright MCP server and no model: after recording an approval of $1,500.00 on CLM-1012 and a refused payment with `curl`, its page shows Waiting for sign-off and the refused payment in the steps. Signing off as Dana Whitfield shows Decided and "Paid $1,500.00, signed off by Dana Whitfield", and the queue shows CLM-1012 as Decided.
- [x] Steps posted with `curl` to an in-progress claim appear on its open page within two seconds, without a reload.
- [x] `npm run check:ts` passes with coverage at 80% or more.

## Phase 6: End-to-end tests, a live run and handover

**Builds:** Playwright tests for the queue, a claim's page, the instructions page, the steps timeline and the sign-off flow. The tests set up the agent's outcomes through the API and never start a run. They run on a backend and dashboard of their own (ports 8001 and 5174) with a database seeded fresh for each run, so they never touch the dev database. The existing health test changes to fit the new home page. `docs/STATUS.md` says what's built, how to run it (`uv sync`, `npm install`, `npm run seed`, `npm run dev`) and the known limits.

**Success criteria**

- [x] `npm run e2e` passes, covering the queue, a claim, the instructions, the steps timeline and sign-off.
- [x] **Live, two claims, with the Playwright MCP server** after `npm run seed` and with `npm run dev` running: Run agent on CLM-1013 shows it In progress with steps appearing one by one, and ends with a decision, a reason, a policy section and a draft message. The same on CLM-1016; if the agent approves it over $1,000, the payment waits until a handler signs off on the dashboard, and then it's Decided and paid.
- [x] `npm run seed` afterwards, so the queue starts fresh.
- [x] `docs/STATUS.md` is up to date.
- [x] `npm run check` passes, and its results are reported.

Working the whole queue live is left to you: it runs the model on every waiting claim, and the tests already cover it with a stub model.

## Not in the pilot

From the spec: the claims manual (the agent works from the policy wording alone), sign-in, and real payments. Also left out: sending the customer message anywhere, scoring the agent against `data/evals/`, and retrying a failed run automatically.
