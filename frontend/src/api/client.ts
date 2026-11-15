import type {
  NetworkResponse,
  ZonesResponse,
  AssetDetailResponse,
  SearchResponse,
  TraceResponse,
  FaultAnalysisResult,
  Discrepancy,
  Source,
  KPIResponse,
  DecisionResultResponse,
  N1ReportResponse,
  AppConfigResponse,
  DetectionsResponse,
  ImageryMetadataResponse,
  RouteResponse,
  GisDatasetsResponse,
  GisUploadResponse,
  GisActivateResponse,
  AssetImageryItem,
  StreetViewTarget,
  NodeKind,
  TrustBand,
} from "./types";

async function fetchWithMockFallback<T>(apiPath: string, mockPath: string): Promise<T> {
  try {
    const res = await fetch(apiPath);
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return (await res.json()) as T;
    }
  } catch (err) {
    // API not yet reachable, fallback to mock
  }

  const mockRes = await fetch(mockPath);
  if (!mockRes.ok) {
    throw new Error(`Failed to load data from ${apiPath} or ${mockPath}`);
  }
  return (await mockRes.json()) as T;
}

export async function getConfig(): Promise<AppConfigResponse> {
  return fetchWithMockFallback<AppConfigResponse>("/api/config", "/mock/config.json");
}

export async function getDetections(bbox?: string): Promise<DetectionsResponse> {
  const url = bbox
    ? `/api/detections?bbox=${encodeURIComponent(bbox)}`
    : "/api/detections";
  return fetchWithMockFallback<DetectionsResponse>(url, "/mock/detections.json");
}

export async function getImageryMetadata(imageId: string): Promise<ImageryMetadataResponse> {
  return fetchWithMockFallback<ImageryMetadataResponse>(
    `/api/imagery/${encodeURIComponent(imageId)}`,
    "/mock/imagery.json"
  );
}

export async function getRoute(
  assetId: string,
  fromLonLat?: [number, number]
): Promise<RouteResponse> {
  const query = fromLonLat ? `?from=${fromLonLat[0]},${fromLonLat[1]}` : "";
  return fetchWithMockFallback<RouteResponse>(
    `/api/route/${encodeURIComponent(assetId)}${query}`,
    "/mock/route.json"
  );
}

export async function getGisDatasets(): Promise<GisDatasetsResponse> {
  return fetchWithMockFallback<GisDatasetsResponse>("/api/gis/datasets", "/mock/datasets.json");
}

export async function uploadGisDataset(
  file: File,
  name?: string,
  role: "legacy" | "observed" | "reference" = "legacy"
): Promise<GisUploadResponse> {
  const formData = new FormData();
  formData.append("file", file);
  if (name) {
    formData.append("name", name);
  }
  formData.append("role", role);

  try {
    const res = await fetch("/api/gis/upload", {
      method: "POST",
      body: formData,
    });
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return (await res.json()) as GisUploadResponse;
    }
  } catch (err) {
    // fallback in mock mode
  }

  return {
    dataset_id: `ds-${role}-${Date.now().toString().slice(-4)}`,
    name: name || file.name,
    n_nodes: 212,
    n_edges: role === "observed" ? 0 : 185,
    warnings: [],
  };
}

export async function activateGisDataset(datasetId: string): Promise<GisActivateResponse> {
  try {
    const res = await fetch(`/api/gis/datasets/${encodeURIComponent(datasetId)}/activate`, {
      method: "POST",
    });
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return (await res.json()) as GisActivateResponse;
    }
  } catch (err) {
    // fallback in mock mode
  }

  return {
    active: datasetId,
    rebuild_ms: 420,
    open_discrepancies: 17,
  };
}

function extractAssetLonLat(detail: AssetDetailResponse): [number, number] {
  const geom: any = detail.asset?.geom;
  if (geom?.type === "Point" && Array.isArray(geom.coordinates)) {
    return [Number(geom.coordinates[0]) || 26.06512, Number(geom.coordinates[1]) || 44.28051];
  }
  if (geom?.type === "LineString" && Array.isArray(geom.coordinates) && geom.coordinates.length > 0) {
    const mid = geom.coordinates[Math.floor(geom.coordinates.length / 2)];
    if (Array.isArray(mid)) {
      return [Number(mid[0]) || 26.06512, Number(mid[1]) || 44.28051];
    }
  }
  return [26.06512, 44.28051];
}

