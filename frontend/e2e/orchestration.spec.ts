import { expect, test } from "@playwright/test";

test("candidate can run orchestrated career workflow and approve external action via approval gate", async ({
  page,
}) => {
  const email = `e2e.orch.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Orchestrator E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  // Navigate to Orchestrator via Navbar More menu
  await page.getByTestId("navbar-more-button").click();
  await page.getByRole("menuitem", { name: "Orchestrator" }).click();
  await expect(page).toHaveURL(/\/orchestration/);
  await expect(
    page.getByRole("heading", { name: "Career Orchestrator & Approval Gate" })
  ).toBeVisible();

  // Trigger workflow
  await page.getByRole("button", { name: "Run Career Workflow" }).click();
  await expect(page.getByText("awaiting_approval", { exact: true })).toBeVisible();

  // Approve and dispatch via mandatory approval gate
  await page.getByRole("button", { name: "Approve & Dispatch" }).click();
  await expect(page.getByText(/External Action Dispatched/)).toBeVisible();
  await expect(page.getByText("Agent Token & Cost Usage")).toBeVisible();
});
