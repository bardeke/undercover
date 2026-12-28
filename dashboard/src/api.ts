export type Status =
  | "waiting"
  | "in_progress"
  | "waiting_for_sign_off"
  | "decided"
  | "left_for_handler";
export type DecisionKind = "approve" | "decline" | "refer";
export type StepKind =
  "tool_call" | "tool_result" | "message" | "read" | "failed";

export interface Decision {
  decision: DecisionKind;
  payout: number;
  reason: string;
  policy_section: string;
  decided_at: string;
}

export interface Payment {
  amount: number;
  paid_at: string;
}

export interface SignOff {
  handler_id: string;
  handler_name: string;
  signed_off_at: string;
}

export interface ClaimSummary {
  claim_id: string;
  customer_name: string;
  claim_type: string;
  summary: string;
  amount_claimed: number;
  submitted_on: string;
  status: Status;
  failures: number;
  decision: Decision | null;
  payment: Payment | null;
}

export interface Item {
  description: string;
  category: string;
  amount: number;
}

export interface ClaimDocument {
  name: string;
  type: string;
  content: string;
}

export interface Claim extends ClaimSummary {
  policy_id: string;
  customer_id: string;
  incident_date: string;
  incident_location: string;
  story: string;
  items: Item[];
  documents: ClaimDocument[];
  sign_off: SignOff | null;
}

export interface Plan {
  plan: string;
  name: string;
  deductible: number;
}

export interface AddOn {
  add_on: string;
  name: string;
  effect: string;
}

export interface Policy {
  policy_id: string;
  plan: Plan;
  add_ons: AddOn[];
  purchased_on: string;
  sold_through: string;
  trip: {
    destination: string;
    departs_on: string;
    returns_on: string;
    trip_cost: number;
  };
  travelers: string[];
}

export interface PreviousClaim {
  claim_id: string;
  filed_on: string;
  claim_type: string;
  summary: string;
  outcome: string;
  amount_paid: number;
}

export interface ClaimHistory {
  customer_id: string;
  name: string;
  customer_since: string;
  previous_claims: PreviousClaim[];
}

export interface Step {
  step_id: number;
  claim_id: string;
  thread_id: string;
  kind: StepKind;
  text: string;
  created_at: string;
}

export type TodoStatus = "to_do" | "in_progress" | "done" | "left_for_handler";

export interface Todo {
  text: string;
  status: TodoStatus;
}

export interface Run {
  run_id: number;
  cap: number | null;
  started_at: string;
  finished_at: string | null;
  summary: string | null;
  todos: Todo[];
}

export interface Handler {
  handler_id: string;
  name: string;
  role: string;
  can_approve_over_limit: boolean;
}

export interface Instructions {
  queue: string;
  claim: string;
}

const BASE = "/api";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${BASE}${path}`);
  if (!response.ok) {
    throw new Error(`${path} returned ${String(response.status)}`);
  }
  return (await response.json()) as T;
}

// Posts JSON; when the backend refuses, the error carries its reason.
async function postJson<T>(path: string, body: object): Promise<T> {
  const response = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  });
  const data = (await response.json()) as { detail?: unknown };
  if (!response.ok) {
    throw new Error(
      typeof data.detail === "string"
        ? data.detail
        : `${path} returned ${String(response.status)}`,
    );
  }
  return data as T;
}

export function listClaims(): Promise<ClaimSummary[]> {
  return getJson("/claims");
}

export function getClaim(claimId: string): Promise<Claim> {
  return getJson(`/claims/${claimId}`);
}

export function getPolicy(policyId: string): Promise<Policy> {
  return getJson(`/policies/${policyId}`);
}

export function getClaimHistory(customerId: string): Promise<ClaimHistory> {
  return getJson(`/customers/${customerId}/history`);
}

export function listSteps(claimId: string): Promise<Step[]> {
  return getJson(`/claims/${claimId}/steps`);
}

export function listHandlers(): Promise<Handler[]> {
  return getJson("/handlers");
}

export function getInstructions(): Promise<Instructions> {
  return getJson("/instructions");
}

export function getCurrentRun(): Promise<Run | null> {
  return getJson("/runs/current");
}

export function signOffClaim(
  claimId: string,
  handlerId: string,
): Promise<Claim> {
  return postJson(`/claims/${claimId}/sign-off`, { handler_id: handlerId });
}
