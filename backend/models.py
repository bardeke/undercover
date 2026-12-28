"""The shapes of the API's requests and responses."""

from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    Field,
    StringConstraints,
    model_validator,
)

Status = Literal[
    "waiting", "in_progress", "waiting_for_sign_off", "decided", "left_for_handler"
]
DecisionKind = Literal["approve", "decline", "refer"]
StepKind = Literal["tool_call", "tool_result", "message", "read", "failed"]
DocumentId = Literal["policy_wording", "claims_manual"]
TodoStatus = Literal["to_do", "in_progress", "done", "left_for_handler"]
Money = Annotated[float, Field(ge=0), AfterValidator(lambda amount: round(amount, 2))]
Words = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class NewStep(BaseModel):
    thread_id: Words
    kind: StepKind
    text: str


class Step(NewStep):
    step_id: int
    claim_id: str
    created_at: str


class NewDecision(BaseModel):
    decision: DecisionKind
    payout: Money
    reason: Words
    policy_section: Words

    @model_validator(mode="after")
    def payout_fits_decision(self) -> Self:
        """Approve needs a payout above zero; decline and refer need zero."""
        if self.decision == "approve" and self.payout == 0:
            raise ValueError("An approval needs a payout above $0.00")
        if self.decision != "approve" and self.payout != 0:
            raise ValueError(f"A decision to {self.decision} needs a payout of 0")
        return self


class NewFailure(BaseModel):
    thread_id: Words
    reason: Words


class NewRun(BaseModel):
    cap: Annotated[int, Field(ge=1)] | None


class Todo(BaseModel):
    text: Words
    status: TodoStatus


class NewTodos(BaseModel):
    todos: list[Todo]


class NewSummary(BaseModel):
    summary: Words


class Run(BaseModel):
    run_id: int
    cap: int | None
    started_at: str
    finished_at: str | None
    summary: str | None
    todos: list[Todo]


class NewPayment(BaseModel):
    amount: Annotated[Money, Field(gt=0)]


class NewSignOff(BaseModel):
    handler_id: str


class Handler(BaseModel):
    handler_id: str
    name: str
    role: str
    can_approve_over_limit: bool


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
    decided_at: str


class SignOff(BaseModel):
    handler_id: str
    handler_name: str
    signed_off_at: str


class Payment(BaseModel):
    amount: float
    paid_at: str


class ClaimSummary(BaseModel):
    claim_id: str
    customer_name: str
    claim_type: str
    summary: str
    amount_claimed: float
    submitted_on: str
    status: Status
    failures: int
    decision: Decision | None
    payment: Payment | None


class Claim(ClaimSummary):
    policy_id: str
    customer_id: str
    incident_date: str
    incident_location: str
    story: str
    items: list[Item]
    documents: list[Document]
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


class AddOn(BaseModel):
    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None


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


class PreviousClaim(BaseModel):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class QueueClaim(BaseModel):
    claim_id: str
    submitted_on: str
    incident_date: str
    claim_type: str
    summary: str
    status: Status


class ClaimHistory(BaseModel):
    customer_id: str
    name: str
    customer_since: str
    previous_claims: list[PreviousClaim]
    claims_in_queue: list[QueueClaim]


class SectionTitle(BaseModel):
    document_id: DocumentId
    number: int
    title: str


class Section(SectionTitle):
    markdown: str


class Contents(BaseModel):
    document_id: DocumentId
    title: str
    version: str
    introduction: str
    sections: list[SectionTitle]


class Text(BaseModel):
    markdown: str
