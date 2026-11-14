import type { Map as MapLibreMap } from "maplibre-gl";
import type { TraceResponse } from "../../api/types";

export function setupTraceLayer(map: MapLibreMap) {
  if (!map.getSource("gt-trace-source")) {
    map.addSource("gt-trace-source", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: [],
      },
    });

    // Glowing cyan/blue trace line
    map.addLayer({
      id: "gt-trace-glow",
      type: "line",
      source: "gt-trace-source",
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#06b6d4", // Cyan glow
        "line-width": 8,
        "line-opacity": 0.4,
        "line-blur": 3,
      },
    });

    map.addLayer({
      id: "gt-trace-line",
      type: "line",
      source: "gt-trace-source",
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#22d3ee",
        "line-width": 3.5,
        "line-opacity": 0.95,
      },
    });
  }
}

export function updateTracePath(map: MapLibreMap, trace: TraceResponse | null) {
  if (!map.getSource("gt-trace-source")) {
    setupTraceLayer(map);
  }

  const source = map.getSource("gt-trace-source") as any;
  if (!source) return;

  if (trace && trace.geom) {
    source.setData({
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: trace.geom,
          properties: {
            path_trust: trace.path_trust,
            length_m: trace.length_m,
          },
        },
      ],
    });
  } else {
    source.setData({
      type: "FeatureCollection",
      features: [],
    });
  }
}
