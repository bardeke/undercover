import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { listSteps, type Step } from "./api";
import { StepsPanel } from "./StepsPanel";
import { POLL_MS } from "./useApi";

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

vi.mock("./api");

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.resetAllMocks();
});

function step(stepId: number, kind: Step["kind"], text: string): Step {
  return {
    step_id: stepId,
    claim_id: "CLM-1001",
    thread_id: "thread-1",
    kind,
    text,
    created_at: "2026-12-14T23:41:50+00:00",
  };
}

const steps = [
  step(1, "tool_call", 'get_policy(policy_id="POL-2001")'),
  step(
    2,
    "tool_result",
    'get_policy: {"policy_id": "POL-2001", "plan": "premium"}',
  ),
  step(3, "tool_result", "get_claim: # A claim in plain text"),
  step(4, "read", "Claims manual, section 7: Interpretation notes"),
  step(5, "read", "Policy wording, section 5: Baggage and Personal Effects"),
  step(6, "read", "Claims manual, section 7: Interpretation notes"),
  step(7, "message", "Approved CLM-1001 for $420.00."),
  step(
    8,
    "failed",
    "Failed: approved for $420.00 but not paid. Back in the queue to try again.",
  ),
];

it("shows each step the agent took", async () => {
  vi.mocked(listSteps).mockResolvedValue(steps);
  render(<StepsPanel claimId="CLM-1001" />);
  const panel = within(
    await screen.findByRole("region", { name: "The agent's steps" }),
  );
  expect(
    await panel.findByText('get_policy(policy_id="POL-2001")'),
  ).toBeDefined();
  expect(panel.getByText("Called")).toBeDefined();
  expect(panel.getByText("Approved CLM-1001 for $420.00.")).toBeDefined();
  expect(panel.getByText("Agent")).toBeDefined();
});

it("folds a tool's result away, laid out when it's JSON", async () => {
  vi.mocked(listSteps).mockResolvedValue(steps);
  const { container } = render(<StepsPanel claimId="CLM-1001" />);
  await screen.findByText("get_claim");
  const results = container.querySelectorAll("details");
  expect(results).toHaveLength(2);
  expect(results[0].querySelector("summary")?.textContent).toBe(
    "get_policy returned",
  );
  expect(results[0].querySelector("pre")?.textContent).toBe(
    '{\n  "policy_id": "POL-2001",\n  "plan": "premium"\n}',
  );
  expect(results[1].querySelector("pre")?.textContent).toBe(
    "# A claim in plain text",
  );
});

it("lists each section the agent read, once and in order", async () => {
  vi.mocked(listSteps).mockResolvedValue(steps);
  render(<StepsPanel claimId="CLM-1001" />);
  const reading = within(
    await screen.findByRole("region", { name: "What the agent read" }),
  );
  await reading.findByText("Claims manual, section 7: Interpretation notes");
  expect(
    reading.getAllByRole("listitem").map((item) => item.textContent),
  ).toEqual([
    "Claims manual, section 7: Interpretation notes",
    "Policy wording, section 5: Baggage and Personal Effects",
  ]);
  const panel = within(
    screen.getByRole("region", { name: "The agent's steps" }),
  );
  expect(panel.getAllByText("Read")).toHaveLength(3);
});

it("highlights a failed try", async () => {
  vi.mocked(listSteps).mockResolvedValue(steps);
  render(<StepsPanel claimId="CLM-1001" />);
  const text = await screen.findByText(
    "Failed: approved for $420.00 but not paid. Back in the queue to try again.",
  );
  expect(text.closest("li")?.className).toBe("failed");
  expect(screen.getByText("Failed")).toBeDefined();
});

it("says when the agent hasn't worked the claim", async () => {
  vi.mocked(listSteps).mockResolvedValue([]);
  render(<StepsPanel claimId="CLM-1001" />);
  expect(
    await screen.findByText("The agent hasn't worked this claim yet."),
  ).toBeDefined();
  expect(screen.getByText("No sections read yet.")).toBeDefined();
});

it("shows new steps as the agent works", async () => {
  vi.mocked(listSteps).mockResolvedValue(steps.slice(0, 1));
  render(<StepsPanel claimId="CLM-1001" />);
  await screen.findByText('get_policy(policy_id="POL-2001")');
  expect(screen.queryByText("Approved CLM-1001 for $420.00.")).toBeNull();
  vi.mocked(listSteps).mockResolvedValue(steps);
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(
    await screen.findByText("Approved CLM-1001 for $420.00."),
  ).toBeDefined();
});