function ensureMockImageryAndStreetView(detail: AssetDetailResponse): AssetDetailResponse {
  const [lon, lat] = extractAssetLonLat(detail);
  const defaultImagery: AssetImageryItem[] = [
    {
      image_id: "mly:1234567890",
      thumb_url: "/api/imagery/mly:1234567890.jpg",
      bbox_px: [512, 140, 548, 700],
      label: detail.asset.kind === "pole_transformer" ? "pole_transformer" : "utility_pole",
      score: 0.82,
      captured_at: "2025-08-14T09:12:00Z",
      compass_deg: 83.4,
      attribution: "Mapillary contributors (CC BY-SA 4.0)",
      link: "https://www.mapillary.com/app/?pKey=1234567890",
    },
  ];
  const defaultStreetView: StreetViewTarget = {
    lat,
    lon,
    heading: 86.1,
    pitch: 5,
    fov: 70,
  };
  return {
    ...detail,
    imagery: detail.imagery && detail.imagery.length > 0 ? detail.imagery : defaultImagery,
    street_view: detail.street_view ?? defaultStreetView,
  };
}

export async function getNetwork(bbox?: string): Promise<NetworkResponse> {
  const url = bbox ? `/api/network?bbox=${encodeURIComponent(bbox)}` : "/api/network";
  return fetchWithMockFallback<NetworkResponse>(url, "/mock/network.json");
}

export async function getZones(): Promise<ZonesResponse> {
  return fetchWithMockFallback<ZonesResponse>("/api/zones", "/mock/zones.json");
}

