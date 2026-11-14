import type { FieldworkResponse, PhotoReportPayload, ObservationSubmitResult } from "./types";
import type { TraceResponse, NetworkResponse } from "../api/types";

async function fetchWithMockFallback<T>(apiPath: string, mockPath: string): Promise<T> {
  try {
    const res = await fetch(apiPath);
    if (res.ok) {
      return (await res.json()) as T;
    }
  } catch (_err) {
    // API unreachable, use mock
  }

  const mockRes = await fetch(mockPath);
  if (!mockRes.ok) {
    throw new Error(`Failed to load ${apiPath} or ${mockPath}`);
  }
  return (await mockRes.json()) as T;
}

export async function getFieldwork(coords?: [number, number]): Promise<FieldworkResponse> {
  const url = coords ? `/api/fieldwork?near=${coords[0]},${coords[1]}` : "/api/fieldwork";
  return fetchWithMockFallback<FieldworkResponse>(url, "/mock/fieldwork.json");
}

export async function getFieldTrace(assetId: string): Promise<TraceResponse> {
  return fetchWithMockFallback<TraceResponse>(
    `/api/trace/${encodeURIComponent(assetId)}`,
    "/mock/trace.json"
  );
}

export async function getFieldNetwork(): Promise<NetworkResponse> {
  return fetchWithMockFallback<NetworkResponse>("/api/network", "/mock/network.json");
}

export async function submitPhotoObservation(
  payload: PhotoReportPayload
): Promise<ObservationSubmitResult> {
  const observationData = {
    source_id: "field_crew",
    target_asset_id: payload.asset_id,
    observed_at: new Date().toISOString(),
    claim: payload.claim,
    value: payload.claim_value || { notes: payload.notes },
    extractor_confidence: 0.95,
    geom: {
      type: "Point",
      coordinates: payload.coords,
    },
    raw_ref: {
      uri: `field://reports/${payload.asset_id}-${Date.now()}.jpg`,
      page: 1,
      snippet: payload.notes || "Raport foto din teren de la echipa de interventie",
      photo: payload.file ? payload.file.name : null,
    },
  };

  try {
    if (payload.file) {
      const formData = new FormData();
      formData.append("file", payload.file);
      formData.append("observation", JSON.stringify(observationData));
      const res = await fetch("/api/observations", {
        method: "POST",
        body: formData,
      });
      if (res.ok) {
        return (await res.json()) as ObservationSubmitResult;
      }
    } else {
      const res = await fetch("/api/observations", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(observationData),
      });
      if (res.ok) {
        return (await res.json()) as ObservationSubmitResult;
      }
    }
  } catch (_err) {
    // Offline mode or API down
  }

  // Fallback offline mock response + localStorage queue
  const mockId = `OBS-F${Math.floor(Math.random() * 900) + 100}`;
  saveOfflineObservation({ ...observationData, id: mockId });
  return { ids: [mockId], rescored_assets: 1 };
}

export function saveOfflineObservation(obs: any) {
  try {
    const existing = JSON.parse(localStorage.getItem("offline_observations") || "[]");
    existing.push(obs);
    localStorage.setItem("offline_observations", JSON.stringify(existing));
  } catch (_e) {
    // Ignore storage issues in test env
  }
}

export function getOfflineObservations(): any[] {
  try {
    return JSON.parse(localStorage.getItem("offline_observations") || "[]");
  } catch (_e) {
    return [];
  }
}

export async function uploadImageryPhoto(
  file: File,
  coords?: [number, number],
  compassDeg?: number
): Promise<{ image_id: string; detections_queued: boolean }> {
  const formData = new FormData();
  formData.append("file", file);
  if (coords) {
    formData.append("lon", String(coords[0]));
    formData.append("lat", String(coords[1]));
  }
  if (compassDeg !== undefined) {
    formData.append("compass_deg", String(compassDeg));
  }

  try {
    const res = await fetch("/api/imagery/upload", {
      method: "POST",
      body: formData,
    });
    if (res.ok) {
      return (await res.json()) as { image_id: string; detections_queued: boolean };
    }
  } catch (_e) {
    // API not yet live or offline
  }

  // Graceful fallback for mock/offline testing
  return {
    image_id: `own:mock-${Date.now()}`,
    detections_queued: true,
  };
}
