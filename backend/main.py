"""The UnderCover backend."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from backend import actions, db, queue_runs, runs, store
from backend.models import (
    Claim,
    ClaimRun,
    ClaimSummary,
    Customer,
    DecisionIn,
    DocumentName,
    Handler,
    Instructions,
    Outcome,
    PaymentIn,
    Policy,
    QueueRunIn,
    QueueState,
    RunEnd,
    RunStart,
    Section,
    SectionHeading,
    SignOffIn,
    Step,
    StepIn,
    SummaryIn,
    Text,
    TodosIn,
)
from backend.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Seed the database on the first start, and return unfinished claims."""
    if not db.is_seeded():
        seed()
    runs.recover()
    yield


INSTRUCTIONS = Path(__file__).parent / "instructions"


app = FastAPI(title="UnderCover", lifespan=lifespan)


@app.get("/api/health", operation_id="health")
def health() -> dict[str, str]:
    """Check that the backend is running."""
    return {"status": "ok"}


@app.get("/api/claims", operation_id="list_claims")
def list_claims() -> list[ClaimSummary]:
    """List the claims queue in order, with where each claim stands."""
    with db.connect() as conn:
        return store.list_claims(conn)


@app.get("/api/claims/{claim_id}", operation_id="get_claim")
def get_claim(claim_id: str) -> Claim:
    """Get a claim in full, with its decision, sign-off and payment."""
    with db.connect() as conn:
        return store.get_claim(conn, claim_id)


@app.get("/api/policies/{policy_id}", operation_id="get_policy")
def get_policy(policy_id: str) -> Policy:
    """Get a policy with its plan's limits and deductible, and its add-ons."""
    with db.connect() as conn:
        return store.get_policy(conn, policy_id)


@app.get("/api/customers/{customer_id}", operation_id="get_customer")
def get_customer(customer_id: str) -> Customer:
    """Get a customer with their claim history."""
    with db.connect() as conn:
        return store.get_customer(conn, customer_id)


@app.get("/api/handlers", operation_id="list_handlers")
def list_handlers() -> list[Handler]:
    """List the claims handlers."""
    with db.connect() as conn:
        return store.list_handlers(conn)


@app.get("/api/policy-wording", operation_id="get_policy_wording")
def get_policy_wording() -> Text:
    """Get the policy wording as markdown."""
    with db.connect() as conn:
        return Text(text=store.record(conn, "document", "policy_wording"))


@app.get("/api/documents/{document}/sections", operation_id="list_sections")
def list_sections(document: DocumentName) -> list[SectionHeading]:
    """List the numbered sections of the policy wording or the claims manual."""
    with db.connect() as conn:
        return store.list_sections(conn, document)


@app.get("/api/documents/{document}/sections/{number}", operation_id="read_section")
def read_section(document: DocumentName, number: int) -> Section:
    """Read one numbered section of the policy wording or the claims manual."""
    with db.connect() as conn:
        return store.read_section(conn, document, number)


@app.post("/api/claims/{claim_id}/decision", operation_id="record_decision")
def record_decision(claim_id: str, decision: DecisionIn) -> Claim:
    """Record the decision on a claim: approve, decline or refer, with its payout."""
    with db.connect() as conn:
        actions.record_decision(conn, claim_id, decision)
        return store.get_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/payment", operation_id="pay_claim")
def pay_claim(claim_id: str, payment: PaymentIn) -> Claim:
    """Pay an approved claim its payout; payouts over the limit need a sign-off."""
    with db.connect() as conn:
        actions.pay_claim(conn, claim_id, payment.amount)
        return store.get_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/sign-off", operation_id="sign_off_claim")
def sign_off_claim(claim_id: str, sign_off: SignOffIn) -> Claim:
    """Sign off a payout over the approval limit as a handler, and pay it."""
    with db.connect() as conn:
        actions.sign_off_claim(conn, claim_id, sign_off.handler_id)
        return store.get_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/steps", operation_id="record_step")
def record_step(claim_id: str, step: StepIn) -> Step:
    """Add one of the agent's steps on a claim."""
    with db.connect() as conn:
        return actions.add_step(conn, claim_id, step)


@app.get("/api/claims/{claim_id}/steps", operation_id="list_steps")
def list_steps(claim_id: str) -> list[Step]:
    """List the agent's steps on a claim, in order."""
    with db.connect() as conn:
        return actions.list_steps(conn, claim_id)


def instructions(name: str) -> Instructions:
    """Read one set of the agent's instructions; its title is its first heading."""
    text = (INSTRUCTIONS / f"{name}.md").read_text(encoding="utf-8")
    return Instructions(
        name=name, title=text.splitlines()[0].removeprefix("# "), text=text
    )


@app.get("/api/agent/instructions", operation_id="get_instructions")
def get_instructions() -> list[Instructions]:
    """Get the agent's instructions for running the queue and for working a claim."""
    return [instructions("queue"), instructions("claim")]


@app.post("/api/claims/{claim_id}/run", operation_id="run_agent", status_code=202)
def run_agent(claim_id: str) -> Claim:
    """Start the agent on a waiting claim."""
    runs.run_claim(claim_id)
    with db.connect() as conn:
        return store.get_claim(conn, claim_id)


@app.post("/api/claims/{claim_id}/runs", operation_id="start_claim_run")
def start_claim_run(claim_id: str, run: RunStart) -> ClaimRun:
    """Start a new run of the agent on a claim, and return the run's id."""
    with db.connect() as conn:
        return ClaimRun(run_id=runs.start(conn, claim_id, run.queue_run_id))


@app.post("/api/claims/{claim_id}/runs/{run_id}/end", operation_id="end_claim_run")
def end_claim_run(claim_id: str, run_id: str, end: RunEnd) -> Outcome:
    """End a run on a claim, put the claim right if it failed, and say the outcome."""
    with db.connect() as conn:
        return Outcome(outcome=runs.end(conn, claim_id, run_id, end.error))


@app.post("/api/queue/run", operation_id="work_queue", status_code=202)
def work_queue(queue_run: QueueRunIn) -> QueueState:
    """Start the agent working the queue, up to a limit on the number of claims."""
    runs.start_queue(queue_run.limit)
    return get_queue()


@app.get("/api/queue", operation_id="get_queue")
def get_queue() -> QueueState:
    """Say whether the queue is being worked, with the latest run and its to-do list."""
    with db.connect() as conn:
        return queue_runs.state(conn)


@app.put("/api/queue/runs/{queue_run_id}/todos", operation_id="write_todos")
def write_todos(queue_run_id: str, todos: TodosIn) -> QueueState:
    """Replace the to-do list of a queue run that's going."""
    with db.connect() as conn:
        queue_runs.write_todos(conn, queue_run_id, todos.todos)
        return queue_runs.state(conn)


@app.post("/api/queue/runs/{queue_run_id}/finish", operation_id="finish_queue_run")
def finish_queue_run(queue_run_id: str, summary: SummaryIn) -> QueueState:
    """Finish a queue run with a summary, unless it has missed a waiting claim."""
    with db.connect() as conn:
        queue_runs.finish(conn, queue_run_id, summary.summary)
        return queue_runs.state(conn)


@app.post("/api/queue/runs/{queue_run_id}/end", operation_id="end_queue_run")
def end_queue_run(queue_run_id: str, end: RunEnd) -> QueueState:
    """Stop a queue run that ended without finishing, with its error if it had one."""
    with db.connect() as conn:
        queue_runs.end(conn, queue_run_id, end.error)
        return queue_runs.state(conn)
