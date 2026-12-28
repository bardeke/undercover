import { expect, test } from "@playwright/test";
import { QUEUE_PAGE } from "../dashboard/src/paths";
import { finishRun, startRun, writeTodos } from "./api";

test("the queue shows the run's to-do list as it's ticked off", async ({
  page,
  request,
}) => {
  const runId = await startRun(request, 5);
  await writeTodos(request, runId, [
    { text: "Work CLM-1009", status: "in_progress" },
    { text: "Work CLM-1010", status: "to_do" },
    { text: "Check for missed claims", status: "to_do" },
  ]);

  await page.goto(QUEUE_PAGE);
  const run = page.getByRole("region", { name: "The agent's run" });
  await expect(run).toContainText("Up to 5 claims");
  await expect(run.getByRole("listitem")).toHaveText([
    "In progress Work CLM-1009",
    "To do Work CLM-1010",
    "To do Check for missed claims",
  ]);

  await writeTodos(request, runId, [
    { text: "Work CLM-1009", status: "done" },
    { text: "Work CLM-1010", status: "in_progress" },
    { text: "Check for missed claims", status: "to_do" },
  ]);
  await expect(run.getByRole("listitem").first()).toHaveText(
    "Done Work CLM-1009",
    { timeout: 5000 },
  );

  await finishRun(request, runId, "One claim done in this test run.");
  await expect(run).toContainText("One claim done in this test run.", {
    timeout: 5000,
  });
});
