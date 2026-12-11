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

test("expired access token is refreshed transparently before /api/v1/auth/me", async ({ page }) => {
  const uniqueEmail = `e2e.refresh.${Date.now()}@example.com`;

  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Refresh Tester");
  await page.getByLabel("Email").fill(uniqueEmail);
  await page.getByLabel("Password", { exact: true }).fill("PlaywrightPass123!");
  await page.getByLabel("Confirm Password").fill("PlaywrightPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  // Simulate an expired JWT access_token in localStorage while keeping valid refresh_token
  await page.evaluate(() => {
    const expiredPayload = btoa(JSON.stringify({ exp: Math.floor(Date.now() / 1000) - 120 }))
      .replace(/\+/g, "-")
      .replace(/\//g, "_")
      .replace(/=+$/, "");
    localStorage.setItem("cp_access_token", `eyJhbGciOiJIUzI1NiJ9.${expiredPayload}.expired`);
  });

  const unauthorizedResponses: string[] = [];
  page.on("response", (res) => {
    if (res.status() === 401 && res.url().includes("/api/v1/auth/me")) {
      unauthorizedResponses.push(res.url());
    }
  });

  await page.goto("/dashboard");
  await expect(page.getByRole("heading", { name: /Welcome, Refresh Tester/ })).toBeVisible();
  expect(unauthorizedResponses).toEqual([]);
});
