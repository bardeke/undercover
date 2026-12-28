import { cleanup, render, screen } from "@testing-library/react";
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
    markdown: "# The UnderCover Agent\n\nDecide claims.",
  });
  show();
  const text = await screen.findByText(/Decide claims\./);
  expect(text.tagName).toBe("PRE");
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
