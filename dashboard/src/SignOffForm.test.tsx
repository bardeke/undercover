import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import type { Claim } from "./api";
import { ClaimPage } from "./ClaimPage";
import { approval, claim, history, policy, stubApi } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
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

function show(shown: Claim, routes: Record<string, unknown> = {}) {
  const all: Record<string, unknown> = {
    "/api/claims/CLM-1001": shown,
    "/api/policies/POL-2001": policy,
    "/api/customers/CUS-3001/history": history,
    "/api/handlers": handlers,
    ...routes,
  };
  const fetchMock = stubApi(all);
  render(
    <MemoryRouter initialEntries={["/claims/CLM-1001"]}>
      <Routes>
        <Route path="/claims/:claimId" element={<ClaimPage />} />
      </Routes>
    </MemoryRouter>,
  );
  return { all, fetchMock };
}

it("signs off a payout as the chosen handler and shows the payment", async () => {
  const { all, fetchMock } = show(waiting, {
    "POST /api/claims/CLM-1001/sign-off": signedOff,
  });
  const button = await screen.findByRole("button", {
    name: "Sign off and pay",
  });
  expect(button).toHaveProperty("disabled", true);
  await screen.findByRole("option", { name: "Marcus Oyelaran" });
  fireEvent.change(screen.getByLabelText("Handler"), {
    target: { value: "HND-02" },
  });
  all["/api/claims/CLM-1001"] = signedOff;
  fireEvent.click(button);

  expect(
    await screen.findByText(/signed off by Marcus Oyelaran/),
  ).toBeDefined();
  expect(screen.queryByRole("button", { name: "Sign off and pay" })).toBeNull();
  expect(fetchMock).toHaveBeenCalledWith("/api/claims/CLM-1001/sign-off", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ handler_id: "HND-02" }),
  });
});

it("shows why a sign-off was refused", async () => {
  show(waiting, {
    "POST /api/claims/CLM-1001/sign-off": Response.json(
      { detail: "CLM-1001 isn't waiting for sign-off" },
      { status: 409 },
    ),
  });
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
