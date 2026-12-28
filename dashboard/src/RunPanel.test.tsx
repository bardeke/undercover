import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import type { Run } from "./api";
import { stubApi } from "./fixtures";
import { RunPanel } from "./RunPanel";
import { POLL_MS } from "./useApi";

beforeEach(() => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const running: Run = {
  run_id: 3,
  cap: 5,
  started_at: "2026-12-28T23:20:00+00:00",
  finished_at: null,
  summary: null,
  todos: [
    { text: "Work CLM-1003", status: "done" },
    { text: "Work CLM-1001", status: "in_progress" },
    { text: "Work CLM-1007", status: "left_for_handler" },
    { text: "Check for missed claims", status: "to_do" },
  ],
};

async function panel() {
  return within(await screen.findByRole("region", { name: "The agent's run" }));
}

it("shows the run's to-do list, each item with its status", async () => {
  stubApi({ "/api/runs/current": running });
  render(<RunPanel />);
  const run = await panel();
  await run.findByText("Work CLM-1003");
  expect(run.getByText(/Up to 5 claims · running/)).toBeDefined();
  expect(run.getAllByRole("listitem").map((item) => item.textContent)).toEqual([
    "Done Work CLM-1003",
    "In progress Work CLM-1001",
    "Left for a handler Work CLM-1007",
    "To do Check for missed claims",
  ]);
  expect(run.getByText("Left for a handler").className).toBe(
    "badge left_for_handler",
  );
  expect(run.getByText("To do").className).toBe("badge to_do");
});

it("shows the summary once the run has finished", async () => {
  stubApi({
    "/api/runs/current": {
      ...running,
      cap: null,
      finished_at: "2026-12-28T23:25:00+00:00",
      summary: "Three approved, one referred, one left for a handler.",
    },
  });
  render(<RunPanel />);
  const run = await panel();
  expect(
    await run.findByText(
      "Three approved, one referred, one left for a handler.",
    ),
  ).toBeDefined();
  expect(run.getByText(/The whole queue · finished/)).toBeDefined();
});

it("says when the agent hasn't run", async () => {
  stubApi({ "/api/runs/current": null });
  render(<RunPanel />);
  expect(
    await (await panel()).findByText("The agent hasn't run yet."),
  ).toBeDefined();
});

it("says when the run has no to-do list yet", async () => {
  stubApi({ "/api/runs/current": { ...running, cap: 1, todos: [] } });
  render(<RunPanel />);
  const run = await panel();
  expect(await run.findByText("No to-do list yet.")).toBeDefined();
  expect(run.getByText(/Up to 1 claim ·/)).toBeDefined();
});

it("ticks items off as the agent works", async () => {
  const routes: Record<string, unknown> = { "/api/runs/current": running };
  stubApi(routes);
  render(<RunPanel />);
  const run = await panel();
  await run.findByText("Work CLM-1001");
  routes["/api/runs/current"] = {
    ...running,
    todos: running.todos.map((todo) =>
      todo.text === "Work CLM-1001" ? { ...todo, status: "done" } : todo,
    ),
  };
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(run.getAllByText("Done")).toHaveLength(2);
});

it("shows nothing when the run can't be loaded", async () => {
  const fetchMock = stubApi({});
  const { container } = render(<RunPanel />);
  await vi.waitFor(() => {
    expect(fetchMock).toHaveBeenCalled();
  });
  expect(container.innerHTML).toBe("");
});
