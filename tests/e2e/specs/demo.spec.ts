import { test, expect } from "@playwright/test";

test.describe("GridTrust 60-second demo (docs/PLAN.md)", () => {
  test("Step 1: Map and Dashboard load real /api/network, /api/zones, and /api/sources", async ({
    page,
  }) => {
    const pageErrors: string[] = [];
    page.on("pageerror", (err) => pageErrors.push(err.message));

    const networkPromise = page.waitForResponse(
      (res) => res.url().includes("/api/network") && res.request().method() === "GET"
    );
    const zonesPromise = page.waitForResponse(
      (res) => res.url().includes("/api/zones") && res.request().method() === "GET"
    );

    await page.goto("/");

    const [networkRes, zonesRes] = await Promise.all([networkPromise, zonesPromise]);
    expect(networkRes.status()).toBe(200);
    const networkJson = await networkRes.json();
    expect(networkJson.nodes.features.length).toBeGreaterThanOrEqual(100);
    expect(networkJson.edges.features.length).toBeGreaterThanOrEqual(100);
    expect(networkJson.clients.features.length).toBeGreaterThanOrEqual(30);

    expect(zonesRes.status()).toBe(200);
    const zonesJson = await zonesRes.json();
    expect(zonesJson.features.length).toBe(3);
    expect(
      zonesJson.features.some((f: { properties: { id: string } }) => f.properties.id === "Z-N-PT-0012")
    ).toBe(true);

    await expect(page.getByText("GridTrust")).toBeVisible();
    await expect(page.locator("canvas.maplibregl-canvas")).toBeVisible();
    await expect(page.getByRole("button", { name: /Heatmap Încredere/i })).toBeVisible();

    const sourcesPromise = page.waitForResponse(
      (res) => res.url().includes("/api/sources") && res.request().method() === "GET"
    );
    const n1Promise = page.waitForResponse(
      (res) => res.url().includes("/api/n1") && res.request().method() === "GET"
    );

    await page.getByRole("button", { name: /Dashboard/i }).click();

    const [sourcesRes, n1Res] = await Promise.all([sourcesPromise, n1Promise]);
    expect(sourcesRes.status()).toBe(200);
    const sourcesJson = await sourcesRes.json();
    expect(sourcesJson.items.length).toBeGreaterThanOrEqual(8);
    const fieldCrew = sourcesJson.items.find((s: { id: string }) => s.id === "field_crew");
    expect(fieldCrew).toBeTruthy();
    expect(fieldCrew.n_obs).toBeGreaterThan(0);

    expect(n1Res.status()).toBe(200);

    await expect(
      page.getByRole("heading", { name: /Tablou de Bord GridTrust/i })
    ).toBeVisible();
    await expect(page.getByText("Field crew report (on site, photo)")).toBeVisible();
    await expect(page.getByText("Closed work orders (WFM)")).toBeVisible();
    await expect(page.getByText("Smart-meter registry (meter to PT)")).toBeVisible();
    await expect(page.getByText("PIF / reception report (as-built)")).toBeVisible();
    await expect(
      page.getByText(/radial: no MV fault has an alternate path in the GIS/i)
    ).toBeVisible();
    expect(pageErrors).toEqual([]);
  });

  test.fixme(
    "Step 1b: Dashboard KPIs and change feed use live /api/kpis and /api/changes without mock fallback (requires T-25)",
    async () => {
      // Blocked until /api/kpis and /api/changes land in p2 T-25 (currently 404).
    }
  );

  test("Step 2: Search and inspect real assets via /api/search and /api/assets/{id}", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);

    const spSearchPromise = page.waitForResponse(
      (res) => res.url().includes("/api/search?q=N-SP-0123") && res.request().method() === "GET"
    );
    await searchInput.fill("N-SP-0123");
    const spSearchRes = await spSearchPromise;
    expect(spSearchRes.status()).toBe(200);
    const spSearchJson = await spSearchRes.json();
    expect(
      spSearchJson.results.some((r: { id: string }) => r.id === "N-SP-0123")
    ).toBe(true);

    const spDetailPromise = page.waitForResponse(
      (res) => res.url().includes("/api/assets/N-SP-0123") && res.request().method() === "GET"
    );
    await page.getByText("Bransament Str. Florilor 12").click();
    const spDetailRes = await spDetailPromise;
    expect(spDetailRes.status()).toBe(200);
    const spDetailJson = await spDetailRes.json();
    expect(spDetailJson.asset.id).toBe("N-SP-0123");
    expect(spDetailJson.asset.zone_id).toBe("Z-N-PT-0012");

    await expect(
      page.getByRole("heading", { name: "Bransament Str. Florilor 12" })
    ).toBeVisible();
    await expect(page.getByText("N-SP-0123").first()).toBeVisible();
    await page.getByRole("button", { name: /Atribute/i }).click();
    await expect(page.getByText("Z-N-PT-0012").first()).toBeVisible();

    const cableSearchPromise = page.waitForResponse(
      (res) => res.url().includes("/api/search?q=E-0451") && res.request().method() === "GET"
    );
    await searchInput.fill("E-0451");
    const cableSearchRes = await cableSearchPromise;
    expect(cableSearchRes.status()).toBe(200);
    const cableSearchJson = await cableSearchRes.json();
    expect(
      cableSearchJson.results.some((r: { id: string }) => r.id === "E-0451")
    ).toBe(true);

    const cableDetailPromise = page.waitForResponse(
      (res) => res.url().includes("/api/assets/E-0451") && res.request().method() === "GET"
    );
    await page.getByText(/E-0451/).first().click();
    const cableDetailRes = await cableDetailPromise;
    expect(cableDetailRes.status()).toBe(200);
    const cableDetailJson = await cableDetailRes.json();
    expect(cableDetailJson.asset.id).toBe("E-0451");
    expect(cableDetailJson.techspec.spec_code).toBe("TS-88812");

    await expect(page.getByRole("heading", { name: "E-0451" })).toBeVisible();
    await page.getByRole("button", { name: /Încredere & Spec/i }).click();
    await expect(page.getByText("TS-88812")).toBeVisible();
    await expect(page.getByText(/150 mm²/i)).toBeVisible();
  });

  test("Step 2b (Trace): Trace service point N-SP-0123 to PT via real /api/trace/{id}", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await searchInput.fill("N-SP-0123");
    await page.getByText("Bransament Str. Florilor 12").click();
    await expect(
      page.getByRole("heading", { name: "Bransament Str. Florilor 12" })
    ).toBeVisible();

    const tracePromise = page.waitForResponse(
      (res) => res.url().includes("/api/trace/N-SP-0123") && res.request().method() === "GET"
    );
    await page.getByRole("button", { name: /Urmărește Traseu spre PT/i }).click();

    const traceRes = await tracePromise;
    expect(traceRes.status()).toBe(200);
    const traceJson = await traceRes.json();
    expect(traceJson.asset_id).toBe("N-SP-0123");
    expect(traceJson.pt_id).toBe("N-PT-0012");
    expect(traceJson.length_m).toBeGreaterThan(0);
    expect(traceJson.path).toContain("N-PT-0012");

    await expect(
      page.getByRole("heading", { name: /Traseu Rețea Branșament/i })
    ).toBeVisible();
    await expect(page.getByText("N-PT-0012", { exact: true })).toBeVisible();
    await expect(page.getByText(`${traceJson.length_m} m`)).toBeVisible();
    await expect(
      page.getByRole("link", { name: /Navigare Google Maps spre PT/i })
    ).toHaveAttribute("href", /google\.com\/maps\/dir\/\?api=1&destination=/);
  });

  test.fixme(
    "Step 3: Review Queue loads live /api/discrepancies and approves D-0007 via POST /api/discrepancies/{id}/decision, updating zone trust and reliability (requires T-23, T-25)",
    async () => {
      // Blocked until /api/discrepancies, POST /api/discrepancies/{id}/decision, and TrustEngine rescore land (T-23, T-25).
    }
  );

  test.fixme(
    "Step 3b: Approved decision exports GeoJSON FeatureCollection with provenance via /api/export/changeset (requires T-15, T-23)",
    async () => {
      // Blocked until /api/export/changeset lands in p2 (T-15, T-23).
    }
  );

  test.fixme(
    "Step 4: Batch-reject false Mapillary poles drops Mapillary reliability and updates /api/changes (requires T-23, T-25, T-45)",
    async () => {
      // Blocked until batch-decision backend and live /api/changes + Mapillary discrepancies land (T-23, T-25, T-45).
    }
  );

  test.fixme(
    "Step 5: /field shows priority tasks from /api/fieldwork, traces house to PT, and photo report updates laptop trust (requires T-14, T-20, T-23)",
    async () => {
      // Blocked until /api/fieldwork (T-14) and TrustEngine rescore (T-23) land.
    }
  );

  test.fixme(
    "Step 6: make eval / /api/eval prints precision/recall per kind and trust AUC (requires T-42)",
    async () => {
      // Blocked until /api/eval HTTP endpoint is wired (CLI make eval is T-42).
    }
  );
});
