# Tech stack

- `backend/`: FastAPI and SQLite. Every API operation has an `operation_id`, a one-line docstring and no optional inputs. Paying a claim is a separate operation that takes the amount.
- `agent/`: two agents built with LangChain's `create_agent` on OpenRouter, with no other agent framework. The queue agent (`agent/queue_agent.py`) runs a queue run of up to a limit on the number of claims: it plans as a to-do list and hands each claim to a fresh claim agent. The claim agent (`agent/main.py`) works one claim, from an entry point that takes a claim id and a thread id. They reach claims, the policy wording and the claims manual (section by section) and their instructions only through the backend's API. LangChain's own middleware retries the model and the backend when they fail for a moment and caps each run's model calls. Both use `deepseek/deepseek-v4.1-flash` with low reasoning effort by default, or the model in the environment variable `MODEL_NAME` if set, such as `openrouter/free`.
- `dashboard/`: React, Vite and TypeScript.
- `e2e/`: Playwright tests.
- `data/`: the business data the backend starts from. The agent never sees `data/evals/`, which holds the answer key.

Python 3.12 with uv, all in the root `pyproject.toml`. Node 26. The OpenRouter key is `OPENROUTER_API_KEY` in `.env`.
