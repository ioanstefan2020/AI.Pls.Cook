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
import type {
  NetworkResponse,
  ZonesResponse,
  ProposedChangeFeature,
  TraceResponse,
} from "../api/types";

export const TOPOLOGY_MIN_ZOOM = 15.5; // 150% zoom threshold

export function zoomToPercent(zoom: number): number {
  return Math.max(50, Math.round(100 + (zoom - 13) * 20));
}

export interface ViewportSettledInfo {
  bounds: [number, number, number, number]; // [west, south, east, north]
  center: [number, number];
  zoom: number;
  isZoomedInEnough: boolean;
}

export interface ViewportMovingInfo {
  zoom: number;
  isZoomedInEnough: boolean;
}

interface MapLibreMapProps {
  basemap: BasemapMode;
  networkData: NetworkResponse | null;
  zonesData: ZonesResponse | null;
  layerVisibility?: LayerVisibilityState;
  heatmapEnabled?: boolean;
  ghostDiffFeature?: ProposedChangeFeature | null;
  activeTrace?: TraceResponse | null;
  onSelectAsset?: (id: string, type: "node" | "edge" | "client" | "zone") => void;
  selectedAssetId?: string | null;
  center?: [number, number];
  zoom?: number;
  onViewportSettled?: (info: ViewportSettledInfo) => void;
  onViewportMoving?: (info: ViewportMovingInfo) => void;
}

export const MapLibreMap: React.FC<MapLibreMapProps> = ({
  basemap,
  networkData,
  zonesData,
  layerVisibility = DEFAULT_LAYER_VISIBILITY,
  heatmapEnabled = true,
  ghostDiffFeature = null,
  activeTrace = null,
  onSelectAsset,
  selectedAssetId,
  center = [26.1025, 44.4308], // Bucharest coordinates near sample area
  zoom = 16.5,
  onViewportSettled,
  onViewportMoving,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreInstance | null>(null);
  const centerMarkerRef = useRef<maplibregl.Marker | null>(null);
  const stillnessTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const onSelectAssetRef = useRef(onSelectAsset);
  onSelectAssetRef.current = onSelectAsset;
  const onViewportSettledRef = useRef(onViewportSettled);
  onViewportSettledRef.current = onViewportSettled;
  const onViewportMovingRef = useRef(onViewportMoving);
  onViewportMovingRef.current = onViewportMoving;

  // Initialize Map
  useEffect(() => {
    if (!mapContainerRef.current) return;

    const cityBounds: [[number, number], [number, number]] = [
      [25.95, 44.35],
      [26.25, 44.55],
    ];

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: BASEMAP_STYLES[basemap],
      center,
      zoom,
      minZoom: 11,
      maxZoom: 19,
      maxBounds: cityBounds,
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
      <div style="position:relative;display:flex;align-items:center;justify-content:center;width:40px;height:40px;">
        <span style="position:absolute;width:36px;height:36px;border-radius:9999px;background:rgba(0,113,227,0.18);border:1.5px solid rgba(0,113,227,0.45);"></span>
        <span style="position:relative;width:13px;height:13px;border-radius:9999px;background:#0071E3;border:2.5px solid #FFFFFF;box-shadow:0 2px 6px rgba(0,113,227,0.45);"></span>
      </div>
    `;
    const centerMarker = new maplibregl.Marker({ element: markerEl, anchor: "center" })
      .setLngLat(center)
      .addTo(map);
    centerMarkerRef.current = centerMarker;

    const clearStillnessTimer = () => {
      if (stillnessTimerRef.current) {
        clearTimeout(stillnessTimerRef.current);
        stillnessTimerRef.current = null;
      }
    };

    const scheduleViewportCheck = () => {
      clearStillnessTimer();
      const z = map.getZoom();
      const isZoomedInEnough = z >= TOPOLOGY_MIN_ZOOM;

      if (!isZoomedInEnough) {
        const b = map.getBounds();
        const c = map.getCenter();
        onViewportSettledRef.current?.({
          bounds: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()],
          center: [c.lng, c.lat],
          zoom: z,
          isZoomedInEnough: false,
        });
        return;
      }

      onViewportMovingRef.current?.({
        zoom: z,
        isZoomedInEnough: true,
      });

      stillnessTimerRef.current = setTimeout(() => {
        const b = map.getBounds();
        const c = map.getCenter();
        const curZ = map.getZoom();
        if (centerMarkerRef.current) {
          centerMarkerRef.current.setLngLat([c.lng, c.lat]);
        }
        onViewportSettledRef.current?.({
          bounds: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()],
          center: [c.lng, c.lat],
          zoom: curZ,
          isZoomedInEnough: curZ >= TOPOLOGY_MIN_ZOOM,
        });
      }, 2000);
    };

    map.on("movestart", () => {
      clearStillnessTimer();
      const z = map.getZoom();
      onViewportMovingRef.current?.({
        zoom: z,
        isZoomedInEnough: z >= TOPOLOGY_MIN_ZOOM,
      });
    });

    map.on("move", () => {
      clearStillnessTimer();
      const z = map.getZoom();
      onViewportMovingRef.current?.({
        zoom: z,
        isZoomedInEnough: z >= TOPOLOGY_MIN_ZOOM,
      });
    });

    map.on("moveend", () => {
      scheduleViewportCheck();
    });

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
        setupMapLayers(map, networkData, zonesData, layerVisibility);
        setupZoneHeatmapLayer(map, zonesData, { enabled: heatmapEnabled, opacity: 0.14 });
        setupGhostDiffLayer(map);
        setupTraceLayer(map);
        if (ghostDiffFeature) {
          updateGhostDiffFeature(map, ghostDiffFeature);
        }
        if (activeTrace) {
          updateTracePath(map, activeTrace);
        }
      }

      scheduleViewportCheck();
    });

    // Interaction handlers (exclude zone polygon fills so they never intercept clicks on topology)
    const interactiveLayerIds = [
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
          const aPriority = a.layer.id.includes("nodes")
            ? 0
            : a.layer.id.includes("clients")
            ? 1
            : 2;
          const bPriority = b.layer.id.includes("nodes")
            ? 0
            : b.layer.id.includes("clients")
            ? 1
            : 2;
          return aPriority - bPriority;
        });

        const feat = sorted[0];
        const props = feat.properties || {};
        const id = props.id || props.code;
        const layerId = feat.layer.id;

        let type: "node" | "edge" | "client" | "zone" = "node";
        if (layerId.includes("edges") || layerId.includes("ghost") || layerId.includes("trace")) {
          type = "edge";
        } else if (layerId.includes("clients")) {
          type = "client";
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
      clearStillnessTimer();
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
        setupMapLayers(map, networkData, zonesData, layerVisibility);
        setupZoneHeatmapLayer(map, zonesData, { enabled: heatmapEnabled, opacity: 0.14 });
        setupGhostDiffLayer(map);
        setupTraceLayer(map);
        if (ghostDiffFeature) {
          updateGhostDiffFeature(map, ghostDiffFeature);
        }
        if (activeTrace) {
          updateTracePath(map, activeTrace);
        }
      }
    });
  }, [basemap]);

  // Update Data Layers when data changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !map.isStyleLoaded()) return;

    if (networkData && zonesData) {
      setupMapLayers(map, networkData, zonesData, layerVisibility);
      setupZoneHeatmapLayer(map, zonesData, { enabled: heatmapEnabled, opacity: 0.14 });
    }
  }, [networkData, zonesData]);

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

  // Update center and zoom when search location or explicit zoom target changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    map.easeTo({ center, zoom, duration: 350 });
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
