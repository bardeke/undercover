import type { APIRequestContext } from "@playwright/test";

// The backend operations the tests use, one function each, through the
// dashboard's proxy. Each test that changes a claim uses its own claim, so the
// tests can run in parallel on one database, and only e2e/run.spec.ts starts runs.
// Claims no test changes: CLM-1001, CLM-1024, CLM-1025.
// Claims in use: CLM-1012, CLM-1013, CLM-1014, CLM-1015, CLM-1016, CLM-1019,
// CLM-1020.

const BASE = "/api";

async function send<T>(
  request: APIRequestContext,
  method: "GET" | "POST" | "PUT",
  path: string,
  data?: object,
): Promise<T> {
  const response = await request.fetch(`${BASE}${path}`, { method, data });
  if (!response.ok()) {
    throw new Error(`${path} returned ${String(response.status())}`);
  }
  return (await response.json()) as T;
}

export function getClaim<T>(request: APIRequestContext, claimId: string) {
  return send<T>(request, "GET", `/claims/${claimId}`);
}

export function getInstructions(request: APIRequestContext) {
  return send<{ queue: string; claim: string }>(
    request,
    "GET",
    "/instructions",
  );
}

export function startClaim(request: APIRequestContext, claimId: string) {
  return send(request, "POST", `/claims/${claimId}/start`);
}

export function recordDecision(
  request: APIRequestContext,
  claimId: string,
  decision: { decision: string; payout: number },
) {
  return send(request, "POST", `/claims/${claimId}/decision`, {
    ...decision,
    reason: `The ${decision.decision} reason for ${claimId}.`,
    policy_section: "Section 3, Trip Delay",
  });
}

export function payClaim(
  request: APIRequestContext,
  claimId: string,
  amount: number,
) {
  return send(request, "POST", `/claims/${claimId}/payment`, { amount });
}

export function recordStep(
  request: APIRequestContext,
  claimId: string,
  text: string,
  kind = "message",
) {
  return send(request, "POST", `/claims/${claimId}/steps`, {
    thread_id: "e2e",
    kind,
    text,
  });
}

export function failClaim(
  request: APIRequestContext,
  claimId: string,
  reason: string,
) {
  return send(request, "POST", `/claims/${claimId}/failure`, {
    thread_id: "e2e",
    reason,
  });
}

export async function startRun(request: APIRequestContext, cap: number) {
  const run = await send<{ run_id: number }>(request, "POST", "/runs", { cap });
  return run.run_id;
}

export function writeTodos(
  request: APIRequestContext,
  runId: number,
  todos: { text: string; status: string }[],
) {
  return send(request, "PUT", `/runs/${String(runId)}/todos`, { todos });
}

export function finishRun(
  request: APIRequestContext,
  runId: number,
  summary: string,
) {
  return send(request, "POST", `/runs/${String(runId)}/finish`, { summary });
}
