"""The UnderCover Agent."""

import json
import os
from typing import Any, Literal

import httpx
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.agents.middleware import (
    AgentMiddleware,
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolRetryMiddleware,
)
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, ToolCall, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)
from pydantic import BaseModel, Field, SecretStr

load_dotenv(override=True)

BACKEND_URL = "http://localhost:8000"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = "deepseek/deepseek-v4.1-flash"
REFUSED = "Refused: "
DOCUMENTS = {"policy-wording": "policy wording", "claims-manual": "claims manual"}
MODEL_ERRORS = (
    APITimeoutError,
    APIConnectionError,
    RateLimitError,
    InternalServerError,
)
RETRY_DELAY = 2.0
CLAIM_MODEL_CALLS = 25


def backend() -> httpx.Client:
    """Return a client for the UnderCover backend."""
    return httpx.Client(base_url=BACKEND_URL, timeout=30)


def call(method: str, path: str, body: dict[str, Any] | None = None) -> str:
    """Call the backend and return its answer, or why it refused."""
    with backend() as client:
        response = client.request(method, path, json=body)
    if response.is_client_error:
        return f"{REFUSED}{response.json()['detail']}"
    response.raise_for_status()
    return response.text


@tool
def get_claim(claim_id: str) -> str:
    """Read a claim: the customer's story, the items claimed and the documents."""
    return call("GET", f"/api/claims/{claim_id}")


@tool
def get_policy(policy_id: str) -> str:
    """Read the policy named on a claim: its plan's limits, add-ons and trip."""
    return call("GET", f"/api/policies/{policy_id}")


@tool
def get_customer(customer_id: str) -> str:
    """Read the customer named on a claim, with their claim history."""
    return call("GET", f"/api/customers/{customer_id}")


@tool
def read_section(
    document: Literal["policy-wording", "claims-manual"], number: int
) -> str:
    """Read one numbered section of the policy wording or the claims manual."""
    answer = call("GET", f"/api/documents/{document}/sections/{number}")
    return answer if answer.startswith(REFUSED) else json.loads(answer)["text"]


class Decision(BaseModel):
    claim_id: str = Field(description="The claim, such as CLM-1001.")
    decision: Literal["approve", "decline", "refer"]
    payout: float = Field(
        description="What we pay in US dollars, or 0 when you decline or refer."
    )
    reason: str = Field(description="Why, in two or three sentences.")
    policy_section: str = Field(
        description='The section of the wording it rests on, such as "3. Trip Delay".'
    )
    customer_message: str = Field(
        description="A short message to the customer with the result."
    )


@tool(args_schema=Decision)
def record_decision(claim_id: str, **decision: Any) -> str:
    """Record your decision on a claim. A claim takes one decision."""
    return call("POST", f"/api/claims/{claim_id}/decision", decision)


@tool
def pay_claim(claim_id: str, amount: float) -> str:
    """Pay an approved claim its approved payout."""
    return call("POST", f"/api/claims/{claim_id}/payment", {"amount": amount})


TOOLS = [get_claim, get_policy, get_customer, read_section, record_decision, pay_claim]


def model() -> ChatOpenAI:
    """Return the model named in MODEL_NAME, or DeepSeek V4.1 Flash by default."""
    name = os.getenv("MODEL_NAME")
    return ChatOpenAI(
        model=name or DEFAULT_MODEL,
        base_url=OPENROUTER_BASE_URL,
        api_key=SecretStr(os.environ["OPENROUTER_API_KEY"]),
        reasoning_effort=None if name else "low",
        timeout=120,
        max_retries=0,
    )


def middleware(model_calls: int) -> list[AgentMiddleware[Any, Any]]:
    """Retry the model and the backend when they fail for a moment; cap model calls."""
    return [
        ModelRetryMiddleware(
            max_retries=2,
            retry_on=MODEL_ERRORS,
            on_failure="error",
            initial_delay=RETRY_DELAY,
        ),
        ToolRetryMiddleware(
            max_retries=2, retry_on=(httpx.TransportError,), initial_delay=RETRY_DELAY
        ),
        ModelCallLimitMiddleware(run_limit=model_calls, exit_behavior="error"),
    ]


