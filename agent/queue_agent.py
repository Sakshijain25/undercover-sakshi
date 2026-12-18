"""The queue agent: plans a run, hands each claim to a fresh claim agent, sums up."""

import json
from typing import Literal

from langchain.agents import create_agent
from langchain_core.language_models import BaseChatModel
from langchain_core.tools import BaseTool, tool
from pydantic import BaseModel, Field

from agent.main import REFUSED, call, instructions, middleware, model, work

QUEUE_MODEL_CALLS = 10
MODEL_CALLS_PER_CLAIM = 5
WAITING_FIELDS = [
    "claim_id",
    "claim_type",
    "summary",
    "amount_claimed",
    "submitted_on",
    "failed_runs",
]


class Todo(BaseModel):
    content: str = Field(description='What to do, such as "Work CLM-1001".')
    claim_id: str = Field(description='The claim it\'s about, or "" if none.')
    status: Literal["to_do", "in_progress", "done", "left_for_handler"]


@tool
def list_waiting_claims() -> str:
    """List the waiting claims: type, summary, amount, filing date and failed runs."""
    claims = json.loads(call("GET", "/api/claims"))
    return json.dumps(
        [
            {field: c[field] for field in WAITING_FIELDS}
            for c in claims
            if c["status"] == "waiting"
        ]
    )


def queue_tools(queue_run_id: str) -> list[BaseTool]:
    """Make the queue agent's tools for one queue run."""
    path = f"/api/queue/runs/{queue_run_id}"

    @tool
    def write_todos(todos: list[Todo]) -> str:
        """Replace your to-do list with this one: every item, each with its status."""
        body = {"todos": [t.model_dump() for t in todos]}
        answer = call("PUT", f"{path}/todos", body)
        return answer if answer.startswith(REFUSED) else "Saved your to-do list."

    @tool
    def work_claim(claim_id: str) -> str:
        """Hand a claim to a fresh claim agent to decide; get its outcome in a line."""
        started = call(
            "POST", f"/api/claims/{claim_id}/runs", {"queue_run_id": queue_run_id}
        )
        if started.startswith(REFUSED):
            return started
        return work(claim_id, json.loads(started)["run_id"])

    @tool
    def finish_run(summary: str) -> str:
        """Finish the run with a short summary for the claims handlers."""
        answer = call("POST", f"{path}/finish", {"summary": summary})
        return answer if answer.startswith(REFUSED) else "The run is finished."

    return [list_waiting_claims, write_todos, work_claim, finish_run]


def run_queue(queue_run_id: str, llm: BaseChatModel | None = None) -> None:
    """Work the queue up to the run's limit, then make sure the run has ended."""
    limit = json.loads(call("GET", "/api/queue"))["run"]["limit"]
    error = ""
    try:
        agent = create_agent(
            llm or model(),
            tools=queue_tools(queue_run_id),
            system_prompt=instructions("queue"),
            middleware=middleware(QUEUE_MODEL_CALLS + MODEL_CALLS_PER_CLAIM * limit),
        )
        task = f"Please work the queue. This run may work up to {limit} claims."
        agent.invoke({"messages": [{"role": "user", "content": task}]})
    except Exception as exc:  # whatever happens, the run must end
        error = f"{type(exc).__name__}: {exc}"
    call("POST", f"/api/queue/runs/{queue_run_id}/end", {"error": error})
