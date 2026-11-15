import { test, expect } from "@playwright/test";
import { execSync } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(__dirname, "../../..");

test.describe("R-p1-013: Round 2 Real-Data Demo & Offline Rehearsal E2E", () => {
  test.beforeAll(() => {
    execSync("make demo-real", { cwd: repoRoot, stdio: "ignore" });
  });
  test("Step 1: PTAB 7812 Real GIS dataset loads with camera coverage and search opens asset panel", async ({
    page,
  }) => {
    await page.goto("/");
    await expect(page.getByText("GridTrust").first()).toBeVisible();

    // The hero search bar has placeholder matching "Caută"
    const searchInput = page.getByPlaceholder(/Caută/i).first();
    await expect(searchInput).toBeVisible();
    await searchInput.fill("N-P-0001");

    // Click Caută button
    await page.getByRole("button", { name: "Caută" }).first().click();

    // Verify map canvas renders
    await expect(page.locator("canvas.maplibregl-canvas")).toBeVisible();

    // Verify AssetDetailPanel opened for N-P-0001
    await expect(page.locator("aside")).toBeVisible();
    await expect(page.locator("aside").getByRole("heading", { name: "N-P-0001" })).toBeVisible();
    await expect(page.getByText(/Stare date/i)).toBeVisible();
    await expect(page.getByText(/Acoperire surse/i)).toBeVisible();
  });

  test("Step 2: AI Detection and Street View links for detected pole", async ({ page }) => {
    await page.goto("/");
    const searchInput = page.getByPlaceholder(/Caută/i).first();
    await searchInput.fill("N-P-0001");
    await page.getByRole("button", { name: "Caută" }).first().click();

    await expect(page.locator("aside")).toBeVisible();
    await expect(page.locator("aside").getByRole("heading", { name: "N-P-0001" })).toBeVisible();

    // Verify Street View link or button is present
    const streetView = page
      .getByRole("button", { name: "Street View" })
      .or(page.getByRole("link", { name: "Street View" }));
    await expect(streetView.first()).toBeVisible();

    // Verify AI Detection tab is active and shows utility_pole detection info
    await expect(page.getByRole("button", { name: /Detecție AI/i })).toBeVisible();
    await expect(page.getByText(/utility_pole/i).first()).toBeVisible();
  });

  test("Step 3: Route to road access point and Google Maps navigation ('Mergi acolo')", async ({
    page,
  }) => {
    await page.goto("/");
    const searchInput = page.getByPlaceholder(/Caută/i).first();
    await searchInput.fill("N-P-0001");
    await page.getByRole("button", { name: "Caută" }).first().click();

    await expect(page.locator("aside")).toBeVisible();
    await expect(page.locator("aside").getByRole("heading", { name: "N-P-0001" })).toBeVisible();

    // Click "Mergi acolo" button
    const goBtn = page.getByRole("button", { name: /Mergi acolo/i });
    await expect(goBtn).toBeVisible();

    const routePromise = page.waitForResponse(
      (res) => res.url().includes("/api/route/") && res.status() === 200
    );
    await goBtn.click();
    await routePromise;

    // Verify Google Maps navigation link
    const gmapsLink = page.getByRole("link", { name: /Open in Google Maps/i });
    await expect(gmapsLink).toBeVisible();
    const href = await gmapsLink.getAttribute("href");
    expect(href).toContain("google.com/maps");
  });

  test("Step 4: Propuneri / Review queue modal with discrepancy approval", async ({ page }) => {
    await page.goto("/");

    // Open Propuneri modal from header
    const reviewBtn = page.getByRole("button", { name: /Propuneri/i }).first();
    await expect(reviewBtn).toBeVisible();
    await reviewBtn.click();

    // Verify review modal heading
    await expect(page.getByRole("heading", { name: /Propuneri de actualizare/i })).toBeVisible();

    // Check if approve button exists on discrepancy cards
    const approveBtn = page.getByRole("button", { name: /Aprobă schimbarea/i }).first();
    await expect(approveBtn).toBeVisible();

    const decisionPromise = page.waitForResponse(
      (res) => res.url().includes("/decision") && res.request().method() === "POST"
    );
    await approveBtn.click();
    const decisionRes = await decisionPromise;
    expect([200, 409]).toContain(decisionRes.status());
    if (decisionRes.status() === 200) {
      const decJson = await decisionRes.json();
      expect(decJson).toHaveProperty("decision");
    }
  });

  test("Step 5: Upload & Compare panel (T-64, R-p1-012)", async ({ page }) => {
    await page.goto("/");

    // Open Upload & Compare panel ("Încarcă GIS" button)
    const uploadBtn = page.getByRole("button", { name: /Încarcă GIS/i });
    await expect(uploadBtn).toBeVisible();
    await uploadBtn.click();

    // Verify panel header
    await expect(page.getByRole("heading", { name: /Încarcă & compară/i })).toBeVisible();

    // Check active dataset selector is present
    await expect(page.getByRole("heading", { name: /Seturi GIS/i })).toBeVisible();

    // Verify upload button exists
    await expect(page.getByRole("button", { name: "Încarcă", exact: true })).toBeVisible();
  });

  test("Step 6: Offline rehearsal resilience from clean clone", async ({ page }) => {
    // Abort external tile providers to simulate venue with no internet
    await page.route(
      (url) =>
        url.hostname.includes("openstreetmap.org") ||
        url.hostname.includes("arcgisonline.com") ||
        url.hostname.includes("mapillary.com"),
      (route) => route.abort()
    );

    await page.goto("/");

    // Verify app core loads
    await expect(page.getByText("GridTrust").first()).toBeVisible();

    // Verify /api/health succeeds in offline mode
    const healthRes = await page.request.get("/api/health");
    expect(healthRes.status()).toBe(200);
    const healthJson = await healthRes.json();
    expect(healthJson.status).toBe("ok");
    expect(healthJson.llm_mode).toBe("replay");

    // Verify /api/eval endpoint works offline
    const evalRes = await page.request.get("/api/eval");
    expect(evalRes.status()).toBe(200);
    const evalJson = await evalRes.json();
    expect(evalJson).toHaveProperty("per_kind");
  });

  test("Step 7: Smart meter unmapped consumer detection and zone flagging", async ({ page }) => {
    await page.goto("/");

    // Verify quick search chip for smart meter on landing view
    const chip = page.getByRole("button", { name: /Contor nou N-P-0010/i }).first();
    await expect(chip).toBeVisible();
    await chip.click();

    // Verify Zone header indicates smart meter flag on map
    await expect(page.getByText(/De verificat \(smart_meter\)/i).first()).toBeVisible();

    // Verify asset detail panel opens for N-P-0010 with smart meter attribution
    await expect(page.getByText(/N-P-0010/i).first()).toBeVisible();
    await expect(page.getByText(/smart_meter/i).first()).toBeVisible();

    // Open Review Queue modal to confirm smart meter discrepancy proposal
    const reviewBtn = page.getByRole("button", { name: /Propuneri/i }).first();
    await reviewBtn.click();
    await expect(page.getByText(/Consumator nou detectat din contoare inteligente/i).first()).toBeVisible();
  });
});
