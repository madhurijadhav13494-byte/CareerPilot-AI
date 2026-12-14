import { expect, test } from "@playwright/test";

test("candidate can configure automation preferences, run sweep, and view notifications", async ({
  page,
}) => {
  const email = `e2e.notifications.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Notifications E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  await page.goto("/notifications");
  await expect(
    page.getByRole("heading", { name: "Notifications & Event-Driven Automation" })
  ).toBeVisible();

  await page.getByLabel("High-Compatibility Job Threshold (%)").fill("10");
  await page.getByRole("button", { name: "Save Preferences" }).click();
  await expect(page.getByText("Automation preferences saved.")).toBeVisible();

  await page.getByRole("button", { name: "Run Automation Check Now" }).click();
  await expect(page.getByText(/Automation check complete:/)).toBeVisible();
  await expect(page.getByText(/High-Match Job:/).first()).toBeVisible();

  await page.getByRole("button", { name: /Mark All Read/ }).click();
  await expect(page.getByText("All notifications marked as read.")).toBeVisible();
});