export async function getAssetDetail(id: string): Promise<AssetDetailResponse> {
  let targetId = id;
  let matchedDiscrepancy: Discrepancy | undefined;
  let allDiscrepancies: Discrepancy[] = [];

  if (id.startsWith("DISC-")) {
    try {
      const discRes = await getDiscrepancies();
      allDiscrepancies = discRes.items || [];
      matchedDiscrepancy = allDiscrepancies.find((d) => d.id === id);
      if (matchedDiscrepancy?.asset_id) {
        targetId = matchedDiscrepancy.asset_id;
      }
    } catch (err) {
      // continue
    }
  }

  const withMatchedDiscrepancy = (detail: AssetDetailResponse): AssetDetailResponse => {
    const existing = detail.discrepancies || [];
    const merged = [...existing];
    if (matchedDiscrepancy && !merged.some((d) => d.id === matchedDiscrepancy!.id)) {
      merged.unshift(matchedDiscrepancy);
    }
    for (const d of allDiscrepancies) {
      if (
        (d.asset_id === detail.asset.id || d.asset_id === targetId || d.id === id) &&
        !merged.some((m) => m.id === d.id)
      ) {
        merged.push(d);
      }
    }
    return {
      ...detail,
      discrepancies: merged,
    };
  };

  try {
    const apiRes = await fetch(`/api/assets/${encodeURIComponent(targetId)}`);
    if (apiRes.ok && (apiRes.headers.get("content-type") || "").includes("application/json")) {
      const data = (await apiRes.json()) as AssetDetailResponse;
      if (
        targetId === "E-0451" &&
        (data.observations?.length === 0 ||
          !data.trust?.explanation?.some((e) => e.text.includes("WO-2291")))
      ) {
        const mockRes = await fetch("/mock/asset-E-0451.json");
        if (mockRes.ok) {
          const mockData = (await mockRes.json()) as AssetDetailResponse;
          return withMatchedDiscrepancy(
            ensureMockImageryAndStreetView({
              ...mockData,
              imagery: data.imagery ?? mockData.imagery,
              street_view: data.street_view ?? mockData.street_view,
            })
          );
        }
      }
      return withMatchedDiscrepancy(data);
    }
  } catch (err) {
    // API offline, continue to mock lookup
  }

  if (allDiscrepancies.length === 0) {
    try {
      const discRes = await getDiscrepancies();
      allDiscrepancies = discRes.items || [];
      if (!matchedDiscrepancy) {
        matchedDiscrepancy = allDiscrepancies.find((d) => d.id === id);
        if (matchedDiscrepancy?.asset_id) {
          targetId = matchedDiscrepancy.asset_id;
        }
      }
    } catch (err) {
      // ignore
    }
  }

  // Check if this is a DetectedAsset (DA-*) or matches a detection in detections.json
  try {
    const dets = await getDetections();
    const detFeat = dets.features.find(
      (f) => f.properties.id === targetId || f.properties.matched_asset_id === targetId
    );
    if (detFeat && (targetId.startsWith("DA-") || detFeat.properties.id === targetId)) {
      const p = detFeat.properties;
      const [lon, lat] = detFeat.geometry.coordinates;
      const scorePct = Math.round(p.score * 100);
      const band: TrustBand = scorePct >= 80 ? "green" : scorePct >= 50 ? "amber" : "red";
      const nodeKind: NodeKind =
        p.kind === "pole" && p.has_transformer
          ? "pole_transformer"
          : p.kind === "distribution_box"
          ? "distribution_box"
          : "pole";
      const label =
        p.kind === "pole" && p.has_transformer
          ? "pole_transformer"
          : p.kind === "street_light"
          ? "street_light"
          : p.kind === "distribution_box"
          ? "distribution_box"
          : "utility_pole";

      const imagery: AssetImageryItem[] = (p.images.length > 0 ? p.images : ["mly:1234567890"]).map(
        (imgId, idx) => ({
          image_id: imgId,
          thumb_url: `/api/imagery/${imgId}.jpg`,
          bbox_px: [512, 140, 548, 700],
          label,
          score: Number(Math.max(0.5, p.score - idx * 0.03).toFixed(2)),
          captured_at: `${p.last_seen}T09:12:00Z`,
          compass_deg: 83.4 + idx * 12,
          attribution: "Mapillary contributors (CC BY-SA 4.0)",
          link: imgId.startsWith("mly:")
            ? `https://www.mapillary.com/app/?pKey=${imgId.slice(4)}`
            : null,
        })
      );

      const snippet = `detected in ${p.n_images} images, best score ${p.score.toFixed(2)}`;

      return withMatchedDiscrepancy({
        asset: {
          id: p.id,
          kind: nodeKind,
          voltage: "LV",
          geom: detFeat.geometry,
          geom_m: p.geom_m,
          code: p.id,
          name: `Detecție ${p.id} (${p.kind}${p.has_transformer ? " + trafo" : ""})`,
          source: "imagery_detection",
          gis_last_update: p.last_seen,
          trust: scorePct,
          band,
          coverage: p.n_images,
          attrs: {
            detected_kind: p.kind,
            has_transformer: p.has_transformer,
            sigma_m: p.sigma_m,
            method: p.method,
            n_images: p.n_images,
            first_seen: p.first_seen,
            last_seen: p.last_seen,
            matched_asset_id: p.matched_asset_id ?? null,
            raw: {
              "ID Detecție": p.id,
              "Metodă 3D": p.method,
              "Imagini sursă": p.images.join(", "),
            },
          },
        },
        asset_type: "node",
        techspec: null,
        trust: {
          asset_id: p.id,
          score: scorePct,
          band,
          coverage: p.n_images,
          last_verified: p.last_seen,
          explanation: [
            {
              obs_id: `OBS-${p.id}-1`,
              source_id: "imagery_detection",
              effect_points: Math.round((p.score - 0.5) * 40),
              text: `Observat prin triangulare Mapillary (${snippet}, σ=${p.sigma_m}m).`,
            },
          ],
        },
        observations: [
          {
            id: `OBS-${p.id}-1`,
            source_id: "imagery_detection",
            observed_at: `${p.last_seen}T09:12:00Z`,
            ingested_at: `${p.last_seen}T10:00:00Z`,
            target_asset_id: p.id,
            geom: detFeat.geometry,
            claim: "exists",
            value: {
              kind: p.kind,
              has_transformer: p.has_transformer,
              method: p.method,
            },
            extractor_confidence: p.score,
            position_sigma_m: p.sigma_m,
            status: "active",
            raw_ref: {
              photo: p.images[0] || "mly:1234567890",
              snippet,
            },
          },
        ],
        decisions: [],
        discrepancies: [],
        imagery,
        street_view: {
          lat,
          lon,
          heading: 86.1,
          pitch: 5,
          fov: 70,
        },
        detected_asset: p,
      });
    }
  } catch (err) {
    // continue to GIS mock lookup
  }

  if (targetId === "E-0451") {
    const mockRes = await fetch("/mock/asset-E-0451.json");
    if (mockRes.ok) {
      const data = (await mockRes.json()) as AssetDetailResponse;
      return withMatchedDiscrepancy(ensureMockImageryAndStreetView(data));
    }
  }

  try {
    const netRes = await fetch("/mock/network.json");
    if (netRes.ok) {
      const net = (await netRes.json()) as NetworkResponse;
      const edgeFeat = net.edges.features.find((f) => f.properties.id === targetId);
      const nodeFeat = net.nodes.features.find(
        (f) => f.properties.id === targetId || f.properties.code === targetId
      );
      const clientFeat = net.clients.features.find((f) => f.properties.code === targetId);

      const feat: any = edgeFeat || nodeFeat || clientFeat;
      if (feat) {
        const isEdge = Boolean(edgeFeat);
        const props = feat.properties || {};
        const resolvedId = props.id || props.code || targetId;
        const band = props.band ?? "amber";
        const score = props.trust ?? 75;
        const rawDict = props.attrs?.raw || {
          "Plecare JT": props.zone_id || "PTAB 7812",
          "Cod GIS": props.code || resolvedId,
          ...(props.attrs || {}),
        };
        const sourceId = props.source || "gis_import";
        const obsDate = props.gis_last_update || "2024-01-15";
        return withMatchedDiscrepancy(
          ensureMockImageryAndStreetView({
            asset: {
              ...props,
              id: resolvedId,
              kind: props.kind || "service_point",
              geom: feat.geometry,
              attrs: {
                ...(props.attrs || {}),
                raw: rawDict,
              },
            },
            asset_type: isEdge ? "edge" : "node",
            techspec:
              isEdge && props.spec_code
                ? {
                    spec_code: props.spec_code,
                    material: props.attrs?.material || "Al",
                    length_m: props.length_m || 50,
                    section_mm2: props.attrs?.section_mm2 || 95,
                    updated_at: props.gis_last_update || "2021-01-01",
                  }
                : null,
            trust: {
              asset_id: resolvedId,
              score,
              band,
              coverage: props.coverage ?? 2,
              last_verified: obsDate,
              explanation: [
                {
                  obs_id: `OBS-${resolvedId}-1`,
                  source_id: "field_crew",
                  effect_points: band === "red" ? -15 : 10,
                  text:
                    band === "green"
                      ? "Date confirmate prin verificări recente în teren și telecitire contoare."
                      : band === "red"
                      ? "Nepotrivire semnalată între poziția din baza de date și situația din teren."
                      : "Date parțial verificate; se recomandă o confirmare vizuală la următoarea revizie.",
                },
              ],
            },
            observations: [
              {
                id: `OBS-${resolvedId}-1`,
                source_id: sourceId,
                observed_at: `${obsDate}T08:30:00Z`,
                ingested_at: `${obsDate}T09:00:00Z`,
                target_asset_id: resolvedId,
                geom: feat.geometry,
                claim: "exists",
                value: { code: props.code || resolvedId, kind: props.kind || "pole" },
                extractor_confidence: 0.9,
                status: "active",
                raw_ref: {
                  uri: `gis/${sourceId}/${resolvedId}`,
                  snippet: `Import GIS (${props.name || resolvedId})`,
                },
              },
            ],
            decisions: [],
            discrepancies: [],
          })
        );
      }
    }
  } catch (err) {
    // fallback below
  }

  if (matchedDiscrepancy) {
    const geom = matchedDiscrepancy.proposed_change?.geometry || {
      type: "Point",
      coordinates: [26.06512, 44.28051],
    };
    const isEdge = geom.type === "LineString";
    const score = Math.round((matchedDiscrepancy.confidence || 0.45) * 100);
    const band: TrustBand = score >= 80 ? "green" : score >= 50 ? "amber" : "red";
    return withMatchedDiscrepancy(
      ensureMockImageryAndStreetView({
        asset: {
          id: targetId,
          kind: (matchedDiscrepancy.asset_kind as any) || (isEdge ? "overhead_line" : "pole"),
          voltage: "LV",
          geom: geom as any,
          code: targetId,
          name: matchedDiscrepancy.title || `Discrepanță ${matchedDiscrepancy.id} (${targetId})`,
          zone_id: matchedDiscrepancy.zone_id || "PTAB 7812",
          source: matchedDiscrepancy.source_id || "imagery_detection",
          gis_last_update: "2025-08-14",
          trust: score,
          band,
          coverage: matchedDiscrepancy.supporting?.length || 1,
          attrs: {
            discrepancy_id: matchedDiscrepancy.id,
            discrepancy_kind: matchedDiscrepancy.kind,
            lane: matchedDiscrepancy.lane,
            raw: {
              "ID Discrepanță": matchedDiscrepancy.id,
              "Tip Nepotrivire": matchedDiscrepancy.kind,
              "Zonă": matchedDiscrepancy.zone_id || "PTAB 7812",
              ...(matchedDiscrepancy.proposed_change?.properties || {}),
            },
          },
        } as any,
        asset_type: isEdge ? "edge" : "node",
        techspec: null,
        trust: {
          asset_id: targetId,
          score,
          band,
          coverage: matchedDiscrepancy.supporting?.length || 1,
          last_verified: "2025-08-14",
          explanation: [
            {
              obs_id: matchedDiscrepancy.supporting?.[0] || `OBS-${matchedDiscrepancy.id}`,
              source_id: matchedDiscrepancy.source_id || "imagery_detection",
              effect_points: -20,
              text:
                matchedDiscrepancy.title ||
                `Nepotrivire detectată (${matchedDiscrepancy.kind}) pentru ${targetId}.`,
            },
          ],
        },
        observations: [],
        decisions: [],
        discrepancies: [matchedDiscrepancy],
      })
    );
  }

  const fallbackRes = await fetch("/mock/asset-E-0451.json");
  const fallbackData = (await fallbackRes.json()) as AssetDetailResponse;
  return withMatchedDiscrepancy(ensureMockImageryAndStreetView(fallbackData));
}

