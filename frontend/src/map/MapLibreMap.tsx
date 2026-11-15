import React, { useEffect, useRef } from "react";
import maplibregl, { Map as MapLibreInstance } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { BASEMAP_STYLES, BasemapMode, createHatchPatternImage } from "./styles";
import {
  setupMapLayers,
  updateLayerVisibility,
  LayerVisibilityState,
  DEFAULT_LAYER_VISIBILITY,
} from "./layers";
import { registerAllMapIcons } from "./icons";
import { setupZoneHeatmapLayer, toggleZoneHeatmap } from "./heatmap/ZoneHeatmap";
import { setupGhostDiffLayer, updateGhostDiffFeature } from "../review/GhostDiffLayer";
import { setupTraceLayer, updateTracePath } from "./trace/TraceLayer";
import { setupRouteLayer, updateRouteLayer } from "./route/RouteLayer";
import { setupDiffLayer, updateDiffLayer, COMPARE_KINDS } from "../upload/DiffLayer";
import { setupFaultLayer, updateFaultLayer, fitFaultBounds } from "./fault/FaultLayer";
import type {
  NetworkResponse,
  ZonesResponse,
  ProposedChangeFeature,
  TraceResponse,
  FaultAnalysisResult,
  DetectionsResponse,
  RouteResponse,
  Discrepancy,
} from "../api/types";

const NO_DIFFS: Discrepancy[] = [];

interface MapLibreMapProps {
  basemap: BasemapMode;
  networkData: NetworkResponse | null;
  zonesData: ZonesResponse | null;
  detectionsData?: DetectionsResponse | null;
  layerVisibility?: LayerVisibilityState;
  heatmapEnabled?: boolean;
  ghostDiffFeature?: ProposedChangeFeature | null;
  activeTrace?: TraceResponse | null;
  activeRoute?: RouteResponse | null;
  faultAnalysis?: FaultAnalysisResult | null;
  diffDiscrepancies?: Discrepancy[];
  diffVisibleKinds?: string[];
  onSelectAsset?: (id: string, type?: "node" | "edge" | "client" | "zone" | "detected") => void;
  selectedAssetId?: string | null;
  center?: [number, number];
  zoom?: number;
}

