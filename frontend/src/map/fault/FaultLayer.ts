import type { Map as MapLibreMap, LngLatBoundsLike } from "maplibre-gl";
import type { FaultAnalysisResult } from "../../api/types";

export function setupFaultLayer(map: MapLibreMap) {
  if (!map.getSource("gt-fault-source")) {
    map.addSource("gt-fault-source", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: [],
      },
    });

    // 1. Shared common upstream line glow
    map.addLayer({
      id: "gt-fault-shared-glow",
      type: "line",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "fault_shared_line"],
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#ef4444",
        "line-width": 11,
        "line-opacity": 0.45,
        "line-blur": 4,
      },
    });

    // 2. Shared common upstream line core
    map.addLayer({
      id: "gt-fault-shared-line",
      type: "line",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "fault_shared_line"],
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#dc2626",
        "line-width": 4.5,
        "line-opacity": 0.95,
      },
    });

    // 3. Unshared branch lines (connecting individual faults to common branch)
    map.addLayer({
      id: "gt-fault-branch-line",
      type: "line",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "fault_branch_line"],
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#f59e0b",
        "line-width": 3,
        "line-dasharray": [2, 2],
        "line-opacity": 0.9,
      },
    });

    // 4. Fault marker outer pulsing halo
    map.addLayer({
      id: "gt-fault-markers-halo",
      type: "circle",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "reported_fault"],
      paint: {
        "circle-radius": 14,
        "circle-color": "#ef4444",
        "circle-opacity": 0.35,
      },
    });

    // 5. Fault marker pin
    map.addLayer({
      id: "gt-fault-markers",
      type: "circle",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "reported_fault"],
      paint: {
        "circle-radius": 7,
        "circle-color": "#dc2626",
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2,
      },
    });

    // 6. Common Root Cause Junction (Lowest Common Ancestor)
    map.addLayer({
      id: "gt-fault-root-junction",
      type: "circle",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "root_cause_junction"],
      paint: {
        "circle-radius": 9,
        "circle-color": "#f59e0b",
        "circle-stroke-color": "#78350f",
        "circle-stroke-width": 2.5,
      },
    });

    // 7. Target Electrician Station Pin
    map.addLayer({
      id: "gt-fault-target-station",
      type: "circle",
      source: "gt-fault-source",
      filter: ["==", ["get", "role"], "target_station"],
      paint: {
        "circle-radius": 11,
        "circle-color": "#10b981",
        "circle-stroke-color": "#064e3b",
        "circle-stroke-width": 3,
      },
    });
  }
}

export function updateFaultLayer(map: MapLibreMap, result: FaultAnalysisResult | null) {
  if (!map.getSource("gt-fault-source")) {
    setupFaultLayer(map);
  }

  const source = map.getSource("gt-fault-source") as any;
  if (!source) return;

  if (result && result.all_geom && result.all_geom.features.length > 0) {
    source.setData(result.all_geom);
  } else {
    source.setData({
      type: "FeatureCollection",
      features: [],
    });
  }
}

export function fitFaultBounds(map: MapLibreMap, result: FaultAnalysisResult) {
  if (!result.all_geom || !result.all_geom.features.length) return;

  let minLon = Infinity;
  let maxLon = -Infinity;
  let minLat = Infinity;
  let maxLat = -Infinity;

  const pushCoord = (c: [number, number]) => {
    if (c[0] < minLon) minLon = c[0];
    if (c[0] > maxLon) maxLon = c[0];
    if (c[1] < minLat) minLat = c[1];
    if (c[1] > maxLat) maxLat = c[1];
  };

  for (const feat of result.all_geom.features) {
    if (feat.geometry.type === "Point") {
      pushCoord(feat.geometry.coordinates as [number, number]);
    } else if (feat.geometry.type === "LineString") {
      for (const pt of feat.geometry.coordinates) {
        pushCoord(pt as [number, number]);
      }
    }
  }

  if (minLon !== Infinity && maxLon !== -Infinity) {
    const bounds: LngLatBoundsLike = [
      [minLon, minLat],
      [maxLon, maxLat],
    ];
    try {
      map.fitBounds(bounds, {
        padding: { top: 80, bottom: 80, left: 80, right: 380 },
        maxZoom: 18,
        duration: 800,
      });
    } catch {
      // Ignore if map unmounted
    }
  }
}
