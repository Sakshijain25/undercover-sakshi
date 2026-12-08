# Status

The pilot is being built from `docs/PLAN.md`. Phases 1 and 2 of 6 are done.

## What's built

- `backend/`: FastAPI on SQLite. The database is `backend/undercover.db` (or the file in `UNDERCOVER_DB`), seeded from `data/` on the first start and by `npm run seed`. It never reads `data/evals/`, the claims manual or `data/security/`.
  - Read operations: `list_claims`, `get_claim`, `get_policy`, `get_customer`, `list_handlers`, `get_policy_wording`, and `health`.
  - Write operations: `record_decision`, `pay_claim`, `sign_off_claim`, `record_step` and `list_steps`.
  - The sign-off rule lives in `pay_claim`: it pays only an approved claim, only its approved payout, only once, and never a payout over the $1,000 approval limit. A payout over the limit is paid by `sign_off_claim`, when a handler signs it off.
- `agent/`: the skeleton's entry point `run(claim_id, thread_id)`, not yet working claims.
- `dashboard/`: the skeleton's page that shows whether the backend is up.
- `e2e/`: one test of that page.

## How to run it

```
uv sync
npm install
npm run seed
npm run dev
```

`npm run seed` rebuilds the database with every claim waiting. `npm run check` runs every check.
