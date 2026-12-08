# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 to 5 of 6 are done.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/undercover.db` (or the file in `UNDERCOVER_DB`), seeded from `data/` on the first start and by `npm run seed`. It never reads `data/evals/`, the claims manual or `data/security/`.
  - Read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer`, `list_handlers`, `get_policy_wording`, and `health`.
  - Write operations: `record_decision`, `pay_claim`, `sign_off_claim`, `record_step` and `list_steps`.
  - The sign-off rule lives in `pay_claim`: it pays only an approved claim, only its approved payout, only once, and never a payout over the $1,000 approval limit. A payout over the limit is paid by `sign_off_claim`, when a handler signs it off.
  - Running the agent: `run_agent` starts it on a waiting claim and `work_queue` works the waiting claims one at a time; `get_queue` says how far it has got. Runs happen in a background thread in the backend.
  - A run that ends with its claim still in progress (it failed, stopped without a decision, or approved without paying) puts the claim back to waiting, clears any unpaid decision and sets `last_run_error`. On startup the backend does the same for any claim left in progress, since a restart stops every run.
  - The agent's instructions are `backend/instructions.md`, served by `get_instructions`.
- `agent/`: the UnderCover Agent, `run(claim_id, thread_id)`, built with `create_agent`. Its five tools call the backend: `get_claim`, `get_policy`, `get_customer`, `record_decision` and `pay_claim`. Its instructions and the policy wording, both from the backend, are its system prompt. It posts each step to the backend as it goes.
- `dashboard/`: React with `react-router`, in the pastel brand of `docs/BRAND.md`, with light and dark mode:
  - `/`: the queue, with a count for each status that filters the list, and "Work the queue". It refreshes every two seconds while work is going on.
  - `/claims/:claimId`: a claim in full, its policy and customer, the agent's decision, the draft message to the customer (with Copy; it's never sent), the payment, and the agent's steps run by run. "Run agent" starts the agent on a waiting claim, and the steps update every second while it works. A payout over $1,000 shows the sign-off panel: choose a handler, then "Sign off and pay".
  - `/instructions`: the agent's instructions
- `e2e/`: one test, from the skeleton.

## How to run it

```
uv sync
npm install
npm run seed
npm run dev
```

`npm run seed` rebuilds the database with every claim waiting. `npm run check` runs every check.

To run the agent on one claim: `curl -X POST localhost:8000/api/claims/CLM-1001/run`, then follow it with `curl localhost:8000/api/claims/CLM-1001/steps`. It uses `openai/gpt-6-luna` through OpenRouter, or the model in `MODEL_NAME`.
