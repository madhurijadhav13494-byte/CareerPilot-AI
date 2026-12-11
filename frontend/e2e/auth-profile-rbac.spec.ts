import { expect, test } from "@playwright/test";

test("home page renders and links to register and login", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: "CareerPilot AI" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Create Candidate Account" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Sign In" })).toBeVisible();
});

test("candidate can register, update profile, and is blocked from admin console", async ({ page }) => {
  const uniqueEmail = `e2e.${Date.now()}@example.com`;

  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Playwright Candidate");
  await page.getByLabel("Email").fill(uniqueEmail);
  await page.getByLabel("Password", { exact: true }).fill("PlaywrightPass123!");
  await page.getByLabel("Confirm Password").fill("PlaywrightPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();

  await expect(page).toHaveURL(/\/profile/);
  await expect(page.getByRole("heading", { name: "Candidate Career Profile" })).toBeVisible();

  await page.getByPlaceholder("San Francisco, CA").fill("Austin, TX");
  await page.getByRole("button", { name: "Save Profile" }).click();
  await expect(page.getByText("Profile saved successfully.")).toBeVisible();

  await page.goto("/admin");
  await expect(page.getByText("403 Forbidden — Access Denied")).toBeVisible();
});
