import { act, cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { getCurrentRun, type Run } from "./api";
import { RunPanel } from "./RunPanel";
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
  vi.mocked(getCurrentRun).mockResolvedValue(running);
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
  vi.mocked(getCurrentRun).mockResolvedValue({
    ...running,
    cap: null,
    finished_at: "2026-12-28T23:25:00+00:00",
    summary: "Three approved, one referred, one left for a handler.",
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
  vi.mocked(getCurrentRun).mockResolvedValue(null);
  render(<RunPanel />);
  expect(
    await (await panel()).findByText("The agent hasn't run yet."),
  ).toBeDefined();
});

it("says when the run has no to-do list yet", async () => {
  vi.mocked(getCurrentRun).mockResolvedValue({ ...running, cap: 1, todos: [] });
  render(<RunPanel />);
  const run = await panel();
  expect(await run.findByText("No to-do list yet.")).toBeDefined();
  expect(run.getByText(/Up to 1 claim ·/)).toBeDefined();
});

it("ticks items off as the agent works", async () => {
  vi.mocked(getCurrentRun).mockResolvedValue(running);
  render(<RunPanel />);
  const run = await panel();
  await run.findByText("Work CLM-1001");
  vi.mocked(getCurrentRun).mockResolvedValue({
    ...running,
    todos: running.todos.map((todo) =>
      todo.text === "Work CLM-1001" ? { ...todo, status: "done" } : todo,
    ),
  });
  await act(() => vi.advanceTimersByTimeAsync(POLL_MS));
  expect(run.getAllByText("Done")).toHaveLength(2);
});

it("shows nothing when the run can't be loaded", async () => {
  vi.mocked(getCurrentRun).mockRejectedValue(new Error("offline"));
  const { container } = render(<RunPanel />);
  await vi.waitFor(() => {
    expect(getCurrentRun).toHaveBeenCalled();
  });
  expect(container.innerHTML).toBe("");
});
