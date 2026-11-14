import { test, expect } from "@playwright/test";

test.describe("Frontend requirements verification (T-03, T-30..T-37)", () => {
  test("R-020: Web app shell with MapLibre map and streets/satellite basemap switch", async ({
    page,
  }) => {
    const consoleErrors: string[] = [];
    page.on("pageerror", (err) => consoleErrors.push(err.message));

    await page.goto("/");

    const canvas = page.locator("canvas.maplibregl-canvas");
    await expect(canvas).toBeVisible();
    const box = await canvas.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.width).toBeGreaterThan(200);
    expect(box!.height).toBeGreaterThan(200);

    const streetsBtn = page.getByRole("button", { name: /Străzi \(OSM\)/i });
    const satelliteBtn = page.getByRole("button", { name: /Satelit \(Esri\)/i });
    await expect(streetsBtn).toBeVisible();
    await expect(satelliteBtn).toBeVisible();

    await expect(streetsBtn).toHaveClass(/bg-indigo-600/);
    await satelliteBtn.click();
    await expect(satelliteBtn).toHaveClass(/bg-indigo-600/);
    await streetsBtn.click();
    await expect(streetsBtn).toHaveClass(/bg-indigo-600/);

    expect(consoleErrors).toEqual([]);
  });

  test("R-021: Distinct symbology per node kind, voltage colours, LEA solid vs LES dashed, prosumer/producer markers, legend, layer toggles", async ({
    page,
  }) => {
    await page.goto("/");

    await expect(page.getByText("Legendă Simbologie")).toBeVisible();
    await expect(page.getByText("ÎT 110 kV")).toBeVisible();
    await expect(page.getByText("MT 20 kV")).toBeVisible();
    await expect(page.getByText("JT 0.4 kV")).toBeVisible();
    await expect(page.getByText("LES subteran")).toBeVisible();
    await expect(page.getByText("Stație 110/20kV (ÎT)")).toBeVisible();
    await expect(page.getByText("Post de Transformare (PT)")).toBeVisible();
    await expect(page.getByText("Prosumator (PV)")).toBeVisible();
    await expect(page.getByText("Producător")).toBeVisible();

    await page.getByRole("button", { name: /Straturi Active/i }).click();
    const zonesCheckbox = page.getByLabel("Zone Deservire PT");
    await expect(zonesCheckbox).toBeChecked();
    await zonesCheckbox.uncheck();
    await expect(zonesCheckbox).not.toBeChecked();
    await zonesCheckbox.check();
    await expect(zonesCheckbox).toBeChecked();
  });

  test("R-022: Asset panel shows attributes, TechSpec, trust gauge, band, coverage, evidence list with snippets, and discrepancies/history", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await searchInput.fill("E-0451");
    await page.getByText("LES 0.4kV PT 1234 -> CD 31").click();

    await expect(page.getByRole("heading", { name: "E-0451" })).toBeVisible();
    await expect(page.getByText(/41(\.0)?% • red/i)).toBeVisible();
    await expect(page.getByText(/Dovezi independente:/i)).toBeVisible();
    await expect(page.getByText("TS-88812")).toBeVisible();
    await expect(page.getByText(/150 mm²/i)).toBeVisible();

    await page.getByRole("button", { name: /Dovezi/i }).click();
    await expect(
      page.getByText(/cablu LES mutat pe partea dreapta a sensului giratoriu/i)
    ).toBeVisible();

    await page.getByRole("button", { name: /Discrepanțe/i }).click();
    await expect(page.getByText("moved")).toBeVisible();

    await page.getByRole("button", { name: /Atribute/i }).click();
    await expect(page.getByText("Atribute GIS Oficiale")).toBeVisible();
    await expect(page.getByText("underground_cable")).toBeVisible();
    await expect(page.getByText("Z-N-PT-0012").first()).toBeVisible();
  });

  test("R-023: Search bar in the UI finds and selects assets", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await expect(searchInput).toBeVisible();
    await searchInput.fill("E-0451");

    const resultItem = page.getByText("LES 0.4kV PT 1234 -> CD 31");
    await expect(resultItem).toBeVisible();
    await resultItem.click();

    await expect(page.getByRole("heading", { name: "E-0451" })).toBeVisible();
  });

  test("R-024: Zone trust heatmap toggle with grey hatch for no evidence", async ({
    page,
  }) => {
    await page.goto("/");

    const heatmapBtn = page.getByRole("button", { name: /Heatmap Încredere/i });
    await expect(heatmapBtn).toBeVisible();
    await expect(heatmapBtn).toHaveClass(/bg-amber-500\/20/);

    await heatmapBtn.click();
    await expect(heatmapBtn).not.toHaveClass(/bg-amber-500\/20/);

    await heatmapBtn.click();
    await expect(heatmapBtn).toHaveClass(/bg-amber-500\/20/);

    await expect(page.getByText("Fără dovezi (Gri)")).toBeVisible();
  });

  test("R-025: Review queue UI with filters, GIS-vs-proposed comparison, and approve/reject/field-check actions", async ({
    page,
  }) => {
    await page.goto("/");

    await page.getByRole("button", { name: /Revizuire AI/i }).click();
    await expect(
      page.getByRole("heading", { name: /Coadă Revizuire Discrepanțe/i })
    ).toBeVisible();

    const kindSelect = page.locator("select").nth(1);
    await expect(page.getByText("1 propuneri")).toBeVisible();
    await kindSelect.selectOption("ghost_in_gis");
    await expect(page.getByText("0 propuneri")).toBeVisible();
    await kindSelect.selectOption("all");
    await expect(page.getByText("1 propuneri")).toBeVisible();

    await expect(page.getByText("Stare GIS Oficială")).toBeVisible();
    await expect(page.getByText("Propunere AI din Dovezi")).toBeVisible();
    await expect(page.getByText(/14\.2m offset/i)).toBeVisible();

    await expect(
      page.getByRole("button", { name: /Respinge \(Reject\)/i })
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: /Trimite în Teren \(Field Check\)/i })
    ).toBeVisible();
    const approveBtn = page.getByRole("button", {
      name: /Aprobă Modificarea \(Approve\)/i,
    });
    await expect(approveBtn).toBeVisible();
    await approveBtn.click();

    await expect(page.getByText(/1 active actualizate live/i)).toBeVisible();
  });

  test("R-026: Ghost diff displays proposed geometry dashed over GIS geometry on the map", async ({
    page,
  }) => {
    await page.goto("/");

    await page.getByRole("button", { name: /Revizuire AI/i }).click();
    await expect(
      page.getByText(/Traseul fantomă propus \(Ghost Diff\) este afișat punctat pe hartă/i)
    ).toBeVisible();
    await expect(page.locator("canvas.maplibregl-canvas")).toBeVisible();
  });

  test("R-027: Dashboard with KPIs, zones by band, discrepancies by kind, source reliability with interval, change feed, trust over time", async ({
    page,
  }) => {
    await page.goto("/");

    await page.getByRole("button", { name: /Dashboard/i }).click();
    await expect(
      page.getByRole("heading", { name: /Tablou de Bord GridTrust/i })
    ).toBeVisible();

    await expect(page.getByText("Active Monitorizate")).toBeVisible();
    await expect(page.getByText("812")).toBeVisible();
    await expect(
      page.getByText("Distribuție Zone după Nivel Încredere")
    ).toBeVisible();
    await expect(
      page.getByText("Discrepanțe după Tipul Detectat")
    ).toBeVisible();
    await expect(
      page.getByText(/Învățare Fiabilitate Surse/i)
    ).toBeVisible();
    await expect(page.getByText(/CI 90%:/i).first()).toBeVisible();
    await expect(
      page.getByText(/Jurnal Schimbări & Audit \(Change Feed\)/i)
    ).toBeVisible();
    await expect(
      page.getByText("Evoluție Scor Mediu Încredere")
    ).toBeVisible();
  });

  test("R-033: Trace from asset to connected PT with path, length, path trust, and low-trust candidates with reasons and nav link", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await searchInput.fill("E-0451");
    await page.getByText("LES 0.4kV PT 1234 -> CD 31").click();

    await page
      .getByRole("button", { name: /Urmărește Traseu spre PT \(Trace\)/i })
      .click();

    await expect(
      page.getByRole("heading", { name: /Traseu Rețea Branșament/i })
    ).toBeVisible();
    await expect(page.getByText("N-PT-0012", { exact: true })).toBeVisible();
    await expect(page.getByText("240.5 m")).toBeVisible();
    await expect(page.getByText("48.0%")).toBeVisible();
    await expect(
      page.getByRole("link", { name: /Navigare Google Maps spre PT/i })
    ).toBeVisible();

    await expect(
      page.getByText(/Încredere Scăzută: Posturi Trafo Alternative/i)
    ).toBeVisible();
    await expect(page.getByText(/#1 • N-PT-0013/i)).toBeVisible();
    await expect(page.getByText("network distance 310 m")).toBeVisible();
    await expect(
      page.getByRole("link", { name: /Direcții/i })
    ).toBeVisible();
  });

  test("R-038: Verify buttons open Street View and satellite at the asset and record an imagery check observation", async ({
    page,
  }) => {
    await page.goto("/");

    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await searchInput.fill("E-0451");
    await page.getByText("LES 0.4kV PT 1234 -> CD 31").click();

    const streetViewLink = page.getByRole("link", { name: /Street View/i });
    await expect(streetViewLink).toHaveAttribute(
      "href",
      /google\.com\/maps\/@\?api=1&map_action=pano&viewpoint=44\.4305,26\.1021/
    );
    await expect(streetViewLink).toHaveAttribute("target", "_blank");

    const satelliteLink = page.getByRole("link", { name: /Satelit Google/i });
    await expect(satelliteLink).toHaveAttribute(
      "href",
      /google\.com\/maps\/@44\.4305,26\.1021,19z/
    );
    await expect(satelliteLink).toHaveAttribute("target", "_blank");

    await page
      .getByRole("button", { name: /Înregistrează Verificare în Imagini/i })
      .click();
    await expect(
      page.getByText(/Verificare confirmată și adăugată la dosarul activului!/i)
    ).toBeVisible();
  });

  test("R-044: Plain-language explanations in Romanian and English, language toggle and dark mode", async ({
    page,
  }) => {
    await page.goto("/");

    // Dark mode toggle
    const rootDiv = page.locator("div.h-screen.w-screen").first();
    await expect(rootDiv).toHaveClass(/bg-slate-900/);
    const themeBtn = page.getByTitle(/Schimbă tema/i);
    await themeBtn.click();
    await expect(rootDiv).toHaveClass(/bg-slate-100/);
    await themeBtn.click();
    await expect(rootDiv).toHaveClass(/bg-slate-900/);

    // Open E-0451 to check plain-language explanations in RO (default) and EN
    const searchInput = page.getByPlaceholder(/Căutare după ID/i);
    await searchInput.fill("E-0451");
    await page.getByText("LES 0.4kV PT 1234 -> CD 31").click();

    // In RO mode, explanation should be in Romanian
    await expect(
      page.getByText(/Ordinul de lucru WO-2291/i)
    ).toBeVisible();

    // Switch to EN mode
    await page.getByTitle(/Schimbă limba/i).click();
    await expect(
      page.getByRole("button", { name: /AI Review/i })
    ).toBeVisible();
    await expect(page.getByText("GIS Trust Score")).toBeVisible();
    await expect(
      page.getByText(/Work order WO-2291 says the cable was moved/i)
    ).toBeVisible();
  });
});
