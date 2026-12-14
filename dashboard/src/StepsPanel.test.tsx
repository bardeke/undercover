import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Step } from "./api";
import { stubApi } from "./fixtures";
import { StepsPanel } from "./StepsPanel";
import { POLL_MS } from "./useApi";

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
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
  step(3, "tool_result", "get_policy_wording: # UnderCover Travel Insurance"),
  step(4, "message", "Approved CLM-1001 for $420.00."),
  step(
    5,
    "needs_attention",
    "Needs attention: approved for $420.00 but not paid.",
  ),
];

it("shows each step the agent took", async () => {
  stubApi({ "/api/claims/CLM-1001/steps": steps });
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
  stubApi({ "/api/claims/CLM-1001/steps": steps });
  const { container } = render(<StepsPanel claimId="CLM-1001" />);
  await screen.findByText("get_policy_wording");
  const results = container.querySelectorAll("details");
  expect(results).toHaveLength(2);
  expect(results[0].querySelector("summary")?.textContent).toBe(
    "get_policy returned",
  );
  expect(results[0].querySelector("pre")?.textContent).toBe(
    '{\n  "policy_id": "POL-2001",\n  "plan": "premium"\n}',
  );
  expect(results[1].querySelector("pre")?.textContent).toBe(
    "# UnderCover Travel Insurance",
  );
});

it("highlights a step that needs attention", async () => {
  stubApi({ "/api/claims/CLM-1001/steps": steps });
  render(<StepsPanel claimId="CLM-1001" />);
  const text = await screen.findByText(
    "Needs attention: approved for $420.00 but not paid.",
  );
  expect(text.closest("li")?.className).toBe("needs_attention");
});

it("says when the agent hasn't worked the claim", async () => {
  stubApi({ "/api/claims/CLM-1001/steps": [] });
  render(<StepsPanel claimId="CLM-1001" />);
  expect(
    await screen.findByText("The agent hasn't worked this claim yet."),
  ).toBeDefined();
});

it("shows new steps as the agent works", async () => {
  const routes: Record<string, unknown> = {
    "/api/claims/CLM-1001/steps": steps.slice(0, 1),
  };
  stubApi(routes);
  render(<StepsPanel claimId="CLM-1001" />);
  await screen.findByText('get_policy(policy_id="POL-2001")');
  expect(screen.queryByText("Approved CLM-1001 for $420.00.")).toBeNull();
  routes["/api/claims/CLM-1001/steps"] = steps;
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(
    await screen.findByText("Approved CLM-1001 for $420.00."),
  ).toBeDefined();
});
