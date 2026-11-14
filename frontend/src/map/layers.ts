import type { Map as MapLibreMap } from "maplibre-gl";
import type { NetworkResponse, ZonesResponse } from "../api/types";
import { VOLTAGE_COLORS, TRUST_COLORS } from "./styles";

export function setupMapLayers(
  map: MapLibreMap,
  networkData: NetworkResponse,
  zonesData: ZonesResponse
) {
  // 1. ZONES
  if (!map.getSource("gt-zones")) {
    map.addSource("gt-zones", {
      type: "geojson",
      data: zonesData as any,
    });

    // Zones fill
    map.addLayer({
      id: "gt-zones-fill",
      type: "fill",
      source: "gt-zones",
      paint: {
        "fill-color": [
          "match",
          ["get", "band"],
          "green",
          "rgba(34, 197, 94, 0.15)",
          "amber",
          "rgba(245, 158, 11, 0.20)",
          "red",
          "rgba(239, 68, 68, 0.25)",
          "rgba(148, 163, 184, 0.15)", // grey default
        ],
      },
    });

    // Zones outline
    map.addLayer({
      id: "gt-zones-line",
      type: "line",
      source: "gt-zones",
      paint: {
        "line-color": [
          "match",
          ["get", "band"],
          "green",
          TRUST_COLORS.green,
          "amber",
          TRUST_COLORS.amber,
          "red",
          TRUST_COLORS.red,
          TRUST_COLORS.grey,
        ],
        "line-width": 2,
        "line-dasharray": [3, 2],
      },
    });
  } else {
    (map.getSource("gt-zones") as any).setData(zonesData);
  }

  // 2. EDGES
  if (!map.getSource("gt-edges")) {
    map.addSource("gt-edges", {
      type: "geojson",
      data: networkData.edges as any,
    });

    // LEA (Overhead lines) - Solid lines
    map.addLayer({
      id: "gt-edges-lea",
      type: "line",
      source: "gt-edges",
      filter: ["==", ["get", "kind"], "overhead_line"],
      paint: {
        "line-color": [
          "match",
          ["get", "voltage"],
          "HV",
          VOLTAGE_COLORS.HV,
          "MV",
          VOLTAGE_COLORS.MV,
          "LV",
          VOLTAGE_COLORS.LV,
          "#64748b",
        ],
        "line-width": [
          "interpolate",
          ["linear"],
          ["zoom"],
          12,
          1.5,
          16,
          3.5,
          19,
          5.0,
        ],
      },
    });

    // LES (Underground cables) - Dashed lines
    map.addLayer({
      id: "gt-edges-les",
      type: "line",
      source: "gt-edges",
      filter: ["==", ["get", "kind"], "underground_cable"],
      paint: {
        "line-color": [
          "match",
          ["get", "voltage"],
          "HV",
          VOLTAGE_COLORS.HV,
          "MV",
          VOLTAGE_COLORS.MV,
          "LV",
          VOLTAGE_COLORS.LV,
          "#64748b",
        ],
        "line-dasharray": [2, 2],
        "line-width": [
          "interpolate",
          ["linear"],
          ["zoom"],
          12,
          1.5,
          16,
          3.0,
          19,
          4.5,
        ],
      },
    });

    // Service drop
    map.addLayer({
      id: "gt-edges-drop",
      type: "line",
      source: "gt-edges",
      filter: ["==", ["get", "kind"], "service_drop"],
      paint: {
        "line-color": "#94a3b8",
        "line-width": 1.2,
      },
    });
  } else {
    (map.getSource("gt-edges") as any).setData(networkData.edges);
  }

  // 3. NODES
  if (!map.getSource("gt-nodes")) {
    map.addSource("gt-nodes", {
      type: "geojson",
      data: networkData.nodes as any,
    });

    // Substation: large square / circle
    map.addLayer({
      id: "gt-nodes-substation",
      type: "circle",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "substation"],
      paint: {
        "circle-radius": 10,
        "circle-color": VOLTAGE_COLORS.HV,
        "circle-stroke-width": 3,
        "circle-stroke-color": "#ffffff",
      },
    });

    // Transformer post: square red outline
    map.addLayer({
      id: "gt-nodes-transformer-post",
      type: "circle",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "transformer_post"],
      paint: {
        "circle-radius": 7,
        "circle-color": "#ffffff",
        "circle-stroke-width": 3,
        "circle-stroke-color": VOLTAGE_COLORS.MV,
      },
    });

    // Poles
    map.addLayer({
      id: "gt-nodes-pole",
      type: "circle",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "pole"],
      paint: {
        "circle-radius": 4,
        "circle-color": "#64748b",
        "circle-stroke-width": 1.5,
        "circle-stroke-color": "#ffffff",
      },
    });

    // Distribution boxes
    map.addLayer({
      id: "gt-nodes-box",
      type: "circle",
      source: "gt-nodes",
      filter: [
        "in",
        ["get", "kind"],
        ["literal", ["distribution_box", "branch_box"]],
      ],
      paint: {
        "circle-radius": 5,
        "circle-color": "#0ea5e9",
        "circle-stroke-width": 1.5,
        "circle-stroke-color": "#ffffff",
      },
    });
  } else {
    (map.getSource("gt-nodes") as any).setData(networkData.nodes);
  }

  // 4. CLIENTS
  if (!map.getSource("gt-clients")) {
    map.addSource("gt-clients", {
      type: "geojson",
      data: networkData.clients as any,
    });

    map.addLayer({
      id: "gt-clients-dot",
      type: "circle",
      source: "gt-clients",
      paint: {
        "circle-radius": [
          "interpolate",
          ["linear"],
          ["zoom"],
          13,
          2.5,
          16,
          4.5,
          19,
          6.0,
        ],
        "circle-color": [
          "match",
          ["get", "type"],
          "prosumer",
          "#10b981", // green
          "producer",
          "#f97316", // orange
          "#3b82f6", // consumer blue
        ],
        "circle-stroke-width": 1,
        "circle-stroke-color": "#ffffff",
      },
    });
  } else {
    (map.getSource("gt-clients") as any).setData(networkData.clients);
  }
}
