import { expect, test } from "@playwright/test";

test("light and dark mode toggle works and persists across reloads", async ({ page }) => {
  await page.goto("/");

  const toggle = page.getByTestId("theme-toggle");
  await expect(toggle).toBeVisible();

  const html = page.locator("html");
  const initiallyDark = await html.evaluate((el) => el.classList.contains("dark"));

  await toggle.click();
  await expect
    .poll(() => html.evaluate((el) => el.classList.contains("dark")))
    .toBe(!initiallyDark);

  const expectedTheme = !initiallyDark ? "dark" : "light";
  await expect
    .poll(() => page.evaluate(() => localStorage.getItem("cp_theme")))
    .toBe(expectedTheme);

  await page.reload();
  await expect
    .poll(() => html.evaluate((el) => el.classList.contains("dark")))
    .toBe(!initiallyDark);
});

test("navbar renders with aligned single-line links, More dropdown, and mobile drawer", async ({
  page,
}) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  const uniqueEmail = `e2e.ui.${Date.now()}@example.com`;

  await page.goto("/register");
  await expect(page.getByTestId("theme-toggle")).toBeVisible();

  await page.getByLabel("Full Name").fill("UI Tester");
  await page.getByLabel("Email").fill(uniqueEmail);
  await page.getByLabel("Password", { exact: true }).fill("PlaywrightPass123!");
  await page.getByLabel("Confirm Password").fill("PlaywrightPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();

  await expect(page).toHaveURL(/\/profile/);

  const navbar = page.getByTestId("main-navbar");
  await expect(navbar).toBeVisible();

  // Verify primary nav links fit on a single horizontal line without wrapping
  for (const label of ["Dashboard", "Jobs", "Profile", "Resumes", "Applications", "Analytics"]) {
    const link = navbar.getByRole("link", { name: label });
    await expect(link).toBeVisible();
    const box = await link.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.height).toBeLessThan(44);
  }

  // Open More dropdown and verify secondary links
  await page.getByTestId("navbar-more-button").click();
  await expect(navbar.getByRole("menuitem", { name: "Mock Interviews" })).toBeVisible();
  await expect(navbar.getByRole("menuitem", { name: "Outreach" })).toBeVisible();
  await expect(navbar.getByRole("menuitem", { name: "Notifications" })).toBeVisible();
  await expect(navbar.getByRole("menuitem", { name: "Orchestrator" })).toBeVisible();

  // Mobile drawer check
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByTestId("mobile-menu-toggle").click();
  await expect(page.getByTestId("mobile-nav-drawer")).toBeVisible();
  await expect(
    page.getByTestId("mobile-nav-drawer").getByRole("link", { name: "Mock Interviews" })
  ).toBeVisible();
});
