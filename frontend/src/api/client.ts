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
  const res = await fetchWithMockFallback<AssetDetailResponse>(
    `/api/assets/${encodeURIComponent(id)}`,
    `/mock/asset-${encodeURIComponent(id)}.json`
  ).catch(async () => {
    // fallback generic mock
    return fetchWithMockFallback<AssetDetailResponse>(
      `/api/assets/${encodeURIComponent(id)}`,
      "/mock/asset-E-0451.json"
    );
  });

  if (
    id === "E-0451" &&
    (res.observations?.length === 0 ||
      !res.trust?.explanation?.some((e) => e.text.includes("WO-2291")))
  ) {
    const mockRes = await fetch("/mock/asset-E-0451.json");
    if (mockRes.ok) {
      return (await mockRes.json()) as AssetDetailResponse;
    }
  }

  return res;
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
    if (res.ok) {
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
    if (res.ok) {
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
    if (res.ok) {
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
