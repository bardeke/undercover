import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  getClaim,
  getClaimHistory,
  getPolicy,
  listHandlers,
  listSteps,
  type Claim,
} from "./api";
import { ClaimPage } from "./ClaimPage";
import { approval, claim, history, policy } from "./fixtures";
import { CLAIM_PAGE, claimPage } from "./paths";

vi.mock("./api");

beforeEach(() => {
  vi.mocked(getPolicy).mockResolvedValue(policy);
  vi.mocked(getClaimHistory).mockResolvedValue(history);
  vi.mocked(listSteps).mockResolvedValue([]);
  vi.mocked(listHandlers).mockResolvedValue([]);
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

function open(claimId: string) {
  render(
    <MemoryRouter initialEntries={[claimPage(claimId)]}>
      <Routes>
        <Route path={CLAIM_PAGE} element={<ClaimPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

function show(shown: Claim) {
  vi.mocked(getClaim).mockResolvedValue(shown);
  open(shown.claim_id);
}

async function section(name: string) {
  return within(await screen.findByRole("region", { name }));
}

it("shows the claim in full", async () => {
  show(claim());
  expect(
    await screen.findByText("My flight home from Rome was canceled."),
  ).toBeDefined();
  expect(
    screen.getByRole("heading", { name: "CLM-1001 Waiting" }),
  ).toBeDefined();
  const details = await section("The claim");
  expect(details.getByText("Airport hotel, one night")).toBeDefined();
  expect(details.getByText("Accommodation")).toBeDefined();
  expect(details.getByText("$245.00")).toBeDefined();
  expect(details.getByText("Total claimed")).toBeDefined();
  expect(
    details.getByRole("heading", { name: "Cancellation notice" }),
  ).toBeDefined();
  expect(details.getByText("Flight MA 611 was canceled.")).toBeDefined();
});

it("shows the policy and the customer's earlier claims", async () => {
  show(claim());
  const policyPanel = await section("The policy");
  expect(policyPanel.getByText("UnderCover Premium")).toBeDefined();
  expect(policyPanel.getByText("Electronics Plus")).toBeDefined();
  expect(policyPanel.getByText("$3,100.00")).toBeDefined();
  expect(policyPanel.getByText("Jun 10, 2026 to Jun 18, 2026")).toBeDefined();
  const earlier = await section("Earlier claims");
  expect(
    earlier.getByText("Checked bag arrived 30 hours late in Lisbon"),
  ).toBeDefined();
  expect(earlier.getByText("$140.00")).toBeDefined();
});

it("says when the customer has no earlier claims", async () => {
  vi.mocked(getClaimHistory).mockResolvedValue({
    ...history,
    previous_claims: [],
  });
  show(claim());
  const earlier = await section("Earlier claims");
  expect(earlier.getByText("No earlier claims.")).toBeDefined();
});

it("says when there is no decision yet", async () => {
  show(claim());
  const decision = await section("The agent's decision");
  expect(decision.getByText("No decision yet.")).toBeDefined();
});

it("shows a paid approval with its reasons", async () => {
  show(
    claim({
      status: "decided",
      decision: { ...approval, payout: 420 },
      payment: { amount: 420, paid_at: "2026-12-14T23:41:53+00:00" },
    }),
  );
  const decision = await section("The agent's decision");
  expect(decision.getByText("Approve")).toBeDefined();
  expect(decision.getAllByText("$420.00")).toHaveLength(2);
  expect(decision.getByText(approval.reason)).toBeDefined();
  expect(decision.getByText("Section 3, Trip Delay")).toBeDefined();
  expect(decision.getByText(/^Paid/)).toBeDefined();
});

it("shows who signed off a payout", async () => {
  show(
    claim({
      status: "decided",
      decision: approval,
      payment: { amount: 1250, paid_at: "2026-12-14T23:45:00+00:00" },
      sign_off: {
        handler_id: "HND-01",
        handler_name: "Dana Whitfield",
        signed_off_at: "2026-12-14T23:45:00+00:00",
      },
    }),
  );
  const decision = await section("The agent's decision");
  expect(decision.getByText(/signed off by Dana Whitfield/)).toBeDefined();
});

it("shows an approval waiting for sign-off", async () => {
  show(claim({ status: "waiting_for_sign_off", decision: approval }));
  const decision = await section("The agent's decision");
  expect(
    decision.getByText("The payment waits for a handler's sign-off."),
  ).toBeDefined();
});

it("shows an approval the agent didn't pay", async () => {
  show(
    claim({ status: "in_progress", decision: { ...approval, payout: 420 } }),
  );
  const decision = await section("The agent's decision");
  expect(decision.getByText("Not paid.")).toBeDefined();
});

it("highlights a referral and shows no payment", async () => {
  show(
    claim({
      status: "decided",
      decision: { ...approval, decision: "refer", payout: 0 },
    }),
  );
  const decision = await section("The agent's decision");
  expect(decision.getByText("Refer").className).toBe("badge refer");
  expect(decision.queryByText(/Paid|Not paid/)).toBeNull();
});

it("says when the claim can't be loaded", async () => {
  vi.mocked(getClaim).mockRejectedValue(new Error("Not found"));
  open("CLM-9999");
  expect(await screen.findByText("Can't load CLM-9999.")).toBeDefined();
});
