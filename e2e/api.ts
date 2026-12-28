import type { APIRequestContext } from "@playwright/test";

// Each test that changes a claim uses its own claim, so the tests can run in
// parallel on one database. Only e2e/run.spec.ts starts runs. Claims no test changes: CLM-1001, CLM-1024, CLM-1025.
// Claims in use: CLM-1012, CLM-1013, CLM-1014, CLM-1015, CLM-1016, CLM-1019,
// CLM-1020.

async function post(request: APIRequestContext, path: string, data?: object) {
  const response = await request.post(path, { data });
  if (!response.ok()) {
    throw new Error(`${path} returned ${String(response.status())}`);
  }
}

export async function start(request: APIRequestContext, claimId: string) {
  await post(request, `/api/claims/${claimId}/start`);
}

export async function decide(
  request: APIRequestContext,
  claimId: string,
  decision: { decision: string; payout: number },
) {
  await post(request, `/api/claims/${claimId}/decision`, {
    ...decision,
    reason: `The ${decision.decision} reason for ${claimId}.`,
    policy_section: "Section 3, Trip Delay",
  });
}

export async function pay(
  request: APIRequestContext,
  claimId: string,
  amount: number,
) {
  await post(request, `/api/claims/${claimId}/payment`, { amount });
}

export async function fail(
  request: APIRequestContext,
  claimId: string,
  reason: string,
) {
  await post(request, `/api/claims/${claimId}/failure`, {
    thread_id: "e2e",
    reason,
  });
}

export async function step(
  request: APIRequestContext,
  claimId: string,
  text: string,
  kind = "message",
) {
  await post(request, `/api/claims/${claimId}/steps`, {
    thread_id: "e2e",
    kind,
    text,
  });
}

export async function startRun(request: APIRequestContext, cap: number) {
  const response = await request.post("/api/runs", { data: { cap } });
  return ((await response.json()) as { run_id: number }).run_id;
}

export async function writeTodos(
  request: APIRequestContext,
  runId: number,
  todos: { text: string; status: string }[],
) {
  await request.put(`/api/runs/${String(runId)}/todos`, { data: { todos } });
}
