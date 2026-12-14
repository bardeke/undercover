import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { stubApi } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function show() {
  render(
    <MemoryRouter initialEntries={["/instructions"]}>
      <App />
    </MemoryRouter>,
  );
}

it("shows the agent's instructions, read only", async () => {
  stubApi({
    "/api/instructions": {
      markdown: "# The UnderCover Agent\n\nDecide claims.",
    },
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
  stubApi({});
  show();
  expect(await screen.findByText("Can't load the instructions.")).toBeDefined();
});
