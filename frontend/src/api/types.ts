export type VoltageLevel = "HV" | "MV" | "LV";

export type NodeKind =
  | "substation"
  | "transformer_post"
  | "pole_transformer"
  | "pole"
  | "distribution_box"
  | "branch_box"
  | "switch"
  | "service_point";

export type EdgeKind = "overhead_line" | "underground_cable" | "service_drop";

export type ClientType = "consumer" | "prosumer" | "producer";

export type TrustBand = "green" | "amber" | "red" | "grey";

export type DiscrepancyKind =
  | "missing_in_gis"
  | "ghost_in_gis"
  | "moved"
  | "attribute_mismatch"
  | "connectivity_mismatch"
  | "stale";

export type DiscrepancyLane = "batch" | "desk" | "field";

export type DiscrepancyStatus =
  | "open"
  | "approved"
  | "rejected"
  | "field_check"
  | "auto_candidate";

export interface GeoPoint {
  type: "Point";
  coordinates: [number, number]; // [lon, lat]
}

export interface GeoLineString {
  type: "LineString";
  coordinates: [number, number][]; // [[lon, lat], ...]
}

export interface GeoPolygon {
  type: "Polygon";
  coordinates: [number, number][][];
}

export type Geometry = GeoPoint | GeoLineString | GeoPolygon;

export interface Node {
  id: string;
  kind: NodeKind;
  voltage: VoltageLevel;
  geom: GeoPoint;
  geom_m?: [number, number];
  code: string;
  name: string;
  attrs?: Record<string, any>;
  zone_id?: string;
  gis_last_update?: string | null;
  source?: string;
  trust?: number | null;
  band?: TrustBand;
  coverage?: number;
  synthetic_evidence?: boolean;
}

export interface Edge {
  id: string;
  kind: EdgeKind;
  voltage: VoltageLevel;
  from_node: string;
  to_node: string;
  geom: GeoLineString;
  length_m: number;
  attrs?: Record<string, any>;
  spec_code?: string;
  zone_id?: string;
  gis_last_update?: string | null;
  trust?: number | null;
  band?: TrustBand;
  coverage?: number;
  synthetic_evidence?: boolean;
}

export interface Client {
  code: string;
  pod: string;
  node_id: string;
  type: ClientType;
  contracted_kw: number;
  pv_kw?: number;
  address: string;
  geom: GeoPoint;
  trust?: number | null;
  band?: TrustBand;
  coverage?: number;
  synthetic_evidence?: boolean;
}

export interface TechSpec {
  spec_code: string;
  material: string;
  length_m: number;
  section_mm2: number;
  updated_at?: string;
}

export interface Zone {
  id: string;
  name: string;
  geom: GeoPolygon;
  n_assets: number;
  n_clients: number;
  trust: number | null;
  coverage: number;
  band: TrustBand;
  weakest_asset_id?: string | null;
}

export interface TrustExplanationItem {
  obs_id?: string;
  source_id?: string;
  effect_points: number;
  text: string;
}

export interface AssetTrust {
  asset_id: string;
  score: number | null;
  band: TrustBand;
  coverage: number;
  last_verified?: string | null;
  explanation: TrustExplanationItem[];
}

export interface ObservationRawRef {
  uri?: string;
  page?: number;
  snippet?: string;
  photo?: string | null;
}

export interface Observation {
  id: string;
  source_id: string;
  lineage_id?: string;
  observed_at: string;
  ingested_at: string;
  target_asset_id: string;
  geom?: Geometry;
  claim: "exists" | "absent" | "position" | "attribute" | "connectivity";
  value: Record<string, any>;
  extractor_confidence: number;
  position_sigma_m?: number | null;
  status?: "active" | "accepted" | "refuted";
  raw_ref?: ObservationRawRef;
}

export interface ProposedChangeFeature {
  type: "Feature";
  geometry: Geometry;
  properties?: Record<string, any>;
}

export interface Discrepancy {
  id: string;
  kind: DiscrepancyKind;
  asset_id: string;
  asset_kind?: string;
  title?: string;
  zone_id?: string;
  source_id?: string;
  proposed_change: ProposedChangeFeature;
  supporting: string[];
  contradicting: string[];
  confidence: number;
  lane: DiscrepancyLane;
  status: DiscrepancyStatus;
  impact_clients: number;
}

export interface DecisionResultResponse {
  decision: Decision;
  sources_changed: Array<{
    id: string;
    mean_before: number;
    mean_after: number;
  }>;
  assets_changed: number;
  zones_changed: Array<{
    id: string;
    trust_before: number;
    trust_after: number;
    band_before: TrustBand;
    band_after: TrustBand;
  }>;
}

export interface Decision {
  id: string;
  discrepancy_id: string;
  actor: string;
  role: "viewer" | "reviewer" | "field";
  outcome: "approve" | "reject" | "field_check";
  method: "desk" | "field";
  note?: string;
  ts: string;
  prev_hash: string;
  hash: string;
}

export interface Source {
  id: string;
  kind: string;
  label: string;
  synthetic: boolean;
  prior: number;
  alpha: number;
  beta: number;
  half_life_days: number;
  position_sigma_m: number;
  mean?: number;
  ci90?: [number, number];
  n_obs?: number;
  n_decisions?: number;
}

export interface NetworkResponse {
  nodes: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      geometry: GeoPoint;
      properties: Omit<Node, "geom">;
    }>;
  };
  edges: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      geometry: GeoLineString;
      properties: Omit<Edge, "geom">;
    }>;
  };
  clients: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      geometry: GeoPoint;
      properties: Omit<Client, "geom">;
    }>;
  };
}

export interface ZonesResponse {
  type: "FeatureCollection";
  features: Array<{
    type: "Feature";
    geometry: GeoPolygon;
    properties: Omit<Zone, "geom">;
  }>;
}

export interface SearchResultItem {
  id: string;
  kind: string;
  label: string;
  geom: Geometry;
}

export interface SearchResponse {
  results: SearchResultItem[];
}

export interface TraceCandidate {
  pt_id: string;
  rank: number;
  reasons: string[];
  nav_url?: string;
}

export interface TraceResponse {
  asset_id: string;
  pt_id: string;
  path: string[];
  geom: GeoLineString;
  length_m: number;
  path_trust: number;
  candidates: TraceCandidate[];
  nav_url?: string;
}

export interface AssetDetailResponse {
  asset: Node | Edge;
  asset_type: "node" | "edge";
  techspec?: TechSpec | null;
  trust: AssetTrust;
  observations: Observation[];
  decisions: Decision[];
  discrepancies: Discrepancy[];
}

export interface KPIResponse {
  n_assets: number;
  n_zones: number;
  zones_by_band: Record<TrustBand, number>;
  open_discrepancies: number;
  by_kind: Record<string, number>;
  pct_verified_365d: number;
}

export interface N1FaultItem {
  edge_id: string;
  zones_lost: string[];
  zones_restorable: string[];
  zones_unserved: string[];
  clients_lost: number;
}

export interface N1ReportResponse {
  substations: string[];
  supplied_pts: string[];
  unsupplied_pts: string[];
  ties: string[];
  faults: N1FaultItem[];
  summary: string;
  names: Record<string, string>;
}

