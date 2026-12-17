const { test, expect } = require("@playwright/test");

test.describe("DiffSentry End-to-End Flow", () => {
  test("marketing pages, registration, dashboard navigation, and analytics", async ({ page }) => {
    await page.goto("/");
    await expect(page.getByText("Catch Bugs, Vulnerabilities & Regressions Before Merge")).toBeVisible();

    await page.goto("/features");
    await expect(page.getByText("Platform Capabilities")).toBeVisible();

    await page.goto("/pricing");
    await expect(page.getByText("Simple, Transparent Pricing")).toBeVisible();

    const uniqueEmail = `e2e-${Date.now()}@diffsentry.dev`;
    await page.goto("/register");
    await page.getByPlaceholder("Ajay Kumar").fill("E2E Engineer");
    await page.getByPlaceholder("ajay@company.com").fill(uniqueEmail);
    await page.getByPlaceholder("Acme Engineering").fill("E2E Workspace");
    await page.getByPlaceholder("At least 8 characters").fill("StrongPassword!123");
    await page.getByRole("button", { name: /create account/i }).click();

    await expect(page).toHaveURL(/\/dashboard/);
    await expect(page.getByText("Engineering Intelligence Overview")).toBeVisible();

    await page.goto("/repositories");
    await expect(page.getByText("Import GitHub repository")).toBeVisible();

    await page.goto("/security");
    await expect(page.getByText("Run On-Demand SAST & Secret Scan")).toBeVisible();

    await page.goto("/analytics");
    await expect(page.getByText("Team Engineering Analytics")).toBeVisible();
  });
});
