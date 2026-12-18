"""The shapes of what the API takes and returns."""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, model_validator

Status = Literal[
    "waiting", "in_progress", "waiting_for_sign_off", "decided", "needs_handler"
]
DecisionKind = Literal["approve", "decline", "refer"]
StepKind = Literal["action", "read", "refused", "reply", "error"]
DocumentName = Literal["policy-wording", "claims-manual"]


class Item(BaseModel):
    description: str
    category: str
    amount: float


class Document(BaseModel):
    name: str
    type: str
    content: str


class Decision(BaseModel):
    decision: DecisionKind
    payout: float
    reason: str
    policy_section: str
    customer_message: str
    decided_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str


class SignOff(BaseModel):
    handler_id: str
    handler_name: str
    signed_off_at: str


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    amount_claimed: float
    submitted_on: str
    status: Status
    decision: DecisionKind | None
    payout: float | None
    last_run_error: str | None
    failed_runs: int


class Claim(BaseModel):
    claim_id: str
    policy_id: str
    customer_id: str
    customer_name: str
    claim_type: str
    submitted_on: str
    incident_date: str
    incident_location: str
    summary: str
    story: str
    items: list[Item]
    documents: list[Document]
    amount_claimed: float
    status: Status
    last_run_error: str | None
    failed_runs: int
    decision: Decision | None
    payment: Payment | None
    sign_off: SignOff | None


class Plan(BaseModel):
    plan: str
    name: str
    trip_cancellation_max: float
    trip_delay_waiting_hours: int
    trip_delay_max: float
    baggage_delay_waiting_hours: int
    baggage_delay_max: float
    baggage_max: float
    per_item_limit: float
    passport_max: float
    emergency_medical_max: float
    deductible: float
    deductible_applies_to: list[str]


class AddOn(BaseModel):
    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None = None


class Trip(BaseModel):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(BaseModel):
    policy_id: str
    customer_id: str
    plan: Plan
    add_ons: list[AddOn]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class Address(BaseModel):
    street: str
    city: str
    state: str
    zip: str


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class Customer(BaseModel):
    customer_id: str
    name: str
    email: str
    phone: str
    date_of_birth: str
    address: Address
    customer_since: str
    previous_claims: list[PreviousClaim]


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    email: str
    can_approve_over_limit: bool


class Text(BaseModel):
    text: str


class SectionHeading(BaseModel):
    document: DocumentName
    number: int
    title: str


class Section(SectionHeading):
    text: str


NonEmpty = Annotated[str, Field(min_length=1)]
Amount = Annotated[float, Field(ge=0)]


class DecisionIn(BaseModel):
    decision: DecisionKind
    payout: Amount
    reason: NonEmpty
    policy_section: NonEmpty
    customer_message: NonEmpty

    @model_validator(mode="after")
    def only_approvals_pay(self) -> Self:
        """Check that a declined or referred claim pays nothing."""
        if self.decision != "approve" and self.payout != 0:
            raise ValueError("A declined or referred claim has a payout of 0")
        return self


class PaymentIn(BaseModel):
    amount: Amount


class SignOffIn(BaseModel):
    handler_id: str


class StepIn(BaseModel):
    run_id: str
    kind: StepKind
    title: str
    detail: str


class Step(StepIn):
    step_id: int
    claim_id: str
    created_at: str


class RunStart(BaseModel):
    queue_run_id: str = Field(description='The queue run it belongs to, or "".')


class ClaimRun(BaseModel):
    run_id: str


class RunEnd(BaseModel):
    error: str = Field(description='Why the run failed, or "" if it didn\'t raise.')


class Outcome(BaseModel):
    outcome: str


TodoStatus = Literal["to_do", "in_progress", "done", "left_for_handler"]
QueueRunStatus = Literal["running", "finished", "stopped"]


class Todo(BaseModel):
    content: NonEmpty
    claim_id: str = Field(description='The claim it\'s about, or "".')
    status: TodoStatus


class TodosIn(BaseModel):
    todos: list[Todo]


class QueueRunIn(BaseModel):
    limit: Annotated[int, Field(ge=1, description="The most claims the run works.")]


class SummaryIn(BaseModel):
    summary: NonEmpty


class QueueRun(BaseModel):
    queue_run_id: str
    status: QueueRunStatus
    limit: int
    claims_worked: int
    todos: list[Todo]
    summary: str | None
    started_at: str
    finished_at: str | None


class QueueState(BaseModel):
    running: bool
    waiting: int
    run: QueueRun | None


class Instructions(BaseModel):
    name: str
    title: str
    text: str
