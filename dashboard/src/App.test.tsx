import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, it, vi } from "vitest";
import { getCurrentRun, listClaims } from "./api";
import { App } from "./App";
import { summary } from "./fixtures";

vi.mock("./api");

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

it("shows the queue at the root", async () => {
  vi.mocked(listClaims).mockResolvedValue([summary()]);
  vi.mocked(getCurrentRun).mockResolvedValue(null);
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
  render(
    <MemoryRouter initialEntries={["/nowhere"]}>
      <App />
    </MemoryRouter>,
  );
  expect(screen.getByText("There is no page here.")).toBeDefined();
});
