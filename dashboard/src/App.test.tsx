import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { App } from "./App";
import { stubApi, summary } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

it("shows the queue at the root", async () => {
  stubApi({ "/api/claims": [summary()] });
  render(
    <MemoryRouter>
      <App />
    </MemoryRouter>,
  );
  expect(
    await screen.findByRole("heading", { name: "Claims queue" }),
  ).toBeDefined();
  expect(screen.getByRole("link", { name: "UnderCover" })).toBeDefined();
  expect(screen.getByText("Claims desk")).toBeDefined();
});

it("says when there is no page", () => {
  stubApi({});
  render(
    <MemoryRouter initialEntries={["/nowhere"]}>
      <App />
    </MemoryRouter>,
  );
  expect(screen.getByText("There is no page here.")).toBeDefined();
});
