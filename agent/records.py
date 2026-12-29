"""The backend's records, as the agent reads them: a mirror of `backend/models.py`.

A record refuses a field it doesn't know. A field added to the backend fails the
agent's tests until it's added here, rather than being dropped before the model
sees it.
"""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Status(StrEnum):
    WAITING = "waiting"
    IN_PROGRESS = "in_progress"
    WAITING_FOR_SIGN_OFF = "waiting_for_sign_off"
    DECIDED = "decided"
    LEFT_FOR_HANDLER = "left_for_handler"


class DecisionKind(StrEnum):
    APPROVE = "approve"
    DECLINE = "decline"
    REFER = "refer"


class StepKind(StrEnum):
    TOOL_CALL = "tool_call"
    TOOL_RESULT = "tool_result"
    MESSAGE = "message"
    READ = "read"
    FAILED = "failed"


class DocumentId(StrEnum):
    POLICY_WORDING = "policy_wording"
    CLAIMS_MANUAL = "claims_manual"


class TodoStatus(StrEnum):
    TO_DO = "to_do"
    IN_PROGRESS = "in_progress"
    DONE = "done"
    LEFT_FOR_HANDLER = "left_for_handler"


class Step(Record):
    step_id: int
    claim_id: str
    thread_id: str
    kind: StepKind
    text: str
    created_at: str


class Todo(Record):
    text: str
    status: TodoStatus


class Run(Record):
    run_id: int
    cap: int | None
    started_at: str
    finished_at: str | None
    summary: str | None
    todos: list[Todo]


class Item(Record):
    description: str
    category: str
    amount: float


class Document(Record):
    name: str
    type: str
    content: str


class Decision(Record):
    decision: DecisionKind
    payout: float
    reason: str
    policy_section: str
    decided_at: str


class SignOff(Record):
    handler_id: str
    handler_name: str
    signed_off_at: str


class Payment(Record):
    amount: float
    paid_at: str


class ClaimSummary(Record):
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


class Plan(Record):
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


class AddOn(Record):
    add_on: str
    name: str
    effect: str
    electronics_per_item_limit: float | None


class Trip(Record):
    destination: str
    departs_on: str
    returns_on: str
    trip_cost: float


class Policy(Record):
    policy_id: str
    customer_id: str
    plan: Plan
    add_ons: list[AddOn]
    purchased_on: str
    sold_through: str
    trip: Trip
    travelers: list[str]
    status: str


class PreviousClaim(Record):
    claim_id: str
    filed_on: str
    incident_date: str
    claim_type: str
    summary: str
    outcome: str
    amount_paid: float


class QueueClaim(Record):
    claim_id: str
    submitted_on: str
    incident_date: str
    claim_type: str
    summary: str
    status: Status


class ClaimHistory(Record):
    customer_id: str
    name: str
    customer_since: str
    previous_claims: list[PreviousClaim]
    claims_in_queue: list[QueueClaim]


class SectionTitle(Record):
    document_id: DocumentId
    number: int
    title: str


class Section(SectionTitle):
    markdown: str


class Contents(Record):
    document_id: DocumentId
    title: str
    version: str
    introduction: str
    sections: list[SectionTitle]


class Instructions(Record):
    queue: str
    claim: str
