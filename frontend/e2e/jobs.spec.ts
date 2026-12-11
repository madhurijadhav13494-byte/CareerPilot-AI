import { expect, test } from "@playwright/test";

test("home page links to verified job discovery and filters active jobs", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("link", { name: "Browse Verified Jobs" })).toBeVisible();
  await page.getByRole("link", { name: "Browse Verified Jobs" }).click();

  await expect(page).toHaveURL(/\/jobs/);
  await expect(page.getByRole("heading", { name: "Verified Job Discovery" })).toBeVisible();

  // Active jobs render and expired job is excluded
  await expect(page.getByText("Senior Backend Engineer")).toBeVisible();
  await expect(page.getByText("Legacy Systems Analyst")).toHaveCount(0);

  // Filter by workplace preference = remote
  await page.getByLabel("Workplace Preference").selectOption("remote");
  await page.getByRole("button", { name: "Filter Jobs" }).click();
  await expect(page.getByText("Staff AI Platform Engineer")).toBeVisible();
  await expect(page.getByRole("link", { name: /Apply on Original Site/i })).toBeVisible();
});

test("authenticated candidate sees explainable compatibility score and skill breakdown", async ({
  page,
}) => {
  const email = `e2e.match.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Match Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  await page.goto("/jobs");
  await expect(page.getByRole("heading", { name: "Verified Job Discovery" })).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Explainable Compatibility Breakdown" })
  ).toBeVisible();
  await expect(page.getByText("Compatibility Score & Match Breakdown")).toBeVisible();
  await expect(page.getByText(/Technical Skills \(45%\)/)).toBeVisible();
  await expect(page.getByText("Matched Skills:", { exact: true })).toBeVisible();
  await expect(page.getByText("Partially Matched Skills:", { exact: true })).toBeVisible();
  await expect(page.getByText("Unmentioned Competencies:", { exact: true })).toBeVisible();
});
