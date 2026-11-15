import type {
  NetworkResponse,
  ZonesResponse,
  AssetDetailResponse,
  SearchResponse,
  TraceResponse,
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

async function fetchWithMockFallback<T>(
  apiPath: string,
  mockPath: string,
): Promise<T> {
  try {
    const res = await fetch(apiPath);
    if (
      res.ok &&
      (res.headers.get("content-type") || "").includes("application/json")
    ) {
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
  return fetchWithMockFallback<AppConfigResponse>(
    "/api/config",
    "/mock/config.json",
  );
}

export async function getDetections(
  bbox?: string,
): Promise<DetectionsResponse> {
  const url = bbox
    ? `/api/detections?bbox=${encodeURIComponent(bbox)}`
    : "/api/detections";
  return fetchWithMockFallback<DetectionsResponse>(
    url,
    "/mock/detections.json",
  );
}

export async function getImageryMetadata(
  imageId: string,
): Promise<ImageryMetadataResponse> {
  return fetchWithMockFallback<ImageryMetadataResponse>(
    `/api/imagery/${encodeURIComponent(imageId)}`,
    "/mock/imagery.json",
  );
}

export async function getRoute(
  assetId: string,
  from?: [number, number],
): Promise<RouteResponse> {
  const params = new URLSearchParams();
  if (from) {
    params.set("from", `${from[0]},${from[1]}`);
  }
  const query = params.toString() ? `?${params.toString()}` : "";
  return fetchWithMockFallback<RouteResponse>(
    `/api/route/${encodeURIComponent(assetId)}${query}`,
    "/mock/route.json",
  );
}

export async function getGisDatasets(): Promise<GisDatasetsResponse> {
  return fetchWithMockFallback<GisDatasetsResponse>(
    "/api/gis/datasets",
    "/mock/datasets.json",
  );
}

export async function uploadGisDataset(
  file: File,
  name?: string,
  role: "legacy" | "observed" | "reference" = "legacy",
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
    if (
      res.ok &&
      (res.headers.get("content-type") || "").includes("application/json")
    ) {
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

export async function activateGisDataset(
  datasetId: string,
): Promise<GisActivateResponse> {
  try {
    const res = await fetch(
      `/api/gis/datasets/${encodeURIComponent(datasetId)}/activate`,
      {
        method: "POST",
      },
    );
    if (
      res.ok &&
      (res.headers.get("content-type") || "").includes("application/json")
    ) {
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

export async function loadDemoUpdatedGis(): Promise<GisActivateResponse> {
  const res = await fetch("/api/gis/demo_updated", {
    method: "POST",
  });
  if (
    res.ok &&
    (res.headers.get("content-type") || "").includes("application/json")
  ) {
    return (await res.json()) as GisActivateResponse;
  }
  return {
    active: "ds-observed-updated",
    rebuild_ms: 380,
    open_discrepancies: 5,
  };
}

function extractAssetLonLat(detail: AssetDetailResponse): [number, number] {
  const geom: any = detail.asset?.geom;
  if (geom?.type === "Point" && Array.isArray(geom.coordinates)) {
    return [
      Number(geom.coordinates[0]) || 26.06512,
      Number(geom.coordinates[1]) || 44.28051,
    ];
  }
  if (
    geom?.type === "LineString" &&
    Array.isArray(geom.coordinates) &&
    geom.coordinates.length > 0
  ) {
    const mid = geom.coordinates[Math.floor(geom.coordinates.length / 2)];
    if (Array.isArray(mid)) {
      return [Number(mid[0]) || 26.06512, Number(mid[1]) || 44.28051];
    }
  }
  return [26.06512, 44.28051];
}

function synthesizeImageryIfMissing(
  detail: AssetDetailResponse,
): AssetDetailResponse {
  const [lon, lat] = extractAssetLonLat(detail);

  if (!detail.street_view) {
    detail.street_view = {
      lat,
      lon,
      heading: 86.4,
      pitch: 5,
      fov: 70,
    };
  }

  return detail;
}

export async function getNetwork(
  layers = "nodes,edges,clients",
): Promise<NetworkResponse> {
  return fetchWithMockFallback<NetworkResponse>(
    `/api/network?layers=${layers}`,
    "/mock/network.json",
  );
}

export async function getZones(): Promise<ZonesResponse> {
  return fetchWithMockFallback<ZonesResponse>("/api/zones", "/mock/zones.json");
}

export async function getAssetDetail(id: string): Promise<AssetDetailResponse> {
  const raw = await fetchWithMockFallback<AssetDetailResponse>(
    `/api/assets/${encodeURIComponent(id)}`,
    "/mock/asset_detail.json",
  );
  return synthesizeImageryIfMissing(raw);
}

export async function searchAssets(q: string): Promise<SearchResponse> {
  return fetchWithMockFallback<SearchResponse>(
    `/api/search?q=${encodeURIComponent(q)}`,
    "/mock/search.json",
  );
}

export async function getTrace(assetId: string): Promise<TraceResponse> {
  return fetchWithMockFallback<TraceResponse>(
    `/api/trace/${encodeURIComponent(assetId)}`,
    "/mock/trace.json",
  );
}

export async function getDiscrepancies(
  status = "open",
  kind?: string,
): Promise<{ items: Discrepancy[]; total: number }> {
  const query = kind
    ? `/api/discrepancies?status=${status}&kind=${kind}`
    : `/api/discrepancies?status=${status}`;
  return fetchWithMockFallback<{ items: Discrepancy[]; total: number }>(
    query,
    "/mock/discrepancies.json",
  );
}

export async function submitDecision(
  discrepancyId: string,
  payload: {
    outcome: "approve" | "reject" | "field_check";
    method: "desk" | "field" | "imagery";
    actor: string;
    role: string;
    note?: string;
  },
): Promise<DecisionResultResponse> {
  const res = await fetch(
    `/api/discrepancies/${encodeURIComponent(discrepancyId)}/decision`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  if (!res.ok) {
    throw new Error(`Decision failed: ${res.statusText}`);
  }
  return res.json();
}

export async function getSources(): Promise<{ items: Source[] }> {
  return fetchWithMockFallback<{ items: Source[] }>("/api/sources", "/mock/sources.json");
}

export async function getKPIs(): Promise<KPIResponse> {
  return fetchWithMockFallback<KPIResponse>("/api/kpis", "/mock/kpis.json");
}

export async function triggerN1Contingency(
  zoneId?: string,
): Promise<N1ReportResponse> {
  const url = zoneId
    ? `/api/analysis/n1?zone_id=${encodeURIComponent(zoneId)}`
    : "/api/analysis/n1";
  return fetchWithMockFallback<N1ReportResponse>(url, "/mock/n1_analysis.json");
}
