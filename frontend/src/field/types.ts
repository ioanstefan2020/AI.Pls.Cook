import type { DiscrepancyKind, GeoPoint, TraceResponse } from "../api/types";

export interface FieldTask {
  discrepancy_id: string;
  asset_id: string;
  kind: DiscrepancyKind;
  geom: GeoPoint;
}

export interface FieldTaskGroup {
  pt_id: string;
  priority: number;
  tasks: FieldTask[];
}

export interface FieldworkResponse {
  groups: FieldTaskGroup[];
  visit_order: string[];
}

export interface NearbyAsset {
  id: string;
  kind: string;
  voltage: string;
  distance_m: number;
  coords: [number, number];
  name?: string;
}

export interface PhotoReportPayload {
  asset_id: string;
  claim: "position" | "attribute" | "exists" | "absent" | "connectivity";
  claim_value?: Record<string, any>;
  notes: string;
  coords: [number, number];
  file?: File;
}

export interface ObservationSubmitResult {
  ids: string[];
  rescored_assets?: number;
}
