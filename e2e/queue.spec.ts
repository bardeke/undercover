import { expect, test } from "@playwright/test";
import { decide, pay, start } from "./api";

test("the queue lists the claims with their status", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("row", { name: /CLM-1001/ })).toContainText(
    "Waiting",
  );
  await expect(page.getByRole("row", { name: /CLM-1025/ })).toContainText(
    "Waiting",
  );
  const filters = page.getByRole("region", { name: "Filters" });
  await expect(
    filters.getByRole("link", { name: /^Waiting for sign-off \d+$/ }),
  ).toBeVisible();
  await expect(
    filters.getByRole("link", { name: /^Referred \d+$/ }),
  ).toBeVisible();
});

test("clicking a claim opens its page", async ({ page, request }) => {
  const claim = (await (await request.get("/api/claims/CLM-1024")).json()) as {
    story: string;
    documents: { name: string }[];
  };
  await page.goto("/");
  await page.getByRole("link", { name: "CLM-1024" }).click();
  await expect(page).toHaveURL(/\/claims\/CLM-1024$/);
  await expect(page.getByText(claim.story)).toBeVisible();
  for (const document of claim.documents) {
    await expect(
      page.getByRole("heading", { name: document.name }),
    ).toBeVisible();
  }
});

test("an approved claim shows its decision", async ({ page, request }) => {
  await start(request, "CLM-1013");
  await decide(request, "CLM-1013", { decision: "approve", payout: 123 });
  await pay(request, "CLM-1013", 123);

  await page.goto("/claims/CLM-1013");
  const decision = page.getByRole("region", { name: "The agent's decision" });
  await expect(decision).toContainText("Approve");
  await expect(decision).toContainText("$123.00");
  await expect(decision).toContainText("The approve reason for CLM-1013.");
  await expect(decision).toContainText("Section 3, Trip Delay");
  await expect(decision).toContainText("Paid $123.00");

  await page.goto("/");
  const row = page.getByRole("row", { name: /CLM-1013/ });
  await expect(row).toContainText("Approve $123.00");
  await expect(row).toContainText("Paid");
});

test("referred claims are found by the filter", async ({ page, request }) => {
  await start(request, "CLM-1014");
  await decide(request, "CLM-1014", { decision: "refer", payout: 0 });

  await page.goto("/");
  await page.getByRole("link", { name: /^Referred \d+$/ }).click();
  await expect(page).toHaveURL(/decision=refer/);
  const row = page.getByRole("row", { name: /CLM-1014/ });
  await expect(row.getByText("Refer")).toHaveClass(/refer/);
  const claims = page.getByRole("region", { name: "Claims" });
  await expect(claims.getByText(/^(Approve|Decline)/)).toHaveCount(0);

  await page.getByRole("link", { name: "CLM-1014" }).click();
  await expect(page).toHaveURL(/\/claims\/CLM-1014$/);
  await page.goBack();
  await expect(page).toHaveURL(/decision=refer/);
  await expect(page.getByRole("row", { name: /CLM-1014/ })).toBeVisible();
});
