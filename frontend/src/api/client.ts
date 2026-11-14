import type {
  NetworkResponse,
  ZonesResponse,
  AssetDetailResponse,
  SearchResponse,
  TraceResponse,
  Discrepancy,
  Source,
  KPIResponse,
  Decision,
} from "./types";

async function fetchWithMockFallback<T>(apiPath: string, mockPath: string): Promise<T> {
  try {
    const res = await fetch(apiPath);
    if (res.ok) {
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

export async function getNetwork(bbox?: string): Promise<NetworkResponse> {
  const url = bbox ? `/api/network?bbox=${encodeURIComponent(bbox)}` : "/api/network";
  return fetchWithMockFallback<NetworkResponse>(url, "/mock/network.json");
}

export async function getZones(): Promise<ZonesResponse> {
  return fetchWithMockFallback<ZonesResponse>("/api/zones", "/mock/zones.json");
}

export async function getAssetDetail(id: string): Promise<AssetDetailResponse> {
  return fetchWithMockFallback<AssetDetailResponse>(
    `/api/assets/${encodeURIComponent(id)}`,
    `/mock/asset-${encodeURIComponent(id)}.json`
  ).catch(async () => {
    // fallback generic mock
    return fetchWithMockFallback<AssetDetailResponse>(
      `/api/assets/${encodeURIComponent(id)}`,
      "/mock/asset-E-0451.json"
    );
  });
}

export async function searchAssets(query: string): Promise<SearchResponse> {
  if (!query.trim()) {
    return { results: [] };
  }
  return fetchWithMockFallback<SearchResponse>(
    `/api/search?q=${encodeURIComponent(query)}`,
    "/mock/search.json"
  );
}

export async function getTrace(id: string): Promise<TraceResponse> {
  return fetchWithMockFallback<TraceResponse>(
    `/api/trace/${encodeURIComponent(id)}`,
    "/mock/trace.json"
  );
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
  return fetchWithMockFallback<{ items: Discrepancy[]; total: number }>(
    `/api/discrepancies${queryStr}`,
    "/mock/discrepancies.json"
  );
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
): Promise<{ decision: Decision; sources_changed: any[]; assets_changed: number; zones_changed: any[] }> {
  try {
    const res = await fetch(`/api/discrepancies/${encodeURIComponent(discrepancyId)}/decision`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (res.ok) {
      return await res.json();
    }
  } catch (err) {
    // fallback
  }

  const mockRes = await fetch("/mock/decision-result.json");
  return await mockRes.json();
}
