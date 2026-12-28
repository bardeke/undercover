import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { getInstructions } from "./api";
import { App } from "./App";
import { INSTRUCTIONS_PAGE } from "./paths";

vi.mock("./api");

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

function show() {
  render(
    <MemoryRouter initialEntries={[INSTRUCTIONS_PAGE]}>
      <App />
    </MemoryRouter>,
  );
}

it("shows the agent's instructions, read only", async () => {
  vi.mocked(getInstructions).mockResolvedValue({
    queue: "# Running the queue\n\nPlan the work.",
    claim: "# Working a claim\n\nDecide claims.",
  });
  show();
  const queue = await screen.findByRole("region", {
    name: "Running the queue",
  });
  expect(within(queue).getByText(/Plan the work\./).tagName).toBe("PRE");
  const claim = screen.getByRole("region", { name: "Working a claim" });
  expect(within(claim).getByText(/Decide claims\./).tagName).toBe("PRE");
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.queryByRole("button")).toBeNull();
  expect(screen.getByRole("link", { name: "Instructions" }).className).toBe(
    "active",
  );
});

it("says when the instructions can't be loaded", async () => {
  vi.mocked(getInstructions).mockRejectedValue(new Error("offline"));
  show();
  expect(await screen.findByText("Can't load the instructions.")).toBeDefined();
});
