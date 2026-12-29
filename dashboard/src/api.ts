import type { Components } from "./schema";

// The backend's models, generated from its OpenAPI schema by `npm run types`.
type Schemas = Components["schemas"];
export type Status = Schemas["Status"];
export type DecisionKind = Schemas["DecisionKind"];
export type TodoStatus = Schemas["TodoStatus"];
export type Decision = Schemas["Decision"];
export type ClaimSummary = Schemas["ClaimSummary"];
export type Claim = Schemas["Claim"];
export type Policy = Schemas["Policy"];
export type ClaimHistory = Schemas["ClaimHistory"];
export type Step = Schemas["Step"];
export type Run = Schemas["Run"];
export type Handler = Schemas["Handler"];
export type Instructions = Schemas["Instructions"];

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
