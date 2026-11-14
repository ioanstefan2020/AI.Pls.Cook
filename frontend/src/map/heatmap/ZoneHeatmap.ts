import type { Map as MapLibreMap } from "maplibre-gl";
import type { ZonesResponse } from "../../api/types";

export interface HeatmapConfig {
  enabled: boolean;
  opacity: number;
}

export function setupZoneHeatmapLayer(
  map: MapLibreMap,
  zonesData: ZonesResponse,
  config: HeatmapConfig = { enabled: true, opacity: 0.6 }
) {
  if (!map.getSource("gt-zones-heatmap-source")) {
    map.addSource("gt-zones-heatmap-source", {
      type: "geojson",
      data: zonesData as any,
    });

    // 1. Grey hatch pattern layer specifically for zones with NO evidence (band === 'grey' or trust === null)
    map.addLayer({
      id: "gt-zones-hatch-layer",
      type: "fill",
      source: "gt-zones-heatmap-source",
      filter: [
        "any",
        ["==", ["get", "band"], "grey"],
        ["==", ["coalesce", ["get", "coverage"], 0], 0],
      ],
      layout: {
        visibility: config.enabled ? "visible" : "none",
      },
      paint: {
        "fill-pattern": "gt-hatch-grey",
        "fill-opacity": 0.85,
      },
    });

    // 2. Heatmap colored choropleth for zones with trust scores
    map.addLayer({
      id: "gt-zones-heatmap-fill",
      type: "fill",
      source: "gt-zones-heatmap-source",
      filter: [
        "all",
        ["!=", ["get", "band"], "grey"],
        [">", ["coalesce", ["get", "coverage"], 0], 0],
      ],
      layout: {
        visibility: config.enabled ? "visible" : "none",
      },
      paint: {
        "fill-color": [
          "interpolate",
          ["linear"],
          ["coalesce", ["get", "trust"], 50],
          0,
          "rgba(239, 68, 68, 0.65)", // Red risk
          50,
          "rgba(245, 158, 11, 0.55)", // Amber medium
          80,
          "rgba(34, 197, 94, 0.45)", // Green high
          100,
          "rgba(16, 185, 129, 0.50)",
        ],
        "fill-opacity": config.opacity,
      },
    });

    // 3. Heatmap border highlight
    map.addLayer({
      id: "gt-zones-heatmap-glow",
      type: "line",
      source: "gt-zones-heatmap-source",
      layout: {
        visibility: config.enabled ? "visible" : "none",
      },
      paint: {
        "line-color": [
          "match",
          ["get", "band"],
          "green",
          "#22c55e",
          "amber",
          "#f59e0b",
          "red",
          "#ef4444",
          "#94a3b8",
        ],
        "line-width": 3,
        "line-blur": 2,
        "line-opacity": 0.8,
      },
    });
  } else {
    (map.getSource("gt-zones-heatmap-source") as any).setData(zonesData);
  }
}

export function toggleZoneHeatmap(map: MapLibreMap, enabled: boolean) {
  const heatmapLayerIds = [
    "gt-zones-hatch-layer",
    "gt-zones-heatmap-fill",
    "gt-zones-heatmap-glow",
  ];

  for (const id of heatmapLayerIds) {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", enabled ? "visible" : "none");
    }
  }
}