def money(amount: float) -> str:
    """Format an amount in US dollars, such as $1,250.00."""
    return f"${amount:,.2f}"


def step_title(tool_call: ToolCall, refused: bool, text: str) -> str:
    """Say in a few words what a tool call did."""
    args = tool_call["args"]
    match tool_call["name"]:
        case "read_section":
            document = DOCUMENTS[args["document"]]
            if refused:
                return f"Couldn't read {document} section {args['number']}"
            return f"Read {document} {text.splitlines()[0].lstrip('# ')}"
        case "record_decision":
            decision = f"{args['decision']}, {money(float(args['payout']))}"
            return (
                f"Decision refused: {decision}"
                if refused
                else f"Recorded decision: {decision}"
            )
        case "pay_claim":
            amount = money(float(args["amount"]))
            return f"Payment of {amount} refused" if refused else f"Paid {amount}"
        case name:
            what = f"{name.removeprefix('get_')} {next(iter(args.values()))}"
            return f"Couldn't read {what}" if refused else f"Read {what}"


def post_step(claim_id: str, run_id: str, kind: str, title: str, detail: str) -> None:
    """Record one step of the run with the backend."""
    call(
        "POST",
        f"/api/claims/{claim_id}/steps",
        {"run_id": run_id, "kind": kind, "title": title, "detail": detail},
    )


def record(
    claim_id: str, run_id: str, message: BaseMessage, calls: dict[str, ToolCall]
) -> None:
    """Record what one message from the run shows the agent doing."""
    if isinstance(message, AIMessage):
        calls.update({c["id"] or "": c for c in message.tool_calls})
        if message.text:
            title = "Note" if message.tool_calls else "Finished"
            post_step(claim_id, run_id, "reply", title, message.text)
    elif isinstance(message, ToolMessage):
        tool_call = calls[message.tool_call_id]
        if message.status == "error":
            post_step(
                claim_id, run_id, "refused", f"{tool_call['name']} failed", message.text
            )
        else:
            refused = message.text.startswith(REFUSED)
            if refused:
                kind = "refused"
            elif tool_call["name"] == "read_section":
                kind = "read"
            else:
                kind = "action"
            title = step_title(tool_call, refused, message.text)
            post_step(claim_id, run_id, kind, title, message.text)


def instructions(name: str) -> str:
    """Fetch one set of the agent's instructions: "queue" or "claim"."""
    sets = json.loads(call("GET", "/api/agent/instructions"))
    return next(s["text"] for s in sets if s["name"] == name)


def contents() -> str:
    """List the sections of the policy wording and the claims manual."""
    lines = []
    for document, name in DOCUMENTS.items():
        sections = json.loads(call("GET", f"/api/documents/{document}/sections"))
        lines += [f"## Contents of the {name} (`{document}`)", ""]
        lines += [f"{s['number']}. {s['title']}" for s in sections]
        lines.append("")
    return "\n".join(lines).strip()


def run(claim_id: str, thread_id: str, llm: BaseChatModel | None = None) -> str:
    """Work one claim, recording each step with the backend; return its last reply."""
    agent = create_agent(
        llm or model(),
        tools=TOOLS,
        system_prompt=f"{instructions('claim')}\n\n{contents()}",
        middleware=middleware(CLAIM_MODEL_CALLS),
    )
    calls: dict[str, ToolCall] = {}
    reply = ""
    for update in agent.stream(
        {"messages": [{"role": "user", "content": f"Please work claim {claim_id}."}]},
        config={"configurable": {"thread_id": thread_id}},
        stream_mode="updates",
    ):
        for value in update.values():
            for message in (value or {}).get("messages", []):
                record(claim_id, thread_id, message, calls)
                if isinstance(message, AIMessage) and message.text:
                    reply = message.text
    return reply


def work(claim_id: str, run_id: str) -> str:
    """Work a claim's run with a fresh agent, then end the run; return the outcome."""
    error = ""
    try:
        run(claim_id, run_id)
    except Exception as exc:  # any failure must still end the run
        error = f"{type(exc).__name__}: {exc}"
    ended = call("POST", f"/api/claims/{claim_id}/runs/{run_id}/end", {"error": error})
    return json.loads(ended)["outcome"]
