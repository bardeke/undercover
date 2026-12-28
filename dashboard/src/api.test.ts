import { afterEach, expect, it, vi } from "vitest";
import {
  getClaim,
  getClaimHistory,
  getCurrentRun,
  getInstructions,
  getPolicy,
  listClaims,
  listHandlers,
  listSteps,
  signOffClaim,
} from "./api";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch(response: () => Response) {
  const fetchMock = vi.fn<
    (path: string, init?: RequestInit) => Promise<Response>
  >(() => Promise.resolve(response()));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

it("calls each operation at its path", async () => {
  const fetchMock = stubFetch(() => Response.json({}));
  await listClaims();
  await getClaim("CLM-1001");
  await getPolicy("POL-2001");
  await getClaimHistory("CUS-3001");
  await listSteps("CLM-1001");
  await listHandlers();
  await getInstructions();
  await getCurrentRun();
  expect(fetchMock.mock.calls.map(([path]) => path)).toEqual([
    "/api/claims",
    "/api/claims/CLM-1001",
    "/api/policies/POL-2001",
    "/api/customers/CUS-3001/history",
    "/api/claims/CLM-1001/steps",
    "/api/handlers",
    "/api/instructions",
    "/api/runs/current",
  ]);
});

it("says which path failed", async () => {
  stubFetch(() => new Response("{}", { status: 500 }));
  await expect(getClaim("CLM-1001")).rejects.toThrow(
    "/claims/CLM-1001 returned 500",
  );
});

it("signs off with a POST naming the handler", async () => {
  const fetchMock = stubFetch(() => Response.json({ claim_id: "CLM-1001" }));
  expect(await signOffClaim("CLM-1001", "HND-02")).toEqual({
    claim_id: "CLM-1001",
  });
  expect(fetchMock).toHaveBeenCalledWith("/api/claims/CLM-1001/sign-off", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ handler_id: "HND-02" }),
  });
});

it("passes on the backend's reason when it refuses", async () => {
  stubFetch(() =>
    Response.json(
      { detail: "CLM-1001 isn't waiting for sign-off" },
      { status: 409 },
    ),
  );
  await expect(signOffClaim("CLM-1001", "HND-01")).rejects.toThrow(
    "CLM-1001 isn't waiting for sign-off",
  );
});

it("names the path when a refusal has no reason", async () => {
  stubFetch(() => Response.json({}, { status: 500 }));
  await expect(signOffClaim("CLM-1001", "HND-01")).rejects.toThrow(
    "/claims/CLM-1001/sign-off returned 500",
  );
});
