import { test, expect } from "@playwright/test";

test.describe("GridTrust 60-second demo (docs/PLAN.md)", () => {
  test("Step 1: Dashboard shows locality KPIs, zones by trust, open changes, and source reliability", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(page.getByText("GridTrust")).toBeVisible();
    await expect(page.getByRole("button", { name: /Dashboard/i })).toBeVisible();

    await page.getByRole("button", { name: /Dashboard/i }).click();

    await expect(
      page.getByRole("heading", { name: /Tablou de Bord GridTrust/i })
    ).toBeVisible();
    await expect(page.getByText("812")).toBeVisible();
    await expect(page.getByText("Closed work orders (WFM)")).toBeVisible();
    await expect(page.getByText("Smart meters AMR/AMI")).toBeVisible();
    await expect(page.getByText("Ground field inspections")).toBeVisible();
  });

  test("Step 2: Inspect red cable E-0451 and view evidence provenance (WO-2291, meter)", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await searchInput.fill("E-0451");

    const cableOption = page.getByText("LES 0.4kV PT 1234 -> CD 31");
    await expect(cableOption).toBeVisible();
    await cableOption.click();

    await expect(page.getByRole("heading", { name: "E-0451" })).toBeVisible();
    await expect(page.getByText(/41(\.0)?/).first()).toBeVisible();
    await expect(page.getByText(/WO-2291/).first()).toBeVisible();
    await expect(page.getByText(/C-000123/).first()).toBeVisible();
  });

  test("Step 3: Review Queue shows D-0007 ghost diff and Approve updates asset count", async ({
    page,
  }) => {
    await page.goto("/");

    await page.getByRole("button", { name: /Revizuire AI|Review Queue/i }).click();

    await expect(
      page.getByRole("heading", { name: /Coadă Revizuire Discrepanțe/i })
    ).toBeVisible();
    await expect(
      page.getByRole("heading", { name: /Cablu LES mutat/i })
    ).toBeVisible();

    await page.getByRole("button", { name: /Aprobă Modificarea/i }).click();

    await expect(page.getByText(/1 active actualizate live/i)).toBeVisible();
  });

  test.fixme(
    "Step 3b: Live reliability bar rises and zone trust moves after approve (requires T-23, T-25)",
    async () => {
      // Enabled when backend decision rescore + live /api/sources & /api/zones land (T-23, T-25).
    }
  );

  test.fixme(
    "Step 4: Batch-reject false Mapillary poles drops Mapillary reliability and updates change feed (requires T-23, T-33, T-41, T-45)",
    async () => {
      // Enabled when batch-reject UI and Mapillary discrepancies/sources land (T-23, T-33, T-41, T-45).
    }
  );

  test.fixme(
    "Step 5: /field on mobile traces house to PT, shows priority check, and photo report updates laptop trust (requires T-44, T-14, T-20)",
    async () => {
      // Enabled when /field route in main.tsx and fieldwork/observation backend land (T-44, T-14, T-20).
    }
  );

  test.fixme(
    "Step 6: make eval prints precision/recall per kind and trust AUC (requires T-42)",
    async () => {
      // Enabled when evaluation CLI/report lands (T-42).
    }
  );
});
