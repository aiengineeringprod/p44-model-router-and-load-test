import { expect, test, type Page } from "@playwright/test";
import path from "node:path";

// Screenshots go to the project's docs folder by default. Override with P44_SHOT_DIR when running from a mirror.
const shotDir = process.env.P44_SCREENSHOT_DIR || process.env.P44_SHOT_DIR || path.resolve(__dirname, "../../docs/screenshots");
const apiKey = process.env.P44_API_KEY || "";

async function connect(page: Page) {
  await page.goto("/");
  await page.getByLabel("API key").fill(apiKey);
  await page.getByRole("button", { name: "Connect" }).click();
  // Wait for a control that only becomes enabled once the session exists. The sidebar label is hidden on phones.
  await expect(page.getByRole("button", { name: "Preview decision" })).toBeEnabled();
}

test.beforeAll(() => {
  if (!apiKey) throw new Error("P44_API_KEY is required for browser scenarios");
});

test("connects, previews a decision, routes a request and shows the evidence", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Preview decision" }).click();
  await expect(page.getByLabel("Routing decision")).toBeVisible();
  await expect(page.getByText("fx-economy-mini").first()).toBeVisible();
  await page.getByRole("button", { name: "Route request" }).click();
  await expect(page.getByText("EXECUTION EVIDENCE")).toBeVisible();
  await expect(page.locator(".evidence-panel").getByText(/Succeeded|Failed|Unknown outcome/).first()).toBeVisible();
  await page.screenshot({ path: path.join(shotDir, "route-workbench.png"), fullPage: true });
});

test("runs a small load test and shows the percentile chart", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "Load Test Lab" }).click();
  await page.getByRole("spinbutton", { name: "Requests" }).fill("50");
  await page.getByRole("spinbutton", { name: "Concurrency" }).fill("4");
  await page.getByRole("button", { name: "Run load test" }).click();
  await expect(page.getByRole("img", { name: /Latency p50, p95 and p99/ })).toBeVisible({ timeout: 60_000 });
  await expect(page.getByText("THROUGHPUT")).toBeVisible();
  await expect(page.getByText(/50 requests in/)).toBeVisible();
  await expect(page.getByRole("button", { name: "Run load test" })).toBeEnabled();
  await page.screenshot({ path: path.join(shotDir, "load-test.png"), fullPage: true });
});

test("knowledge base, source explainer, API explorer and quiz are reachable", async ({ page }) => {
  await connect(page);
  await page.getByRole("button", { name: "About this Project" }).click();
  await expect(page.getByRole("heading", { name: "About this Project" })).toBeVisible();
  await page.screenshot({ path: path.join(shotDir, "knowledge-base.png"), fullPage: true });

  await page.getByRole("button", { name: "Code Explained" }).click();
  await expect(page.locator("pre.source-code")).toContainText("def", { timeout: 15_000 });
  await page.screenshot({ path: path.join(shotDir, "code-explained.png"), fullPage: true });

  await page.getByRole("button", { name: "API Explorer" }).click();
  await expect(page.getByText("/api/v1/routes").first()).toBeVisible({ timeout: 15_000 });
  await page.screenshot({ path: path.join(shotDir, "api-explorer.png"), fullPage: true });

  await page.getByRole("button", { name: "Check My Understanding" }).click();
  await expect(page.getByRole("heading", { name: "Check My Understanding" })).toBeVisible();
  const questions = page.locator("article.question");
  await expect(questions.nth(6)).toBeVisible();
  const count = await questions.count();
  expect(count).toBeGreaterThanOrEqual(7);
  for (let index = 0; index < count; index += 1) await questions.nth(index).getByRole("button").first().click();
  await page.getByRole("button", { name: `Check all ${count} answers` }).click();
  await expect(page.locator(".quiz-score[role='status']")).toContainText(`/ ${count} correct`);
  await page.screenshot({ path: path.join(shotDir, "understanding.png"), fullPage: true });
});

test("the workbench stays usable at phone width without horizontal scrolling", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await connect(page);
  await page.getByRole("button", { name: "Preview decision" }).click();
  await expect(page.getByLabel("Routing decision")).toBeVisible();
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
  expect(overflow).toBeLessThanOrEqual(2);
  await page.screenshot({ path: path.join(shotDir, "mobile.png"), fullPage: true });
});
