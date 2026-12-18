import httpx2
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from openai import APITimeoutError


class StubModel(GenericFakeChatModel):
    """A chat model that gives scripted replies in place of a real model."""

    prompts: list[str] = []
    conversations: list[list[str]] = []

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.prompts.append(messages[0].text)
        self.conversations.append([m.text for m in messages])
        return super()._generate(messages, stop, run_manager, **kwargs)


class FailingModel(StubModel):
    """A chat model that fails every time it's called."""

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        raise RuntimeError("The model is unavailable")


class FlakyModel(StubModel):
    """A chat model that times out a number of times, then gives its replies."""

    timeouts: int = 0

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        if self.timeouts:
            self.timeouts -= 1
            raise APITimeoutError(
                request=httpx2.Request("POST", "https://openrouter.ai")
            )
        return super()._generate(messages, stop, run_manager, **kwargs)


def script(*steps):
    """Make a stub model that calls each (tool, args) in turn, then replies."""
    *calls, final = steps
    replies = [
        AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": str(i)}])
        for i, (name, args) in enumerate(calls)
    ]
    return StubModel(messages=iter([*replies, AIMessage(content=final)]))


def flaky(timeouts, *steps):
    """Make a stub model that times out, then calls each step as script() does."""
    return FlakyModel(messages=script(*steps).messages, timeouts=timeouts)


def looping(times):
    """Make a stub model that reads the same claim over and over."""
    return script(*[("get_claim", {"claim_id": "CLM-1001"})] * times, "Done.")


def failing():
    return FailingModel(messages=iter([]))


def decision(claim_id, decision, payout):
    return (
        "record_decision",
        {
            "claim_id": claim_id,
            "decision": decision,
            "payout": payout,
            "reason": "The reason.",
            "policy_section": "3. Trip Delay",
            "customer_message": "Dear Maya, we've approved your claim.",
        },
    )


APPROVE_AND_PAY = [
    ("get_claim", {"claim_id": "CLM-1001"}),
    ("get_policy", {"policy_id": "POL-2001"}),
    ("get_customer", {"customer_id": "CUS-3001"}),
    decision("CLM-1001", "approve", 420),
    ("pay_claim", {"claim_id": "CLM-1001", "amount": 420}),
    "Approved and paid $420.00.",
]
