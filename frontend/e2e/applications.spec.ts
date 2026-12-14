import { expect, test } from "@playwright/test";

test("candidate can track applications in CRM Kanban/Table, prepare & approve cover letter, and inspect activity history", async ({
  page,
}) => {
  const email = `e2e.crm.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("CRM E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  await page.goto("/applications");
  await expect(
    page.getByRole("heading", { name: "Job Application CRM & Application Assistant" })
  ).toBeVisible();

  // Verify Kanban columns exist
  await expect(page.getByTestId("kanban-column-Saved")).toBeVisible();
  await expect(page.getByTestId("kanban-column-Ready to Apply")).toBeVisible();
  await expect(page.getByTestId("kanban-column-Applied")).toBeVisible();
  await expect(page.getByTestId("kanban-column-Offer Received")).toBeVisible();

  // Track first job
  await page.getByRole("button", { name: "Track Job in CRM" }).click();
  await expect(page.getByRole("button", { name: "Prepare / Review" }).first()).toBeVisible();

  // Open Application Assistant, generate cover letter & form answers, and explicitly approve
  await page.getByRole("button", { name: "Prepare / Review" }).first().click();
  await page.getByRole("button", { name: "Generate Cover Letter & Form Answers" }).click();
  await expect(page.getByText("Pre-Populated Application Form Answers")).toBeVisible();
  await expect(page.getByText("Verified Profile").first()).toBeVisible();

  await page.getByRole("button", { name: "Approve Review & Mark Ready" }).click();
  await expect(page.getByRole("link", { name: /Open External Application/ })).toBeVisible();
  await page.getByRole("button", { name: "Close" }).click();

  // Switch to Tabular View and transition status to Applied
  await page.getByRole("button", { name: "Tabular View" }).click();
  const statusSelect = page.getByLabel(/Table status for/).first();
  await statusSelect.selectOption("Applied");
  await expect(statusSelect).toHaveValue("Applied");

  // Open Activity History and add a note
  await page.getByRole("button", { name: /History \(/ }).first().click();
  await page.getByPlaceholder(/Add a note/).fill("Submitted external application after review");
  await page.getByRole("button", { name: "Add Note" }).click();
  await expect(page.getByText("Submitted external application after review")).toBeVisible();
});
