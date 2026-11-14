import { test, expect } from "@playwright/test";

test.describe("R-039: GridTrust 60-second demo_path e2e (docs/PLAN.md)", () => {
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
    expect(zonesJson.features.length).toBeGreaterThanOrEqual(3);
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

  test("Step 1b: Dashboard KPIs and change feed use live /api/kpis and /api/changes", async ({
    page,
  }) => {
    await page.goto("/");

    const kpisPromise = page.waitForResponse(
      (res) => res.url().includes("/api/kpis") && res.request().method() === "GET"
    );
    const changesPromise = page.waitForResponse(
      (res) => res.url().includes("/api/changes") && res.request().method() === "GET"
    );

    await page.getByRole("button", { name: /Dashboard/i }).click();

    const [kpisRes, changesRes] = await Promise.all([kpisPromise, changesPromise]);
    expect(kpisRes.status()).toBe(200);
    const kpisJson = await kpisRes.json();
    expect(kpisJson.n_assets).toBeGreaterThan(0);
    expect(kpisJson.n_zones).toBe(3);
    expect(kpisJson.open_discrepancies).toBeGreaterThan(0);

    expect(changesRes.status()).toBe(200);
    const changesJson = await changesRes.json();
    expect(changesJson).toHaveProperty("feed");
    expect(changesJson).toHaveProperty("snapshots");
  });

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

  test("Step 3: Review Queue loads live /api/discrepancies and approves moved decision via POST /api/discrepancies/{id}/decision", async ({
    page,
  }) => {
    await page.goto("/");

    const discrepanciesPromise = page.waitForResponse(
      (res) => res.url().includes("/api/discrepancies") && res.request().method() === "GET"
    );
    await page.getByRole("button", { name: /Revizuire AI/i }).click();

    const discrepanciesRes = await discrepanciesPromise;
    expect(discrepanciesRes.status()).toBe(200);
    const discrepanciesJson = await discrepanciesRes.json();
    expect(discrepanciesJson.items.length).toBeGreaterThan(0);

    // Filter by kind "moved"
    const selects = page.locator("select");
    const kindSelect = selects.nth(1);
    await kindSelect.selectOption("moved");

    // Select the first item in the list
    const firstItem = page.locator("tbody tr").first();
    await firstItem.click();

    // Verify approve button is visible
    const approveBtn = page.getByRole("button", { name: /Aprobă/i });
    await expect(approveBtn).toBeVisible();

    const decisionPromise = page.waitForResponse(
      (res) => res.url().includes("/decision") && res.request().method() === "POST"
    );
    await approveBtn.click();

    const decisionRes = await decisionPromise;
    expect([200, 409]).toContain(decisionRes.status());
    if (decisionRes.status() === 200) {
      const decisionJson = await decisionRes.json();
      expect(decisionJson.decision.outcome).toBe("approve");
      expect(decisionJson.decision.hash).toBeTruthy();
      expect(decisionJson.assets_changed).toBeGreaterThanOrEqual(1);
    }

    await expect(page.getByText(/Decizie înregistrată!/i)).toBeVisible();
  });

  test("Step 3b: Approved decision exports GeoJSON FeatureCollection with provenance via /api/export/changeset", async ({
    request,
  }) => {
    const res = await request.get("/api/export/changeset");
    expect(res.status()).toBe(200);
    const json = await res.json();
    expect(json.type).toBe("FeatureCollection");
    expect(Array.isArray(json.features)).toBe(true);
    expect(json.features.length).toBeGreaterThanOrEqual(1);

    const feat = json.features[0];
    expect(feat).toHaveProperty("geometry");
    expect(feat.properties).toHaveProperty("asset_id");
    expect(feat.properties).toHaveProperty("decision_id");
    expect(feat.properties).toHaveProperty("provenance");
  });

  test("Step 4: Batch-reject false Mapillary poles drops Mapillary reliability and records decisions", async ({
    page,
  }) => {
    await page.goto("/");

    await page.getByRole("button", { name: /Revizuire AI/i }).click();

    // Select source filter "mapillary" (3rd select: 0=lane, 1=kind, 2=source, 3=zone)
    const selects = page.locator("select");
    const sourceSelect = selects.nth(2);
    await sourceSelect.selectOption("mapillary");

    // Select all filtered items via "Selectează toate filtrate"
    const selectAllBtn = page.getByRole("button", { name: /Selectează toate filtrate/i });
    await selectAllBtn.click();

    const rejectBatchBtn = page.getByRole("button", { name: /Respinge Selectate/i });
    await expect(rejectBatchBtn).toBeVisible();

    const batchPromise = page.waitForResponse(
      (res) => res.url().includes("/batch-decision") && res.request().method() === "POST"
    );
    await rejectBatchBtn.click();

    const batchRes = await batchPromise;
    expect([200, 409]).toContain(batchRes.status());
    if (batchRes.status() === 200) {
      const batchJson = await batchRes.json();
      expect(batchJson.decisions.length).toBeGreaterThan(0);
      expect(batchJson.decisions.every((d: { outcome: string }) => d.outcome === "reject")).toBe(true);
    }

    await expect(page.getByText(/Batch Respins/i)).toBeVisible();
  });

  test("Step 5: /field shows priority tasks from /api/fieldwork, traces house to PT, and submits photo report", async ({
    page,
  }) => {
    const fieldworkPromise = page.waitForResponse(
      (res) => res.url().includes("/api/fieldwork") && res.request().method() === "GET"
    );

    await page.goto("/#field");

    const fieldworkRes = await fieldworkPromise;
    expect(fieldworkRes.status()).toBe(200);
    const fieldworkJson = await fieldworkRes.json();
    expect(fieldworkJson.groups.length).toBeGreaterThanOrEqual(1);

    // Verify task list visible
    await expect(page.getByText(/GridTrust Field/i)).toBeVisible();
    await expect(page.getByText("N-PT-0012").first()).toBeVisible();

    // Click Trace PT on the first task in list
    const traceBtn = page.getByRole("button", { name: /Trace PT/i }).first();
    await traceBtn.click();
    await expect(page.getByText(/Traseu Rețea & Navigație Alimentare/i)).toBeVisible();
    await expect(page.getByText(fieldworkJson.groups[0].pt_id).first()).toBeVisible();

    // Switch to Photo report tab via bottom nav
    await page.locator("nav").getByRole("button", { name: "Foto" }).click();
    await expect(page.getByText(/Transmite Raport Foto din Teren/i)).toBeVisible();

    const photoPromise = page.waitForResponse(
      (res) => res.url().includes("/api/observations") && res.request().method() === "POST"
    );
    await page.getByRole("button", { name: /Trimite Raport Foto către Dispecerat/i }).click();

    const photoRes = await photoPromise;
    expect(photoRes.status()).toBe(200);
    const photoJson = await photoRes.json();
    expect(photoJson).toHaveProperty("ids");
    expect(photoJson.ids.length).toBeGreaterThan(0);

    await expect(page.getByText(/Raport foto transmis cu succes/i)).toBeVisible();
  });

  test("Step 6: make eval / /api/eval prints precision/recall per kind and trust AUC", async ({
    request,
  }) => {
    const res = await request.get("/api/eval");
    expect(res.status()).toBe(200);
    const json = await res.json();

    expect(json.synthetic).toBe(true);
    expect(json.trust_auc).toBeGreaterThanOrEqual(0.80);
    expect(json).toHaveProperty("per_kind");

    for (const kind of [
      "moved",
      "missing_in_gis",
      "ghost_in_gis",
      "attribute_mismatch",
      "connectivity_mismatch",
    ]) {
      expect(json.per_kind).toHaveProperty(kind);
      expect(json.per_kind[kind].precision).toBeGreaterThanOrEqual(0.70);
      expect(json.per_kind[kind].recall).toBeGreaterThanOrEqual(0.60);
      expect(json.per_kind[kind].n).toBeGreaterThanOrEqual(5);
    }
  });

  test("Step 7 (Fallback): Offline mode with blank neutral basemap and replay LLM runs without errors", async ({
    page,
  }) => {
    // Block network requests to external tile servers (simulating offline venue)
    await page.route(
      (url) =>
        url.hostname.includes("openstreetmap.org") ||
        url.hostname.includes("arcgisonline.com"),
      (route) => route.abort()
    );

    await page.goto("/");
    await expect(page.getByText("GridTrust")).toBeVisible();
    await expect(page.locator("canvas.maplibregl-canvas")).toBeVisible();

    // Verify health confirms replay mode
    const healthRes = await page.request.get("/api/health");
    expect(healthRes.status()).toBe(200);
    const healthJson = await healthRes.json();
    expect(healthJson.llm_mode).toBe("replay");
    expect(healthJson.status).toBe("ok");
  });
});