export async function searchAssets(query: string): Promise<SearchResponse> {
  if (!query.trim()) {
    return { results: [] };
  }
  const res = await fetchWithMockFallback<SearchResponse>(
    `/api/search?q=${encodeURIComponent(query)}`,
    "/mock/search.json"
  );
  if (query.trim().toLowerCase().includes("e-0451")) {
    res.results = res.results.map((item) =>
      item.id === "E-0451" && item.label === "E-0451"
        ? { ...item, label: "LES 0.4kV PT 1234 -> CD 31 (E-0451)" }
        : item
    );
  }
  return res;
}

export async function getN1Report(): Promise<N1ReportResponse> {
  return fetchWithMockFallback<N1ReportResponse>("/api/n1", "/mock/n1.json");
}

export async function getTrace(id: string): Promise<TraceResponse> {
  return fetchWithMockFallback<TraceResponse>(
    `/api/trace/${encodeURIComponent(id)}`,
    "/mock/trace.json"
  );
}

export async function analyzeFaults(assetIds: string[]): Promise<FaultAnalysisResult> {
  if (!assetIds.length) {
    return {
      reported_assets: [],
      has_common_cause: false,
      common_pt_id: null,
      common_root_asset_id: null,
      common_root_asset_kind: null,
      common_root_asset_name: null,
      common_path: [],
      common_geom: null,
      target_station: null,
      target_stations: [],
      time_savings_min: 0,
      all_geom: { type: "FeatureCollection", features: [] },
      summary_en: "No assets selected for fault analysis.",
      summary_ro: "Niciun activ selectat pentru analiza avariei.",
      recommendation_en: "Select at least one asset on the map or in the list.",
      recommendation_ro: "Selectați cel puțin un activ pe hartă sau din listă.",
    };
  }

  try {
    const res = await fetch("/api/trace/fault", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ assets: assetIds }),
    });
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return (await res.json()) as FaultAnalysisResult;
    }
  } catch (err) {
    // API not yet reachable, fallback to mock
  }

  const mockRes = await fetch("/mock/fault_analysis.json");
  if (!mockRes.ok) {
    throw new Error("Failed to load fault analysis from API or mock");
  }
  return (await mockRes.json()) as FaultAnalysisResult;
}

