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
  zoom = 15,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreInstance | null>(null);
  const centerMarkerRef = useRef<maplibregl.Marker | null>(null);

  // Initialize Map
  useEffect(() => {
    if (!mapContainerRef.current) return;

    const bounds: [[number, number], [number, number]] = [
      [center[0] - 0.004, center[1] - 0.003],
      [center[0] + 0.004, center[1] + 0.003],
    ];

    const map = new maplibregl.Map({
      container: mapContainerRef.current,
      style: BASEMAP_STYLES[basemap],
      center,
      zoom,
      minZoom: 15,
      maxZoom: 19,
      maxBounds: bounds,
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

    // Interaction handlers
    const interactiveLayerIds = [
      "gt-nodes-substation",
      "gt-nodes-transformer-post",
      "gt-nodes-pole-transformer",
      "gt-nodes-pole",
      "gt-nodes-box",
      "gt-edges-lea",
      "gt-edges-les",
      "gt-edges-drop",
      "gt-clients-dot",
      "gt-zones-fill",
      "gt-zones-heatmap-fill",
      "gt-zones-hatch-layer",
      "gt-ghost-diff-line",
      "gt-trace-line",
    ];

    map.on("click", (e) => {
      const features = map.queryRenderedFeatures(e.point, {
        layers: interactiveLayerIds.filter((id) => map.getLayer(id)),
      });

      if (features.length > 0 && onSelectAsset) {
        const feat = features[0];
        const props = feat.properties || {};
        const id = props.id || props.code;
        const layerId = feat.layer.id;

        let type: "node" | "edge" | "client" | "zone" = "node";
        if (layerId.includes("edges") || layerId.includes("ghost") || layerId.includes("trace")) {
          type = "edge";
        } else if (layerId.includes("clients")) {
          type = "client";
        } else if (layerId.includes("zones")) {
          type = "zone";
        }

        if (id) {
          onSelectAsset(id, type);
        }
      }
    });

    // Pointer cursor on hover
    map.on("mousemove", (e) => {
      const features = map.queryRenderedFeatures(e.point, {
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

  // Update center, zoom, and tight maxBounds when search location changes
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const bounds: [[number, number], [number, number]] = [
      [center[0] - 0.004, center[1] - 0.003],
      [center[0] + 0.004, center[1] + 0.003],
    ];
    map.setMaxBounds(bounds);
    map.jumpTo({ center, zoom });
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
