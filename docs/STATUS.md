# Status

The claims pilot from `docs/PLAN.md` is built: all six phases are done. The agent's harness from `docs/PLAN_HARNESS.md` is built: all five phases are done. A live run of five claims on DeepSeek V4.1 Flash worked them in under two minutes, with the to-do list and summary on the dashboard.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/undercover.db` (or the file in `UNDERCOVER_DB`), seeded from `data/` on the first start and by `npm run seed`. It never reads `data/evals/` or `data/security/`.
  - Read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer`, `list_handlers`, `get_policy_wording`, `list_sections`, `read_section`, `get_instructions` (both sets), `list_steps`, `get_queue` and `health`.
  - Write operations: `record_decision`, `pay_claim`, `sign_off_claim`, `record_step`, `start_claim_run`, `end_claim_run`, `write_todos`, `finish_queue_run` and `end_queue_run`.
  - The sign-off rule lives in `pay_claim`: it pays only an approved claim, only its approved payout, only once, and never a payout over the $1,000 approval limit. A payout over the limit is paid by `sign_off_claim`, when a handler signs it off.
  - Running the agent: `run_agent` starts the claim agent on one claim, and `work_queue` starts the queue agent on a run of up to `limit` claims. Runs happen in a background thread in the backend.
  - Queue runs (`backend/queue_runs.py`) hold the run's limit, the claims it has started, the agent's to-do list and its summary. The backend refuses to start a claim past the limit, and refuses `finish_queue_run` while a claim the run should still work is waiting: one it tried that went back in the queue, or any waiting claim while it's under its limit. A run the agent leaves without finishing is stopped by `end_queue_run`; a restart stops a run that was going.
  - Each run on a claim is started by `start_claim_run` and ended by `end_claim_run`, which returns its outcome in one line. A run that ends with its claim still in progress (it failed, stopped without a decision, or approved without paying) has failed: the claim goes back to waiting with `failed_runs` counted and `last_run_error` set, or, on its second failure, to `needs_handler` (left for a handler). A decision recorded before the failure is kept, so the next try only pays it. On startup the backend puts any claim left in progress back to waiting without counting a failure, since a restart stops every run. "Run agent" works on a waiting claim or one left for a handler.
- `agent/queue_agent.py`: the queue agent, `run_queue(queue_run_id)`, with the instructions in `backend/instructions/queue.md` and four tools: `list_waiting_claims`, `write_todos`, `work_claim` (a fresh claim agent for one claim, returning its outcome in a line) and `finish_run`. It may make ten model calls plus five for each claim in its limit.
- `agent/main.py`: the claim agent, `run(claim_id, thread_id)`, built with `create_agent` on OpenRouter (`deepseek/deepseek-v4.1-flash` with low reasoning effort, or the model in `MODEL_NAME`). Its six tools call the backend: `get_claim`, `get_policy`, `get_customer`, `read_section`, `record_decision` and `pay_claim`. Its system prompt is its instructions, `backend/instructions/claim.md`, and the contents of the policy wording and the claims manual, all fetched from the backend; it reads the sections it needs with `read_section`, each one a step of kind `read`. It posts each step to the backend as it goes. Its middleware retries the model on timeouts, rate limits, connection and server errors (three tries), retries a tool when the backend can't be reached, and ends a run after 25 model calls. `work(claim_id, run_id)` runs a fresh agent on a started run, catches any failure and ends the run through the API.
- The policy wording and the claims manual are seeded by numbered section; `list_sections` and `read_section` serve them.
- `dashboard/`: React with `react-router`, in the pastel brand of `docs/BRAND.md`, with light and dark mode:
  - `/`: the queue, with a count for each status (including Left for a handler) that filters the list, a "Claims to work" field (set to the number waiting) and "Work the queue". "This run" shows the queue agent's to-do list for the current or last run, each item with its status, how many claims it has worked, and its summary once it ends. It refreshes every two seconds while work is going on.
  - `/claims/:claimId`: a claim in full, its policy and customer, the agent's decision, the draft message to the customer (with Copy; it's never sent), the payment, and the agent's steps run by run. "What the agent read" lists the sections of the wording and the manual it read, run by run. "Run agent" starts the agent on a claim that's waiting or left for a handler, and the steps update every second while it works. A failed run shows its reason and the failed runs so far. A payout over $1,000 shows the sign-off panel: choose a handler, then "Sign off and pay".
  - `/instructions`: both sets of the agent's instructions, read only.
- `e2e/`: Playwright tests of the queue, a claim, both sets of instructions, the steps timeline, sign-off, the queue agent's to-do list and summary, the "Claims to work" field, a claim left for a handler and the sections the agent read. They run their own backend on port 8001 and dashboard on port 5174, with a database of their own (`e2e/undercover.db`) seeded fresh each run, and never start the agent: the to-do list and starting a queue run are mocked in the browser.

## How to run it

```
uv sync
npm install
npm run seed
npm run dev
```

Then open http://localhost:5173. `npm run seed` rebuilds the database with every claim waiting. `npm run check` runs every check.

Each agent run calls the model in `MODEL_NAME`, or DeepSeek V4.1 Flash, with `OPENROUTER_API_KEY` from `.env`. "Work the queue" runs it on every waiting claim, one claim agent at a time.

## Known limits

- Runs live in the backend's process, so restarting the backend, including `npm run dev` reloading after a change to `backend/`, stops them. Their claims go back to waiting, without counting a failure, and a queue run that was going is stopped.
- The queue agent works one claim at a time.
- The project needs Node 22 or later (see `package.json`). If `npm run e2e` stops with `ENOSPC: System limit for number of file watchers reached`, the machine is out of file watchers: close other dev servers or run it with `CHOKIDAR_USEPOLLING=1`.
- Sign-off picks a handler by name, since the pilot has no sign-in.
- Nothing scores the agent against the handlers' decisions in `data/evals/` yet.
