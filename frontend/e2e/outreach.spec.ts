import { expect, test } from "@playwright/test";

test("candidate can discover recruiters, create approval-gated email draft, and generate LinkedIn messages", async ({
  page,
}) => {
  const email = `e2e.outreach.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Outreach E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  await page.goto("/outreach");
  await expect(
    page.getByRole("heading", { name: "Recruiter Intelligence & Outreach Assistant" })
  ).toBeVisible();

  await page.getByPlaceholder("e.g., NovaPay, CloudScale").fill("NovaPay");
  await page.getByRole("button", { name: "Discover Verified Recruiters" }).click();
  await expect(page.getByText("Maya Lin")).toBeVisible();

  await page.getByRole("button", { name: "Create New Email Draft" }).click();
  await expect(page.getByText("Draft (Pending Approval)")).toBeVisible();

  await page
    .getByRole("button", { name: "Generate LinkedIn Messages for Selected Recruiter" })
    .click();
  await expect(page.getByText(/Connection Request Note \(\d+ \/ 300 chars\)/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Copy Connection Note" }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Copy Follow-Up" }).first()).toBeVisible();
});
