import { expect, test } from "@playwright/test";

test("candidate can navigate via menu to Analytics dashboard, inspect Recharts charts, KPIs, and AI recommendations", async ({
  page,
}) => {
  const email = `e2e.analytics.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Analytics E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  // Track an application in CRM so analytics has live pipeline data
  await page.getByRole("link", { name: "Applications", exact: true }).click();
  await expect(page).toHaveURL(/\/applications/);
  await page.getByRole("button", { name: "Track Job in CRM" }).click();
  await page.getByRole("button", { name: "Tabular View" }).click();
  const statusSelect = page.getByLabel(/Table status for/).first();
  await statusSelect.selectOption("Applied");
  await expect(statusSelect).toHaveValue("Applied");
  await statusSelect.selectOption("Interview Scheduled");
  await expect(statusSelect).toHaveValue("Interview Scheduled");

  // Navigate to Analytics via the Navbar link (no manual URL typing)
  await page.getByRole("link", { name: "Analytics", exact: true }).click();
  await expect(page).toHaveURL(/\/analytics/);
  await expect(
    page.getByRole("heading", { name: "Career Search Pipeline & Outreach Analytics" })
  ).toBeVisible();

  // Verify KPI cards
  await expect(page.getByTestId("kpi-applied-interview")).toContainText("100%");
  await expect(page.getByTestId("kpi-recruiter-response")).toBeVisible();
  await expect(page.getByTestId("kpi-total-applications")).toContainText("1");
  await expect(page.getByTestId("kpi-total-outreach")).toBeVisible();

  // Verify Recharts visual chart containers and rendered SVGs
  for (const testId of [
    "chart-pipeline-funnel",
    "chart-outreach-metrics",
    "chart-source-efficacy",
    "chart-skill-demand",
  ]) {
    const card = page.getByTestId(testId);
    await expect(card).toBeVisible();
    await expect(card.locator("svg.recharts-surface").first()).toBeVisible();
  }

  // Verify AI-driven recommendations section
  await expect(page.getByTestId("ai-recommendations")).toBeVisible();
  await expect(page.getByText(/AI-Driven Recommendations/)).toBeVisible();

  // Verify interactive filters
  await page.getByLabel("Timeframe filter").selectOption("30");
  await expect(page.getByTestId("kpi-total-applications")).toContainText("1");
  await page.getByLabel("Timeframe filter").selectOption("all");
});
