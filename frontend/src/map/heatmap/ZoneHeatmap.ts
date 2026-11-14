import type { Map as MapLibreMap } from "maplibre-gl";
import type { ZonesResponse } from "../../api/types";

export interface HeatmapConfig {
  enabled: boolean;
  opacity: number;
}

export function setupZoneHeatmapLayer(
  map: MapLibreMap,
  zonesData: ZonesResponse,
  config: HeatmapConfig = { enabled: true, opacity: 0.14 }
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
        "fill-opacity": 0.45,
      },
    });

    // 2. Subtle translucent zone fill for the searched area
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
          "match",
          ["get", "band"],
          "green",
          "#0071E3",
          "amber",
          "#F59E0B",
          "red",
          "#FF3B30",
          "#0071E3",
        ],
        "fill-opacity": 0.14,
      },
    });

    // 3. Crisp Apple-style perimeter border around the searched zone
    map.addLayer({
      id: "gt-zones-heatmap-glow",
      type: "line",
      source: "gt-zones-heatmap-source",
      layout: {
        "line-cap": "round",
        "line-join": "round",
        visibility: config.enabled ? "visible" : "none",
      },
      paint: {
        "line-color": [
          "match",
          ["get", "band"],
          "red",
          "#FF3B30",
          "amber",
          "#F59E0B",
          "#0071E3",
        ],
        "line-width": 3,
        "line-dasharray": [3, 1.5],
        "line-opacity": 0.95,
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
