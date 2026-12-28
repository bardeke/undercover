import { vi } from "vitest";
import type { Claim, ClaimHistory, ClaimSummary, Policy } from "./api";

export function summary(overrides: Partial<ClaimSummary> = {}): ClaimSummary {
  return {
    claim_id: "CLM-1001",
    customer_name: "Maya Patel",
    claim_type: "trip_delay",
    summary: "Flight home canceled by the airline",
    amount_claimed: 420,
    submitted_on: "2026-06-24",
    status: "waiting",
    failures: 0,
    decision: null,
    payment: null,
    ...overrides,
  };
}

export function claim(overrides: Partial<Claim> = {}): Claim {
  return {
    ...summary(),
    policy_id: "POL-2001",
    customer_id: "CUS-3001",
    incident_date: "2026-06-18",
    incident_location: "Rome, Italy",
    story: "My flight home from Rome was canceled.",
    items: [
      {
        description: "Airport hotel, one night",
        category: "accommodation",
        amount: 245,
      },
      { description: "Dinner and breakfast", category: "meals", amount: 175 },
    ],
    documents: [
      {
        name: "Cancellation notice",
        type: "carrier_report",
        content: "Flight MA 611 was canceled.",
      },
      {
        name: "Hotel receipt",
        type: "receipt",
        content: "Total paid: $245.00.",
      },
    ],
    sign_off: null,
    ...overrides,
  };
}

export const approval = {
  decision: "approve" as const,
  payout: 1250,
  reason: "The delay was covered. The receipts total $1,250.00.",
  policy_section: "Section 3, Trip Delay",
  decided_at: "2026-12-14T23:41:53+00:00",
};

export const policy: Policy = {
  policy_id: "POL-2001",
  plan: { plan: "premium", name: "UnderCover Premium", deductible: 50 },
  add_ons: [
    { add_on: "electronics_plus", name: "Electronics Plus", effect: "" },
  ],
  purchased_on: "2026-04-22",
  sold_through: "Meridian Air checkout",
  trip: {
    destination: "Rome, Italy",
    departs_on: "2026-06-10",
    returns_on: "2026-06-18",
    trip_cost: 3100,
  },
  travelers: ["Maya Patel"],
};

export const history: ClaimHistory = {
  customer_id: "CUS-3001",
  name: "Maya Patel",
  customer_since: "2023-04-11",
  previous_claims: [
    {
      claim_id: "CLM-0412",
      filed_on: "2024-08-19",
      claim_type: "baggage_delay",
      summary: "Checked bag arrived 30 hours late in Lisbon",
      outcome: "approved",
      amount_paid: 140,
    },
  ],
};

function respond(body: unknown): Response {
  if (body instanceof Response) return body;
  if (body === undefined) return new Response("{}", { status: 404 });
  return Response.json(body);
}

// Stubs fetch with a body, or a whole Response, for each path; any other
// path is a 404.
export function stubApi(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(
    (input: string | URL | Request, init?: RequestInit) => {
      const path = input instanceof Request ? input.url : input.toString();
      return Promise.resolve(
        respond(routes[`${init?.method ?? "GET"} ${path}`] ?? routes[path]),
      );
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
