import type { Map as MapLibreMap } from "maplibre-gl";
import type { ProposedChangeFeature } from "../api/types";

export function setupGhostDiffLayer(map: MapLibreMap) {
  if (!map.getSource("gt-ghost-diff-source")) {
    map.addSource("gt-ghost-diff-source", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: [],
      },
    });

    // Dashed pulsing line for proposed geometry
    map.addLayer({
      id: "gt-ghost-diff-line",
      type: "line",
      source: "gt-ghost-diff-source",
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#f59e0b", // Amber proposed geometry
        "line-width": 4.5,
        "line-dasharray": [2, 2],
        "line-opacity": 0.9,
      },
    });

    // Point highlight for inserted/moved points
    map.addLayer({
      id: "gt-ghost-diff-point",
      type: "circle",
      source: "gt-ghost-diff-source",
      filter: ["==", "$type", "Point"],
      paint: {
        "circle-radius": 7,
        "circle-color": "#f59e0b",
        "circle-stroke-width": 2,
        "circle-stroke-color": "#ffffff",
      },
    });
  }
}

export function updateGhostDiffFeature(
  map: MapLibreMap,
  feature: ProposedChangeFeature | null
) {
  if (!map.getSource("gt-ghost-diff-source")) {
    setupGhostDiffLayer(map);
  }

  const source = map.getSource("gt-ghost-diff-source") as any;
  if (!source) return;

  if (feature) {
    source.setData({
      type: "FeatureCollection",
      features: [feature],
    });
  } else {
    source.setData({
      type: "FeatureCollection",
      features: [],
    });
  }
}
