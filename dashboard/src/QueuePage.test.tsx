import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getCurrentRun, listClaims } from "./api";
import { approval, summary } from "./fixtures";
import { QueuePage } from "./QueuePage";
import { QUEUE_PAGE, claimPage } from "./paths";

vi.mock("./api");

beforeEach(() => {
  vi.mocked(getCurrentRun).mockResolvedValue(null);
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

const queue = [
  summary(),
  summary({
    claim_id: "CLM-1002",
    customer_name: "Tom Becker",
    claim_type: "baggage",
    status: "decided",
    decision: { ...approval, payout: 420 },
    payment: { amount: 420, paid_at: "2026-12-14T23:41:53+00:00" },
  }),
  summary({
    claim_id: "CLM-1003",
    status: "decided",
    decision: { ...approval, decision: "refer", payout: 0 },
  }),
  summary({
    claim_id: "CLM-1004",
    status: "waiting_for_sign_off",
    decision: approval,
  }),
  summary({
    claim_id: "CLM-1005",
    status: "in_progress",
    decision: { ...approval, payout: 300 },
  }),
  summary({
    claim_id: "CLM-1006",
    status: "decided",
    decision: { ...approval, decision: "decline", payout: 0 },
  }),
  summary({ claim_id: "CLM-1007", status: "left_for_handler", failures: 2 }),
];

function show(url = QUEUE_PAGE) {
  vi.mocked(listClaims).mockResolvedValue(queue);
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path={QUEUE_PAGE} element={<QueuePage />} />
      </Routes>
    </MemoryRouter>,
  );
}

function row(claimId: string) {
  const link = screen.getByRole("link", { name: claimId });
  const tableRow = link.closest("tr");
  if (!tableRow) throw new Error(`${claimId} has no row`);
  return within(tableRow);
}

it("lists every claim with its status, decision and payment", async () => {
  show();
  await screen.findByRole("link", { name: "CLM-1001" });
  expect(row("CLM-1001").getByText("Waiting")).toBeDefined();
  expect(row("CLM-1001").getByText("Trip delay")).toBeDefined();
  expect(row("CLM-1001").getByText("$420.00")).toBeDefined();
  expect(row("CLM-1001").getByText("Jun 24, 2026")).toBeDefined();
  expect(row("CLM-1002").getByText("Approve")).toBeDefined();
  expect(row("CLM-1002").getByText("Paid")).toBeDefined();
  expect(row("CLM-1004").getByText("$1,250.00")).toBeDefined();
  expect(row("CLM-1004").getAllByText("Waiting for sign-off")).toHaveLength(2);
  expect(row("CLM-1005").getByText("Not paid")).toBeDefined();
  expect(row("CLM-1006").getByText("Decline")).toBeDefined();
  expect(
    screen.getByRole("link", { name: "CLM-1001" }).getAttribute("href"),
  ).toBe(claimPage("CLM-1001"));
});

it("highlights referrals", async () => {
  show();
  await screen.findByRole("link", { name: "CLM-1003" });
  expect(row("CLM-1003").getByText("Refer").className).toBe("badge refer");
});

it("counts the claims by status and by decision", async () => {
  show();
  const filters = within(
    await screen.findByRole("region", { name: "Filters" }),
  );
  expect(filters.getByRole("link", { name: "Decided 3" })).toBeDefined();
  expect(filters.getByRole("link", { name: "Waiting 1" })).toBeDefined();
  expect(filters.getByRole("link", { name: "Referred 1" })).toBeDefined();
  expect(filters.getByRole("link", { name: "Approved 3" })).toBeDefined();
});

it("shows a claim left for a handler, highlighted", async () => {
  show();
  await screen.findByRole("link", { name: "CLM-1007" });
  expect(row("CLM-1007").getByText("Left for a handler").className).toBe(
    "badge left_for_handler",
  );
});

describe("filters", () => {
  it("shows only the referrals", async () => {
    show(`${QUEUE_PAGE}?decision=refer`);
    await screen.findByRole("link", { name: "CLM-1003" });
    expect(screen.queryByRole("link", { name: "CLM-1001" })).toBeNull();
    expect(screen.queryByRole("link", { name: "CLM-1002" })).toBeNull();
  });

  it("shows only the claims left for a handler", async () => {
    show();
    fireEvent.click(
      await screen.findByRole("link", { name: "Left for a handler 1" }),
    );
    expect(screen.getByRole("link", { name: "CLM-1007" })).toBeDefined();
    expect(screen.getAllByRole("row")).toHaveLength(2);
  });

  it("combines a status and a decision", async () => {
    show(`${QUEUE_PAGE}?status=decided&decision=approve`);
    await screen.findByRole("link", { name: "CLM-1002" });
    expect(screen.getAllByRole("row")).toHaveLength(2);
  });

  it("turns a filter on and off from its link", async () => {
    show();
    fireEvent.click(await screen.findByRole("link", { name: "Referred 1" }));
    expect(screen.queryByRole("link", { name: "CLM-1001" })).toBeNull();
    const referred = screen.getByRole("link", { name: "Referred 1" });
    expect(referred.getAttribute("aria-current")).toBe("true");
    fireEvent.click(referred);
    expect(await screen.findByRole("link", { name: "CLM-1001" })).toBeDefined();
  });

  it("says when nothing matches", async () => {
    show(`${QUEUE_PAGE}?status=in_progress&decision=refer`);
    expect(await screen.findByText("No claims match.")).toBeDefined();
  });
});

it("says when the backend can't be reached", async () => {
  vi.mocked(listClaims).mockRejectedValue(new Error("offline"));
  render(
    <MemoryRouter>
      <QueuePage />
    </MemoryRouter>,
  );
  expect(await screen.findByText("Can't reach the backend.")).toBeDefined();
});
