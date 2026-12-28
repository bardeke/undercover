import { expect, test } from "@playwright/test";
import {
  INSTRUCTIONS_PAGE,
  QUEUE_PAGE,
  claimPage,
} from "../dashboard/src/paths";
import { getInstructions, recordDecision, recordStep, startClaim } from "./api";

test("a step appears without reloading", async ({ page, request }) => {
  await startClaim(request, "CLM-1019");
  await page.goto(claimPage("CLM-1019"));
  const steps = page.getByRole("region", { name: "The agent's steps" });
  await expect(steps).toContainText("The agent hasn't worked this claim yet.");

  await recordStep(request, "CLM-1019", "Reading the claim for CLM-1019.");
  await expect(steps.getByText("Reading the claim for CLM-1019.")).toBeVisible({
    timeout: 5000,
  });
});

test("the sections the agent read are listed", async ({ page, request }) => {
  await startClaim(request, "CLM-1015");
  await recordStep(
    request,
    "CLM-1015",
    "Claims manual, section 7: Interpretation notes",
    "read",
  );
  await page.goto(claimPage("CLM-1015"));
  const reading = page.getByRole("region", { name: "What the agent read" });
  await expect(
    reading.getByText("Claims manual, section 7: Interpretation notes"),
  ).toBeVisible();
});

test("a handler signs off a payout over the limit", async ({
  page,
  request,
}) => {
  await startClaim(request, "CLM-1012");
  await recordDecision(request, "CLM-1012", {
    decision: "approve",
    payout: 1200,
  });

  await page.goto(claimPage("CLM-1012"));
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Waiting for sign-off",
  );
  await page
    .getByRole("combobox", { name: "Handler" })
    .selectOption({ label: "Marcus Oyelaran" });
  await page.getByRole("button", { name: "Sign off and pay" }).click();

  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Decided",
  );
  const decision = page.getByRole("region", { name: "The agent's decision" });
  await expect(decision).toContainText("Paid $1,200.00");
  await expect(decision).toContainText("signed off by Marcus Oyelaran");
  await expect(
    page.getByRole("button", { name: "Sign off and pay" }),
  ).toBeHidden();
});

test("only a claim waiting for sign-off offers it", async ({
  page,
  request,
}) => {
  await startClaim(request, "CLM-1020");
  await recordDecision(request, "CLM-1020", { decision: "decline", payout: 0 });

  await page.goto(claimPage("CLM-1020"));
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Decided",
  );
  await expect(
    page.getByRole("form", { name: "Handler sign-off" }),
  ).toBeHidden();

  await page.goto(claimPage("CLM-1025"));
  await expect(page.getByRole("heading", { level: 1 })).toContainText(
    "Waiting",
  );
  await expect(
    page.getByRole("form", { name: "Handler sign-off" }),
  ).toBeHidden();
});

test("the instructions page is read only", async ({ page, request }) => {
  const instructions = await getInstructions(request);
  await page.goto(QUEUE_PAGE);
  await page.getByRole("link", { name: "Instructions" }).click();
  await expect(page).toHaveURL(new RegExp(`${INSTRUCTIONS_PAGE}$`));
  const queue = page.getByRole("region", { name: "Running the queue" });
  await expect(queue.locator("pre")).toHaveText(instructions.queue);
  const claim = page.getByRole("region", { name: "Working a claim" });
  await expect(claim.locator("pre")).toHaveText(instructions.claim);
  await expect(page.getByRole("textbox")).toHaveCount(0);
  await expect(page.getByRole("button")).toHaveCount(0);
});
