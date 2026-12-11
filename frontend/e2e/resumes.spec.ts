import { expect, test } from "@playwright/test";

test("candidate can generate tailored PDF/DOCX resume and inspect visual diff", async ({
  page,
}) => {
  const email = `e2e.resume.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Resume E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  await page.goto("/resumes");
  await expect(
    page.getByRole("heading", { name: "AI Resume Studio & Comparison" })
  ).toBeVisible();

  await page.getByRole("button", { name: /Modern Minimal/i }).click();
  await page.getByRole("button", { name: /Generate Tailored Resume/i }).click();

  await expect(page.getByText("Factual Consistency Verified")).toBeVisible();
  await expect(page.getByRole("button", { name: /Download PDF/i })).toBeVisible();
  await expect(page.getByRole("button", { name: /Download DOCX/i })).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "2. Side-by-Side Comparison & Visual Diff" })
  ).toBeVisible();
  await expect(page.getByText("Modified Summary Visual Diff")).toBeVisible();
});
