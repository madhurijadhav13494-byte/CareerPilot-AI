import { expect, test } from "@playwright/test";

test("candidate can launch a domain/job-targeted mock interview, submit responses, and view evaluation & history", async ({
  page,
}) => {
  const email = `e2e.interview.${Date.now()}@example.com`;
  await page.goto("/register");
  await page.getByLabel("Full Name").fill("Interview E2E Tester");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password", { exact: true }).fill("StrongPass123!");
  await page.getByLabel("Confirm Password").fill("StrongPass123!");
  await page.getByRole("button", { name: "Create Account" }).click();
  await expect(page).toHaveURL(/\/profile/);

  await page.goto("/interviews");
  await expect(
    page.getByRole("heading", { name: "AI Mock Interview Studio & Performance Log" })
  ).toBeVisible();

  // Select System Design domain and Voice mode to verify both domain & input mode controls
  await page.getByLabel("Interview Domain").selectOption("System Design");
  await page.getByLabel("Input Mode").selectOption("voice");
  await page.getByRole("button", { name: "Start Mock Interview" }).click();

  await expect(page.getByText("Question 1 —")).toBeVisible();
  await expect(page.getByRole("button", { name: "Record Voice Answer" }).first()).toBeVisible();

  // Fill responses for the generated questions
  const textareas = page.locator("textarea");
  const count = await textareas.count();
  expect(count).toBeGreaterThanOrEqual(3);

  await textareas
    .nth(0)
    .fill(
      "We use Redis cache-aside in front of a partitioned database with sharding and rate limit controls because 50k RPS read traffic needs low latency."
    );
  await textareas
    .nth(1)
    .fill(
      "A message queue with worker pools, idempotency keys, exponential backoff retries, and a dead letter queue guarantees at-least-once delivery."
    );
  await textareas
    .nth(2)
    .fill(
      "Cache-aside with TTL and distributed lock prevents cache stampede and invalidation race conditions."
    );

  await page.getByRole("button", { name: "Submit & Evaluate Interview" }).click();

  await expect(page.getByText("Overall Score", { exact: true })).toBeVisible();
  await expect(page.getByText("Constructive Feedback Summary")).toBeVisible();
  await expect(page.getByText("Improvement Suggestions")).toBeVisible();
  await expect(page.getByRole("button", { name: "View Report" }).first()).toBeVisible();
});
