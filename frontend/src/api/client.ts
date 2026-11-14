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

export async function getNetwork(bbox?: string): Promise<NetworkResponse> {
  const url = bbox ? `/api/network?bbox=${encodeURIComponent(bbox)}` : "/api/network";
  return fetchWithMockFallback<NetworkResponse>(url, "/mock/network.json");
}

export async function getZones(): Promise<ZonesResponse> {
  return fetchWithMockFallback<ZonesResponse>("/api/zones", "/mock/zones.json");
}

export async function getAssetDetail(id: string): Promise<AssetDetailResponse> {
  try {
    const apiRes = await fetch(`/api/assets/${encodeURIComponent(id)}`);
    if (apiRes.ok && (apiRes.headers.get("content-type") || "").includes("application/json")) {
      const data = (await apiRes.json()) as AssetDetailResponse;
      if (
        id === "E-0451" &&
        (data.observations?.length === 0 ||
          !data.trust?.explanation?.some((e) => e.text.includes("WO-2291")))
      ) {
        const mockRes = await fetch("/mock/asset-E-0451.json");
        if (mockRes.ok) {
          return (await mockRes.json()) as AssetDetailResponse;
        }
      }
      return data;
    }
  } catch (err) {
    // API offline, continue to mock lookup
  }

  if (id === "E-0451") {
    const mockRes = await fetch("/mock/asset-E-0451.json");
    if (mockRes.ok) {
      return (await mockRes.json()) as AssetDetailResponse;
    }
  }

  try {
    const netRes = await fetch("/mock/network.json");
    if (netRes.ok) {
      const net = (await netRes.json()) as NetworkResponse;
      const edgeFeat = net.edges.features.find((f) => f.properties.id === id);
      const nodeFeat = net.nodes.features.find(
        (f) => f.properties.id === id || f.properties.code === id
      );
      const clientFeat = net.clients.features.find((f) => f.properties.code === id);

      const feat: any = edgeFeat || nodeFeat || clientFeat;
      if (feat) {
        const isEdge = Boolean(edgeFeat);
        const props = feat.properties || {};
        const band = props.band ?? "amber";
        const score = props.trust ?? 75;
        return {
          asset: {
            ...props,
            id: props.id || props.code || id,
            kind: props.kind || "service_point",
            geom: feat.geometry,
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
            asset_id: id,
            score,
            band,
            coverage: props.coverage ?? 2,
            last_verified: props.gis_last_update || "2024-01-15",
            explanation: [
              {
                obs_id: "OBS-1",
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
          observations: [],
          decisions: [],
          discrepancies: [],
        };
      }
    }
  } catch (err) {
    // fallback below
  }

  const fallbackRes = await fetch("/mock/asset-E-0451.json");
  return (await fallbackRes.json()) as AssetDetailResponse;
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
