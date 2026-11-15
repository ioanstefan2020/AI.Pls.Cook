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

export interface AssetImageryItem {
  image_id: string;
  thumb_url: string;
  bbox_px: [number, number, number, number];
  label: string;
  score: number;
  captured_at: string;
  compass_deg: number;
  attribution: string;
  link?: string | null;
}

export interface StreetViewTarget {
  lat: number;
  lon: number;
  heading: number;
  pitch?: number;
  fov?: number;
}

export type DetectedAssetKind = "pole" | "street_light" | "distribution_box";

export type DetectedAssetMethod = "triangulated" | "mapillary_feature" | "single_view";

export interface DetectedAssetProperties {
  id: string;
  kind: DetectedAssetKind;
  has_transformer: boolean;
  geom_m?: [number, number];
  sigma_m: number;
  score: number;
  n_images: number;
  method: DetectedAssetMethod;
  detections: string[];
  images: string[];
  first_seen: string;
  last_seen: string;
  matched_asset_id?: string | null;
}

export interface DetectedAssetFeature {
  type: "Feature";
  geometry: GeoPoint;
  properties: DetectedAssetProperties;
}

export interface DetectionsResponse {
  type: "FeatureCollection";
  features: DetectedAssetFeature[];
}

export interface AppConfigResponse {
  data_mode: "real" | "fixture" | string;
  area: {
    name: string;
    bbox: [number, number, number, number];
  };
  maps_embed_key: string | null;
  mapillary_enabled: boolean;
  street_view_mode: "embed" | "link";
  depot: {
    lon: number;
    lat: number;
  };
  keys?: {
    mapillary_token_set: boolean;
    google_maps_key_set: boolean;
  };
}

export interface ImageRecord {
  id: string;
  source: "mapillary" | "own_photo" | string;
  captured_at: string;
  lon: number;
  lat: number;
  compass_deg: number;
  camera_type: "perspective" | "spherical" | "fisheye" | string;
  hfov_deg: number | null;
  width: number;
  height: number;
  thumb_path: string;
  sequence_id?: string | null;
  licence: string;
  attribution: string;
  link: string | null;
}

export interface Detection2D {
  id: string;
  image_id: string;
  label: "utility_pole" | "pole_transformer" | "street_light" | "distribution_box" | string;
  score: number;
  bbox_px: [number, number, number, number];
  detector: string;
  bearing_deg: number;
}

export interface ImageryMetadataResponse {
  image: ImageRecord;
  detections: Detection2D[];
  thumb_url: string;
}

export interface RouteResponse {
  asset_id: string;
  access_point: GeoPoint;
  access_distance_m: number;
  route: GeoLineString;
  distance_m: number;
  duration_s: number | null;
  router: "osrm" | "straight_line" | string;
  nav_url: string;
  street_view_url?: string;
}

export interface GisDatasetItem {
  dataset_id: string;
  name: string;
  role: "legacy" | "observed" | "reference" | string;
  n_nodes: number;
  n_edges: number;
  uploaded_at: string;
  source_file: string;
}

export interface GisDatasetsResponse {
  active: string | null;
  items: GisDatasetItem[];
}

export interface GisUploadResponse {
  dataset_id: string;
  name: string;
  n_nodes: number;
  n_edges: number;
  warnings: string[];
}

export interface GisActivateResponse {
  active: string;
  rebuild_ms: number;
  open_discrepancies: number;
}

export interface AssetDetailResponse {
  asset: Node | Edge;
  asset_type: "node" | "edge";
  techspec?: TechSpec | null;
  trust: AssetTrust;
  observations: Observation[];
  decisions: Decision[];
  discrepancies: Discrepancy[];
  imagery?: AssetImageryItem[];
  street_view?: StreetViewTarget | null;
  detected_asset?: DetectedAssetProperties | null;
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

export interface ReportedAssetFault {
  id: string;
  resolved_id: string;
  name: string;
  kind: string;
  coordinates: [number, number];
  pt_id: string | null;
  path: string[];
  geom: GeoLineString | null;
  length_m: number;
}

export interface FaultTargetStation {
  id: string;
  name: string;
  code?: string | null;
  kind: string;
  voltage?: string | null;
  coordinates: [number, number];
  nav_url?: string;
}

export interface FaultAnalysisResult {
  reported_assets: ReportedAssetFault[];
  has_common_cause: boolean;
  common_pt_id: string | null;
  common_root_asset_id: string | null;
  common_root_asset_kind: string | null;
  common_root_asset_name: string | null;
  common_path: string[];
  common_geom: GeoLineString | null;
  target_station: FaultTargetStation | null;
  target_stations: FaultTargetStation[];
  time_savings_min: number;
  all_geom: {
    type: "FeatureCollection";
    features: Array<{
      type: "Feature";
      geometry: GeoPoint | GeoLineString;
      properties: Record<string, any>;
    }>;
  };
  summary_en: string;
  summary_ro: string;
  recommendation_en: string;
  recommendation_ro: string;
}


