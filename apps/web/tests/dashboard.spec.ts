import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";

test("runs an episode and exposes the reconstruction timeline", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /Make agent memory accountable/ })).toBeVisible();
  await expect(page.getByText("reconstruction", { exact: true })).toBeVisible();
  await expect(page.getByText(/ONLINE/)).toBeVisible();
  await page.getByRole("button", { name: /Start Monitored Run/ }).click();
  await expect(page.getByRole("heading", { name: "Latest Episode Execution" })).toBeVisible({ timeout: 15000 });
  await expect(page.locator(".trace-summary .badge")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Retrieved Evidence & Side-by-Side Critique" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Retrieval Policy Weights" })).toBeVisible();
  await page.screenshot({ path: "../../artifacts/dashboard-trace.png", fullPage: true });
});

test("dashboard has no critical accessibility violations", async ({ page }) => {
  await page.goto("/");
  const results = await new AxeBuilder({ page }).analyze();
  expect(results.violations.filter((violation) => violation.impact === "critical")).toEqual([]);
});

test("theme toggle persists and the dashboard remains usable on mobile", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  const themeToggle = page.getByRole("button", { name: "Switch to light theme" });
  await expect(themeToggle).toBeVisible();
  await themeToggle.click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByRole("button", { name: "Switch to dark theme" })).toBeVisible();
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "light");
  await expect(page.getByRole("heading", { name: /Make agent memory accountable/ })).toBeVisible();
});

test("section navigation follows the visible dashboard area", async ({ page }) => {
  await page.goto("/");
  await page.locator('.nav a[href="#evaluation"]').click();
  await expect(page.locator('.nav a[href="#evaluation"]')).toHaveClass(/active/);
  await page.locator('.nav a[href="#settings"]').click();
  await expect(page.locator('.nav a[href="#settings"]')).toHaveClass(/active/);
});

test("memory controls and safety settings respond without errors", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText(/ONLINE/)).toBeVisible();
  await page.getByRole("button", { name: "Preview Pruning" }).click();
  await expect(page.getByText(/candidate.*below utility threshold/)).toBeVisible();
  await page.getByLabel("Search memories").fill("store package");
  await page.getByLabel("Search memories").press("Enter");
  await expect(page.getByRole("heading", { name: "Memory Bank Explorer" })).toBeVisible();
  await expect(page.getByLabel("Retrieved memories per run")).toBeVisible();
  await expect(page.locator("div.alert[role='alert']")).toHaveCount(0);
});