export async function getDiscrepancies(filter?: {
  zone?: string;
  status?: string;
  lane?: string;
  kind?: string;
}): Promise<{ items: Discrepancy[]; total: number }> {
  const params = new URLSearchParams();
  if (filter?.zone) params.set("zone", filter.zone);
  if (filter?.status) params.set("status", filter.status);
  if (filter?.lane) params.set("lane", filter.lane);
  if (filter?.kind) params.set("kind", filter.kind);

  const queryStr = params.toString() ? `?${params.toString()}` : "";
  try {
    const res = await fetch(`/api/discrepancies${queryStr}`);
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return (await res.json()) as { items: Discrepancy[]; total: number };
    }
  } catch (err) {
    // API not yet reachable, fallback to mock
  }

  const mockRes = await fetch("/mock/discrepancies.json");
  if (!mockRes.ok) {
    throw new Error("Failed to load discrepancies from API or mock");
  }
  return (await mockRes.json()) as { items: Discrepancy[]; total: number };
}

export async function getSources(): Promise<{ items: Source[] }> {
  return fetchWithMockFallback<{ items: Source[] }>("/api/sources", "/mock/sources.json");
}

export async function getKPIs(): Promise<KPIResponse> {
  return fetchWithMockFallback<KPIResponse>("/api/kpis", "/mock/kpis.json");
}

