import type { Map as MapLibreMap } from "maplibre-gl";
import type { Discrepancy, DiscrepancyKind } from "../api/types";

export type CompareKind = Extract<
  DiscrepancyKind,
  "missing_in_gis" | "ghost_in_gis" | "moved" | "attribute_mismatch"
>;

export const COMPARE_KINDS: CompareKind[] = [
  "missing_in_gis",
  "ghost_in_gis",
  "moved",
  "attribute_mismatch",
];

export const DIFF_KIND_COLORS: Record<CompareKind, string> = {
  missing_in_gis: "#28CD41",
  ghost_in_gis: "#FF3B30",
  moved: "#F59E0B",
  attribute_mismatch: "#AF52DE",
};

export const DIFF_SOURCE_ID = "gt-diff";
export const DIFF_LAYER_IDS = ["gt-diff-line", "gt-diff-line-ghost", "gt-diff-point"] as const;

const colorExpr: any = [
  "match",
  ["get", "kind"],
  ...COMPARE_KINDS.flatMap((k) => [k, DIFF_KIND_COLORS[k]]),
  "#86868B",
];

function layerFilter(layerId: (typeof DIFF_LAYER_IDS)[number], kinds: string[]): any {
  const kindIn = ["in", ["get", "kind"], ["literal", kinds]];
  const isGhost = ["==", ["get", "kind"], "ghost_in_gis"];
  if (layerId === "gt-diff-point") {
    return ["all", ["==", ["geometry-type"], "Point"], kindIn];
  }
  const isLine = ["==", ["geometry-type"], "LineString"];
  return layerId === "gt-diff-line-ghost"
    ? ["all", isLine, isGhost, kindIn]
    : ["all", isLine, ["!", isGhost], kindIn];
}

export function setupDiffLayer(map: MapLibreMap) {
  if (map.getSource(DIFF_SOURCE_ID)) return;
  map.addSource(DIFF_SOURCE_ID, {
    type: "geojson",
    data: { type: "FeatureCollection", features: [] },
  });
  map.addLayer({
    id: "gt-diff-line",
    type: "line",
    source: DIFF_SOURCE_ID,
    filter: layerFilter("gt-diff-line", COMPARE_KINDS),
    layout: { "line-cap": "round", "line-join": "round" },
    paint: { "line-color": colorExpr, "line-width": 4, "line-opacity": 0.9 },
  });
  // Ghost = in GIS but not seen on the ground: dashed red
  map.addLayer({
    id: "gt-diff-line-ghost",
    type: "line",
    source: DIFF_SOURCE_ID,
    filter: layerFilter("gt-diff-line-ghost", COMPARE_KINDS),
    paint: {
      "line-color": DIFF_KIND_COLORS.ghost_in_gis,
      "line-width": 4,
      "line-dasharray": [2, 2],
      "line-opacity": 0.9,
    },
  });
  map.addLayer({
    id: "gt-diff-point",
    type: "circle",
    source: DIFF_SOURCE_ID,
    filter: layerFilter("gt-diff-point", COMPARE_KINDS),
    paint: {
      "circle-radius": 8,
      "circle-color": [
        "case",
        ["==", ["get", "kind"], "ghost_in_gis"],
        "#FFFFFF",
        colorExpr,
      ],
      "circle-stroke-width": 3,
      "circle-stroke-color": colorExpr,
    },
  });
}

export function updateDiffLayer(
  map: MapLibreMap,
  discrepancies: Discrepancy[],
  visibleKinds: string[] = COMPARE_KINDS
) {
  if (!map.getSource(DIFF_SOURCE_ID)) setupDiffLayer(map);
  const source = map.getSource(DIFF_SOURCE_ID) as any;
  if (!source) return;

  const features = discrepancies
    .filter((d) => d.proposed_change?.geometry)
    .map((d) => ({
      type: "Feature" as const,
      geometry: d.proposed_change.geometry,
      properties: { id: d.id, kind: d.kind, asset_id: d.asset_id },
    }));
  source.setData({ type: "FeatureCollection", features });

  for (const id of DIFF_LAYER_IDS) {
    if (map.getLayer(id)) map.setFilter(id, layerFilter(id, visibleKinds));
  }
}
