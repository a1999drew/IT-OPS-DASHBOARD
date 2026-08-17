import { test, expect } from "@playwright/test";

// Requires the backend running at http://localhost:8000 (proxied via /api,
// see vite.config.js) and seeded with `python -m app.seed` first - see
// README.md "Running the E2E suite".

const PASSWORD = "ChangeMe123!";

async function login(page, email) {
  await page.goto("/login");
  await page.fill('input[type="email"]', email);
  await page.fill('input[type="password"]', PASSWORD);
  await page.click('button[type="submit"]');
  await page.waitForURL("/");
}

test.describe("auth & navigation", () => {
  test("admin can log in and see the dashboard", async ({ page }) => {
    await login(page, "admin@itops-dashboard.com");
    await expect(page.locator("body")).toContainText("Welcome back");
    await expect(page.locator("body")).toContainText("Open Tickets");
  });

  test("employee does not see admin-only nav items", async ({ page }) => {
    await login(page, "employee@itops-dashboard.com");
    const sidebar = page.locator(".sidebar");
    await expect(sidebar).not.toContainText("Admin");
    await expect(sidebar).not.toContainText("Backups");
  });

  test("employee is redirected away from /admin", async ({ page }) => {
    await login(page, "employee@itops-dashboard.com");
    await page.goto("/admin");
    await expect(page).toHaveURL("/");
  });
});

test.describe("core pages render", () => {
  for (const [path, expectedText] of [
    ["/tickets", "Tickets"],
    ["/assets", "Asset Inventory"],
    ["/monitoring", "Devices"],
    ["/backups", "Backups"],
    ["/reports", "Report history"],
    ["/admin", "Users"],
  ]) {
    test(`${path} renders as admin`, async ({ page }) => {
      await login(page, "admin@itops-dashboard.com");
      await page.goto(path);
      await expect(page.locator("body")).toContainText(expectedText);
    });
  }
});

test.describe("ticket workflow", () => {
  test("create a ticket, open it, and run the AI assistant", async ({ page }) => {
    await login(page, "employee@itops-dashboard.com");
    await page.goto("/tickets");
    await page.click('button:has-text("New ticket")');
    await page.fill('input[placeholder*="summary"]', "E2E test: VPN drops constantly");
    await page.fill(
      'textarea[placeholder*="happening"]',
      "The VPN connection drops every few minutes during the E2E run."
    );
    await page.click('button:has-text("Create ticket")');
    await expect(page.locator("body")).toContainText("E2E test: VPN drops constantly");

    // Employee can't summarize (staff-only) - re-login as technician and find it.
    await page.click(".logout-btn");
    await login(page, "tech@itops-dashboard.com");
    await page.goto("/tickets");
    await page.click("text=E2E test: VPN drops constantly");
    await page.click('button:has-text("Summarize")');
    await expect(page.locator("body")).toContainText("Suggested fix", { timeout: 10_000 });
  });
});
