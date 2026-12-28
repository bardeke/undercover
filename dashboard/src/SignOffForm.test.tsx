import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import {
  getClaim,
  getClaimHistory,
  getPolicy,
  listHandlers,
  listSteps,
  signOffClaim,
  type Claim,
} from "./api";
import { ClaimPage } from "./ClaimPage";
import { approval, claim, history, policy } from "./fixtures";
import { CLAIM_PAGE, claimPage } from "./paths";

vi.mock("./api");

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

const handlers = [
  {
    handler_id: "HND-01",
    name: "Dana Whitfield",
    role: "",
    can_approve_over_limit: true,
  },
  {
    handler_id: "HND-02",
    name: "Marcus Oyelaran",
    role: "",
    can_approve_over_limit: true,
  },
];

const waiting = claim({ status: "waiting_for_sign_off", decision: approval });
const signedOff = claim({
  status: "decided",
  decision: approval,
  payment: { amount: 1250, paid_at: "2026-12-14T23:45:00+00:00" },
  sign_off: {
    handler_id: "HND-02",
    handler_name: "Marcus Oyelaran",
    signed_off_at: "2026-12-14T23:45:00+00:00",
  },
});

beforeEach(() => {
  vi.mocked(getPolicy).mockResolvedValue(policy);
  vi.mocked(getClaimHistory).mockResolvedValue(history);
  vi.mocked(listSteps).mockResolvedValue([]);
  vi.mocked(listHandlers).mockResolvedValue(handlers);
});

function show(shown: Claim) {
  vi.mocked(getClaim).mockResolvedValue(shown);
  render(
    <MemoryRouter initialEntries={[claimPage("CLM-1001")]}>
      <Routes>
        <Route path={CLAIM_PAGE} element={<ClaimPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

it("signs off a payout as the chosen handler and shows the payment", async () => {
  vi.mocked(signOffClaim).mockResolvedValue(signedOff);
  show(waiting);
  const button = await screen.findByRole("button", {
    name: "Sign off and pay",
  });
  expect(button).toHaveProperty("disabled", true);
  await screen.findByRole("option", { name: "Marcus Oyelaran" });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-02" },
  });
  vi.mocked(getClaim).mockResolvedValue(signedOff);
  fireEvent.click(button);

  expect(
    await screen.findByText(/signed off by Marcus Oyelaran/),
  ).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off and pay" })).toBeNull();
  expect(signOffClaim).toHaveBeenCalledWith("CLM-1001", "HND-02");
});

it("shows why a sign-off was refused", async () => {
  vi.mocked(signOffClaim).mockRejectedValue(
    new Error("CLM-1001 isn't waiting for sign-off"),
  );
  show(waiting);
  await screen.findByRole("option", { name: "Dana Whitfield" });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-01" },
  });
  fireEvent.click(screen.getByRole("button", { name: "Sign off and pay" }));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "CLM-1001 isn't waiting for sign-off",
  );
});

it("offers no sign-off on a claim that isn't waiting for one", async () => {
  show(signedOff);
  await screen.findByText(/signed off by Marcus Oyelaran/);
  expect(screen.queryByRole("form", { name: "Handler sign-off" })).toBeNull();
});