export const MapLibreMap: React.FC<MapLibreMapProps> = ({
  basemap,
  networkData,
  zonesData,
  detectionsData = null,
  layerVisibility = DEFAULT_LAYER_VISIBILITY,
  heatmapEnabled = true,
  ghostDiffFeature = null,
  activeTrace = null,
  activeRoute = null,
  faultAnalysis = null,
  diffDiscrepancies = NO_DIFFS,
  diffVisibleKinds = COMPARE_KINDS,
  onSelectAsset,
  selectedAssetId,
  center = [26.06455, 44.28055],
  zoom = 15,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreInstance | null>(null);
  const centerMarkerRef = useRef<maplibregl.Marker | null>(null);
  const onSelectAssetRef = useRef(onSelectAsset);
  onSelectAssetRef.current = onSelectAsset;
  const diffRef = useRef({ items: diffDiscrepancies, kinds: diffVisibleKinds });
  diffRef.current = { items: diffDiscrepancies, kinds: diffVisibleKinds };

  // Initialize Map
  useEffect(() => {
    if (!mapContainerRef.current) return;

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: BASEMAP_STYLES[basemap],
      center,
      zoom,
      minZoom: 10,
      maxZoom: 19,
      fadeDuration: 0,
      attributionControl: false,
      pitchWithRotate: false,
      dragRotate: false,
    });

    map.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");

    // Apple Maps-style searched zone anchor marker at center
    const markerEl = document.createElement("div");
    markerEl.style.pointerEvents = "none";
    markerEl.innerHTML = `
      <div style="position:relative;display:flex;align-items:center;justify-content:center;width:36px;height:36px;">
        <span style="position:absolute;width:34px;height:34px;border-radius:9999px;background:rgba(0,113,227,0.18);border:1.5px solid rgba(0,113,227,0.45);"></span>
        <span style="position:relative;width:12px;height:12px;border-radius:9999px;background:#0071E3;border:2.5px solid #FFFFFF;box-shadow:0 2px 6px rgba(0,113,227,0.45);"></span>
      </div>
    `;
    const centerMarker = new maplibregl.Marker({ element: markerEl, anchor: "center" })
      .setLngLat(center)
      .addTo(map);
    centerMarkerRef.current = centerMarker;

    map.on("load", () => {
      // Register custom programmatic icons
      try {
        registerAllMapIcons(map);
      } catch (err) {
        console.warn("Could not register map icons", err);
      }

      // Add grey hatch pattern for unverified/no evidence
      try {
        const hatchImg = createHatchPatternImage();
        if (!map.hasImage("gt-hatch-grey")) {
          map.addImage("gt-hatch-grey", hatchImg);
        }
      } catch (err) {
        console.warn("Could not register hatch pattern image", err);
      }

      if (networkData && zonesData) {
        setupMapLayers(map, networkData, zonesData, layerVisibility, detectionsData);
        setupZoneHeatmapLayer(map, zonesData, { enabled: heatmapEnabled, opacity: 0.14 });
        setupGhostDiffLayer(map);
        setupTraceLayer(map);
        setupRouteLayer(map);
        setupDiffLayer(map);
        setupFaultLayer(map);
        updateDiffLayer(map, diffRef.current.items, diffRef.current.kinds);
        if (ghostDiffFeature) {
          updateGhostDiffFeature(map, ghostDiffFeature);
        }
        if (activeTrace) {
          updateTracePath(map, activeTrace);
        }
        if (activeRoute) {
          updateRouteLayer(map, activeRoute);
        }
        if (faultAnalysis) {
          updateFaultLayer(map, faultAnalysis);
          fitFaultBounds(map, faultAnalysis);
        }
      }
    });

    // Interaction handlers (exclude zone polygon fills so they never intercept clicks on topology)
    const interactiveLayerIds = [
      "gt-detections-symbol",
      "gt-nodes-substation",
      "gt-nodes-transformer-post",
      "gt-nodes-pole-transformer",
      "gt-nodes-pole",
      "gt-nodes-box",
      "gt-clients-dot",
      "gt-edges-lea",
      "gt-edges-les",
      "gt-edges-drop",
      "gt-ghost-diff-line",
      "gt-trace-line",
      "gt-diff-point",
      "gt-diff-line",
      "gt-diff-line-ghost",
    ];

    map.on("click", (e) => {
      const bbox: [maplibregl.PointLike, maplibregl.PointLike] = [
        [e.point.x - 10, e.point.y - 10],
        [e.point.x + 10, e.point.y + 10],
      ];
      const features = map.queryRenderedFeatures(bbox, {
        layers: interactiveLayerIds.filter((id) => map.getLayer(id)),
      });

      if (features.length > 0 && onSelectAssetRef.current) {
        const sorted = [...features].sort((a, b) => {
          const priorityFor = (layerId: string) => {
            if (layerId.includes("detections")) return 0;
            if (layerId.includes("nodes")) return 1;
            if (layerId.includes("clients")) return 2;
            return 3;
          };
          return priorityFor(a.layer.id) - priorityFor(b.layer.id);
        });

        const feat = sorted[0];
        const props = feat.properties || {};
        const layerId = feat.layer.id;
        const isDiff = layerId.startsWith("gt-diff");
        const id = isDiff ? props.asset_id : props.id || props.code;

        let type: "node" | "edge" | "client" | "zone" | "detected" = "node";
        if (layerId.includes("detections")) {
          type = "detected";
        } else if (layerId.includes("edges") || layerId.includes("ghost") || layerId.includes("trace")) {
          type = "edge";
        } else if (layerId.includes("clients")) {
          type = "client";
        } else if (isDiff && feat.geometry.type !== "Point") {
          type = "edge";
        }

        if (id) {
          onSelectAssetRef.current(id, type);
        }
      }
    });

    // Pointer cursor on hover
    map.on("mousemove", (e) => {
      const bbox: [maplibregl.PointLike, maplibregl.PointLike] = [
        [e.point.x - 6, e.point.y - 6],
        [e.point.x + 6, e.point.y + 6],
      ];
      const features = map.queryRenderedFeatures(bbox, {
        layers: interactiveLayerIds.filter((id) => map.getLayer(id)),
      });
      map.getCanvas().style.cursor = features.length > 0 ? "pointer" : "";
    });

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Handle Basemap Switch
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    map.setStyle(BASEMAP_STYLES[basemap]);

    map.once("style.load", () => {
      try {
        registerAllMapIcons(map);
      } catch (err) {
        // ignore
      }

      try {
        const hatchImg = createHatchPatternImage();
        if (!map.hasImage("gt-hatch-grey")) {
          map.addImage("gt-hatch-grey", hatchImg);
        }
      } catch (err) {
        // ignore
      }

      if (networkData && zonesData) {
        setupMapLayers(map, networkData, zonesData, layerVisibility, detectionsData);
        setupZoneHeatmapLayer(map, zonesData, { enabled: heatmapEnabled, opacity: 0.14 });
        setupGhostDiffLayer(map);
        setupTraceLayer(map);
        setupRouteLayer(map);
        setupDiffLayer(map);
        setupFaultLayer(map);
        updateDiffLayer(map, diffRef.current.items, diffRef.current.kinds);
        if (ghostDiffFeature) {
          updateGhostDiffFeature(map, ghostDiffFeature);
        }
        if (activeTrace) {
          updateTracePath(map, activeTrace);
        }
        if (activeRoute) {
          updateRouteLayer(map, activeRoute);
        }
        if (faultAnalysis) {
          updateFaultLayer(map, faultAnalysis);
          fitFaultBounds(map, faultAnalysis);
        }
      }
    });
  }, [basemap]);

  // Update Data Layers when data changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    if (networkData && zonesData) {
      setupMapLayers(map, networkData, zonesData, layerVisibility, detectionsData);
      setupZoneHeatmapLayer(map, zonesData, { enabled: heatmapEnabled, opacity: 0.14 });
    }
  }, [networkData, zonesData, detectionsData]);

  // Update visibility on changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    updateLayerVisibility(map, layerVisibility);
  }, [layerVisibility]);

  // Update Heatmap toggle
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    toggleZoneHeatmap(map, heatmapEnabled);
  }, [heatmapEnabled]);

  // Update Ghost Diff Feature
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    updateGhostDiffFeature(map, ghostDiffFeature);
  }, [ghostDiffFeature]);

  // Update Trace Path
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    updateTracePath(map, activeTrace);
  }, [activeTrace]);

  // Update Route Layer
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    updateRouteLayer(map, activeRoute);
  }, [activeRoute]);

  // Update GIS vs detections diff layer
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    updateDiffLayer(map, diffDiscrepancies, diffVisibleKinds);
  }, [diffDiscrepancies, diffVisibleKinds]);

  // Update Fault Isolation Layer
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    updateFaultLayer(map, faultAnalysis);
    if (faultAnalysis) {
      fitFaultBounds(map, faultAnalysis);
    }
  }, [faultAnalysis]);

  // Update center and zoom when search location changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    map.easeTo({ center, zoom, duration: 300 });
    if (centerMarkerRef.current) {
      centerMarkerRef.current.setLngLat(center);
    }
  }, [center, zoom]);

  return (
    <div className="relative w-full h-full">
      <div ref={mapContainerRef} className="w-full h-full absolute inset-0" />
    </div>
  );
};
