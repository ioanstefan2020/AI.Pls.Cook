import type { Map as MapLibreMap } from "maplibre-gl";
import type { NetworkResponse, ZonesResponse, DetectionsResponse } from "../api/types";
import { VOLTAGE_COLORS, DARK_VOLTAGE_COLORS, TRUST_COLORS } from "./styles";

export interface LayerVisibilityState {
  gisAssets: boolean;
  detectedAssets: boolean;
  zones: boolean;
  hvLines: boolean;
  mvLines: boolean;
  lvLines: boolean;
  substations: boolean;
  transformers: boolean;
  poles: boolean;
  boxes: boolean;
  clients: boolean;
  ghostDiff: boolean;
}

export const DEFAULT_LAYER_VISIBILITY: LayerVisibilityState = {
  gisAssets: true,
  detectedAssets: true,
  zones: true,
  hvLines: true,
  mvLines: true,
  lvLines: true,
  substations: true,
  transformers: true,
  poles: true,
  boxes: true,
  clients: true,
  ghostDiff: true,
};

export function setupMapLayers(
  map: MapLibreMap,
  networkData: NetworkResponse,
  zonesData: ZonesResponse,
  visibility: LayerVisibilityState = DEFAULT_LAYER_VISIBILITY,
  detectionsData?: DetectionsResponse | null
) {
  const gisOn = visibility.gisAssets !== false;
  const detectedOn = visibility.detectedAssets !== false;

  // 1. ZONES
  if (!map.getSource("gt-zones")) {
    map.addSource("gt-zones", {
      type: "geojson",
      data: zonesData as any,
    });

    // Zones fill with trust colours (or grey hatch for no evidence)
    map.addLayer({
      id: "gt-zones-fill",
      type: "fill",
      source: "gt-zones",
      layout: {
        visibility: gisOn && visibility.zones ? "visible" : "none",
      },
      paint: {
        "fill-color": [
          "match",
          ["get", "band"],
          "green",
          "rgba(34, 197, 94, 0.18)",
          "amber",
          "rgba(245, 158, 11, 0.22)",
          "red",
          "rgba(239, 68, 68, 0.28)",
          "rgba(148, 163, 184, 0.15)", // grey default
        ],
      },
    });

    // Zones outline
    map.addLayer({
      id: "gt-zones-line",
      type: "line",
      source: "gt-zones",
      layout: {
        visibility: gisOn && visibility.zones ? "visible" : "none",
      },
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

    // LEA (Overhead lines) - Solid lines, width interpolated by section_mm2
    map.addLayer({
      id: "gt-edges-lea",
      type: "line",
      source: "gt-edges",
      filter: ["==", ["get", "kind"], "overhead_line"],
      layout: {
        "line-cap": "round",
        "line-join": "round",
        visibility: gisOn && visibility.mvLines ? "visible" : "none",
      },
      paint: {
        "line-color": [
          "match",
          ["get", "voltage"],
          "HV",
          DARK_VOLTAGE_COLORS.HV,
          "MV",
          DARK_VOLTAGE_COLORS.MV,
          "LV",
          DARK_VOLTAGE_COLORS.LV,
          "#10b981",
        ],
        "line-width": [
          "interpolate",
          ["linear"],
          ["coalesce", ["get", "section_mm2", ["get", "attrs"]], 50],
          16,
          1.5,
          50,
          2.5,
          95,
          3.5,
          150,
          4.5,
          240,
          6.0,
        ],
      },
    });

    // LES (Underground cables) - Dashed lines, line-dasharray: [2, 2], width by section_mm2
    map.addLayer({
      id: "gt-edges-les",
      type: "line",
      source: "gt-edges",
      filter: ["==", ["get", "kind"], "underground_cable"],
      layout: {
        "line-cap": "butt",
        "line-join": "round",
        visibility: gisOn && visibility.lvLines ? "visible" : "none",
      },
      paint: {
        "line-color": [
          "match",
          ["get", "voltage"],
          "HV",
          DARK_VOLTAGE_COLORS.HV,
          "MV",
          DARK_VOLTAGE_COLORS.MV,
          "LV",
          DARK_VOLTAGE_COLORS.LV,
          "#10b981",
        ],
        "line-dasharray": [2, 2],
        "line-width": [
          "interpolate",
          ["linear"],
          ["coalesce", ["get", "section_mm2", ["get", "attrs"]], 70],
          16,
          2.0,
          70,
          3.2,
          150,
          4.5,
          240,
          6.0,
        ],
      },
    });

    // Service drop (thin grey line)
    map.addLayer({
      id: "gt-edges-drop",
      type: "line",
      source: "gt-edges",
      filter: ["==", ["get", "kind"], "service_drop"],
      layout: {
        visibility: gisOn && visibility.lvLines ? "visible" : "none",
      },
      paint: {
        "line-color": "#94a3b8",
        "line-width": 1.5,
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

    // Substation: large purple square icon
    map.addLayer({
      id: "gt-nodes-substation",
      type: "symbol",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "substation"],
      layout: {
        "icon-image": "gt-icon-substation",
        "icon-size": 0.85,
        "icon-allow-overlap": true,
        visibility: gisOn && visibility.substations ? "visible" : "none",
      },
    });

    // Transformer post: square red outline
    map.addLayer({
      id: "gt-nodes-transformer-post",
      type: "symbol",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "transformer_post"],
      layout: {
        "icon-image": "gt-icon-transformer-post",
        "icon-size": 0.85,
        "icon-allow-overlap": true,
        visibility: gisOn && visibility.transformers ? "visible" : "none",
      },
    });

    // Pole transformer
    map.addLayer({
      id: "gt-nodes-pole-transformer",
      type: "symbol",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "pole_transformer"],
      layout: {
        "icon-image": "gt-icon-pole-transformer",
        "icon-size": 0.85,
        "icon-allow-overlap": true,
        visibility: gisOn && visibility.transformers ? "visible" : "none",
      },
    });

    // Poles (small circle, concrete grey/wood brown/metal black)
    map.addLayer({
      id: "gt-nodes-pole",
      type: "symbol",
      source: "gt-nodes",
      filter: ["==", ["get", "kind"], "pole"],
      layout: {
        "icon-image": [
          "case",
          ["==", ["get", "material", ["get", "attrs"]], "wood"],
          "gt-icon-pole-wood",
          ["==", ["get", "material", ["get", "attrs"]], "metal"],
          "gt-icon-pole-metal",
          "gt-icon-pole-concrete",
        ],
        "icon-size": 0.75,
        "icon-allow-overlap": true,
        visibility: gisOn && visibility.poles ? "visible" : "none",
      },
    });

    // Distribution / branch boxes
    map.addLayer({
      id: "gt-nodes-box",
      type: "symbol",
      source: "gt-nodes",
      filter: [
        "in",
        ["get", "kind"],
        ["literal", ["distribution_box", "branch_box"]],
      ],
      layout: {
        "icon-image": [
          "case",
          ["==", ["get", "kind"], "branch_box"],
          "gt-icon-branch-box",
          "gt-icon-dist-box",
        ],
        "icon-size": 0.8,
        "icon-allow-overlap": true,
        visibility: gisOn && visibility.boxes ? "visible" : "none",
      },
    });
  } else {
    (map.getSource("gt-nodes") as any).setData(networkData.nodes);
  }

  // 4. CLIENTS (dot: consumer blue, prosumer green, producer orange)
  if (!map.getSource("gt-clients")) {
    map.addSource("gt-clients", {
      type: "geojson",
      data: networkData.clients as any,
    });

    map.addLayer({
      id: "gt-clients-dot",
      type: "symbol",
      source: "gt-clients",
      layout: {
        "icon-image": [
          "case",
          ["==", ["get", "type"], "prosumer"],
          "gt-icon-client-prosumer",
          ["==", ["get", "type"], "producer"],
          "gt-icon-client-producer",
          "gt-icon-client-consumer",
        ],
        "icon-size": 0.8,
        "icon-allow-overlap": true,
        visibility: gisOn && visibility.clients ? "visible" : "none",
      },
    });
  } else {
    (map.getSource("gt-clients") as any).setData(networkData.clients);
  }

  // 5. DETECTED ASSETS (camera detections from Mapillary / AI)
  const detectionsGeoJson = detectionsData ?? {
    type: "FeatureCollection" as const,
    features: [],
  };

  if (!map.getSource("gt-detections")) {
    map.addSource("gt-detections", {
      type: "geojson",
      data: detectionsGeoJson as any,
    });

    map.addLayer({
      id: "gt-detections-sigma",
      type: "circle",
      source: "gt-detections",
      layout: {
        visibility: detectedOn ? "visible" : "none",
      },
      paint: {
        "circle-radius": [
          "interpolate",
          ["linear"],
          ["coalesce", ["get", "sigma_m"], 2.5],
          1.0,
          3,
          3.0,
          5,
          6.0,
          8,
        ],
        "circle-color": "rgba(0, 113, 227, 0.10)",
        "circle-stroke-color": "rgba(0, 113, 227, 0.35)",
        "circle-stroke-width": 1.0,
      },
    });

    map.addLayer({
      id: "gt-detections-symbol",
      type: "symbol",
      source: "gt-detections",
      layout: {
        "icon-image": [
          "case",
          ["==", ["get", "has_transformer"], true],
          "gt-icon-detected-transformer",
          ["==", ["get", "kind"], "street_light"],
          "gt-icon-detected-light",
          ["==", ["get", "kind"], "distribution_box"],
          "gt-icon-detected-box",
          "gt-icon-detected-pole",
        ],
        "icon-size": 0.9,
        "icon-allow-overlap": true,
        visibility: detectedOn ? "visible" : "none",
      },
    });
  } else {
    (map.getSource("gt-detections") as any).setData(detectionsGeoJson);
  }
}

export function updateLayerVisibility(map: MapLibreMap, visibility: LayerVisibilityState) {
  const gisOn = visibility.gisAssets !== false;
  const detectedOn = visibility.detectedAssets !== false;

  const layerMap: Record<string, boolean> = {
    "gt-zones-fill": gisOn && visibility.zones,
    "gt-zones-line": gisOn && visibility.zones,
    "gt-edges-lea": gisOn && visibility.mvLines,
    "gt-edges-les": gisOn && visibility.lvLines,
    "gt-edges-drop": gisOn && visibility.lvLines,
    "gt-nodes-substation": gisOn && visibility.substations,
    "gt-nodes-transformer-post": gisOn && visibility.transformers,
    "gt-nodes-pole-transformer": gisOn && visibility.transformers,
    "gt-nodes-pole": gisOn && visibility.poles,
    "gt-nodes-box": gisOn && visibility.boxes,
    "gt-clients-dot": gisOn && visibility.clients,
    "gt-detections-sigma": detectedOn,
    "gt-detections-symbol": detectedOn,
  };

  for (const [id, isVisible] of Object.entries(layerMap)) {
    if (map.getLayer(id)) {
      map.setLayoutProperty(id, "visibility", isVisible ? "visible" : "none");
    }
  }
}
