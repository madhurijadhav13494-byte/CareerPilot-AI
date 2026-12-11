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