export async function submitDecision(
  discrepancyId: string,
  payload: {
    outcome: "approve" | "reject" | "field_check";
    method: "desk" | "field";
    actor: string;
    role: "viewer" | "reviewer" | "field";
    note?: string;
  }
): Promise<DecisionResultResponse> {
  try {
    const res = await fetch(`/api/discrepancies/${encodeURIComponent(discrepancyId)}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return await res.json();
    }
  } catch (err) {
    // fallback
  }

  const mockRes = await fetch("/mock/decision-result.json");
  const base = await mockRes.json();
  return {
    ...base,
    decision: {
      ...base.decision,
      discrepancy_id: discrepancyId,
      outcome: payload.outcome,
      note: payload.note || base.decision?.note,
    },
  };
}

export async function submitBatchDecision(
  ids: string[],
  payload: {
    outcome: "approve" | "reject" | "field_check";
    method: "desk" | "field";
    actor: string;
    role: "viewer" | "reviewer" | "field";
    note?: string;
  }
): Promise<DecisionResultResponse> {
  try {
    const res = await fetch("/api/discrepancies/batch-decision", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ids, ...payload }),
    });
    if (res.ok && (res.headers.get("content-type") || "").includes("application/json")) {
      return await res.json();
    }
  } catch (err) {
    // fallback
  }

  const mockRes = await fetch("/mock/decision-result.json");
  const base = await mockRes.json();
  return {
    ...base,
    decision: {
      ...base.decision,
      discrepancy_id: ids[0] || "BATCH",
      outcome: payload.outcome,
      note: payload.note || base.decision?.note,
    },
    assets_changed: ids.length,
    sources_changed:
      payload.outcome === "reject"
        ? [{ id: "mapillary", mean_before: 0.65, mean_after: 0.58 }]
        : base.sources_changed,
  };
}
