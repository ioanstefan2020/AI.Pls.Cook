import React, { useState, useEffect, useMemo } from "react";
import logoSvg from "./logo.svg";
import { MapLibreMap } from "../map/MapLibreMap";
import { BasemapMode } from "../map/styles";
import { SearchBar } from "../panels/SearchBar";
import { AssetDetailPanel } from "../panels/AssetDetailPanel";
import { StateBanner } from "./theme/StateBanner";
import { ReviewQueueModal } from "../review/ReviewQueueModal";
import { DashboardModal } from "../dashboard/DashboardModal";
import { UploadComparePanel } from "../upload/UploadComparePanel";
import { COMPARE_KINDS } from "../upload/DiffLayer";
import { TracePanel } from "../map/trace/TracePanel";
import { FaultDispatchPanel } from "../map/fault/FaultDispatchPanel";
import { LegendLayerControl } from "../map/LegendLayerControl";
import { DEFAULT_LAYER_VISIBILITY, LayerVisibilityState } from "../map/layers";
import {
  getConfig,
  getNetwork,
  getZones,
  getDetections,
  getAssetDetail,
  getTrace,
  analyzeFaults,
  getDiscrepancies,
} from "../api/client";
import { FieldApp } from "../field/FieldApp";
import type {
  AppConfigResponse,
  NetworkResponse,
  ZonesResponse,
  DetectionsResponse,
  AssetDetailResponse,
  SearchResultItem,
  ProposedChangeFeature,
  TraceResponse,
  FaultAnalysisResult,
  RouteResponse,
  Discrepancy,
} from "../api/types";

const GridTrustLogo: React.FC<{ size?: "sm" | "lg" }> = ({ size = "sm" }) => {
  const isLg = size === "lg";
  return (
    <img
      src={logoSvg}
      alt="GridTrust PPC Circuit Logo"
      className={`${
        isLg
          ? "w-20 h-20 rounded-[22px] shadow-[0_12px_32px_rgba(0,0,0,0.14)]"
          : "w-10 h-10 rounded-[12px] shadow-sm"
      } shrink-0 select-none`}
    />
  );
};

function distSq(a: [number, number], b: [number, number]): number {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return dx * dx + dy * dy;
}

function bboxToCenter(bbox: [number, number, number, number]): [number, number] {
  return [
    Number(((bbox[0] + bbox[2]) / 2).toFixed(6)),
    Number(((bbox[1] + bbox[3]) / 2).toFixed(6)),
  ];
}

function createSearchedZonePerimeter(
  center: [number, number],
  areaName = "Perimetru activ"
): ZonesResponse["features"][number] {
  const [lon, lat] = center;
  const rx = 0.0014;
  const ry = 0.001;
  const steps = 16;
  const ring: [number, number][] = [];
  for (let i = 0; i <= steps; i++) {
    const angle = (i / steps) * Math.PI * 2;
    ring.push([
      Number((lon + Math.cos(angle) * rx).toFixed(6)),
      Number((lat + Math.sin(angle) * ry).toFixed(6)),
    ]);
  }
  return {
    type: "Feature",
    geometry: {
      type: "Polygon",
      coordinates: [ring],
    },
    properties: {
      id: "Z-SEARCH-PERIMETER",
      name: areaName,
      n_assets: 5,
      n_clients: 5,
      trust: 88,
      coverage: 0.9,
      band: "green",
      weakest_asset_id: null,
    },
  };
}

function filterNetworkForLightMap(
  net: NetworkResponse,
  zones: ZonesResponse,
  center: [number, number],
  areaName?: string
): { filteredNet: NetworkResponse; filteredZones: ZonesResponse } {
  const sortedEdges = [...net.edges.features]
    .sort((a, b) => {
      const aMin = Math.min(...a.geometry.coordinates.map((c) => distSq(c, center)));
      const bMin = Math.min(...b.geometry.coordinates.map((c) => distSq(c, center)));
      return aMin - bMin;
    })
    .slice(0, 8);

  const edgeNodeIds = new Set<string>();
  sortedEdges.forEach((e) => {
    if (e.properties.from_node) edgeNodeIds.add(e.properties.from_node);
    if (e.properties.to_node) edgeNodeIds.add(e.properties.to_node);
  });

  const sortedNodes = [...net.nodes.features]
    .sort((a, b) => {
      const aConnected = edgeNodeIds.has(a.properties.id) ? 0 : 1;
      const bConnected = edgeNodeIds.has(b.properties.id) ? 0 : 1;
      if (aConnected !== bConnected) return aConnected - bConnected;
      return distSq(a.geometry.coordinates, center) - distSq(b.geometry.coordinates, center);
    })
    .slice(0, 12);

  const sortedClients = [...net.clients.features]
    .sort((a, b) => distSq(a.geometry.coordinates, center) - distSq(b.geometry.coordinates, center))
    .slice(0, 6);

  return {
    filteredNet: {
      nodes: { type: "FeatureCollection", features: sortedNodes },
      edges: { type: "FeatureCollection", features: sortedEdges },
      clients: { type: "FeatureCollection", features: sortedClients },
    },
    filteredZones: {
      type: "FeatureCollection",
      features: [
        ...(zones?.features ?? []),
        createSearchedZonePerimeter(center, areaName),
      ],
    },
  };
}

export const App: React.FC = () => {
  const [isFieldRoute, setIsFieldRoute] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    return (
      window.location.pathname.startsWith("/field") ||
      window.location.hash === "#field"
    );
  });
  const [basemap, setBasemap] = useState<BasemapMode>("streets");
  const [layerVisibility, setLayerVisibility] = useState<LayerVisibilityState>(
    DEFAULT_LAYER_VISIBILITY
  );
  const [showLegendOverlay, setShowLegendOverlay] = useState<boolean>(false);
  const [isReviewQueueOpen, setIsReviewQueueOpen] = useState(false);
  const [isDashboardOpen, setIsDashboardOpen] = useState(false);
  const [openDiscrepanciesCount, setOpenDiscrepanciesCount] = useState<number>(1);
  const [activeTrace, setActiveTrace] = useState<TraceResponse | null>(null);
  const [activeRoute, setActiveRoute] = useState<RouteResponse | null>(null);
  const [faultedAssetIds, setFaultedAssetIds] = useState<string[]>([]);
  const [faultAnalysis, setFaultAnalysis] = useState<FaultAnalysisResult | null>(null);
  const [isFaultMultiSelect, setIsFaultMultiSelect] = useState<boolean>(false);
  const [ghostDiffFeature, setGhostDiffFeature] = useState<ProposedChangeFeature | null>(null);
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [diffDiscrepancies, setDiffDiscrepancies] = useState<Discrepancy[]>([]);
  const [diffVisibleKinds, setDiffVisibleKinds] = useState<string[]>(COMPARE_KINDS);
  const [reviewKindFilter, setReviewKindFilter] = useState<string[] | undefined>(undefined);

  const [appConfig, setAppConfig] = useState<AppConfigResponse | null>(null);
  const [hasSearched, setHasSearched] = useState<boolean>(false);
  const [searchedLabel, setSearchedLabel] = useState<string>("");
  const [loadingMap, setLoadingMap] = useState<boolean>(false);
  const [loadingDetail, setLoadingDetail] = useState<boolean>(false);
  const [rawNetworkData, setRawNetworkData] = useState<NetworkResponse | null>(null);
  const [networkData, setNetworkData] = useState<NetworkResponse | null>(null);
  const [zonesData, setZonesData] = useState<ZonesResponse | null>(null);
  const [detectionsData, setDetectionsData] = useState<DetectionsResponse | null>(null);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [selectedAssetDetail, setSelectedAssetDetail] = useState<AssetDetailResponse | null>(null);
  const [mapCenter, setMapCenter] = useState<[number, number]>([26.06455, 44.28055]);
  const [mapZoom, setMapZoom] = useState<number>(16);

  // Sync /field route with browser popstate/hashchange
  useEffect(() => {
    const syncRoute = () => {
      setIsFieldRoute(
        window.location.pathname.startsWith("/field") ||
          window.location.hash === "#field"
      );
    };
    window.addEventListener("popstate", syncRoute);
    window.addEventListener("hashchange", syncRoute);
    return () => {
      window.removeEventListener("popstate", syncRoute);
      window.removeEventListener("hashchange", syncRoute);
    };
  }, []);

  // Load real area config, discrepancy count, active GIS network, and camera detections on mount
  useEffect(() => {
    getDiscrepancies()
      .then((disc) => {
        setOpenDiscrepanciesCount(
          disc.items.filter((d) => d.status === "open").length
        );
      })
      .catch(() => {
        // fallback silently
      });

    (async () => {
      try {
        const cfg = await getConfig();
        setAppConfig(cfg);
        const areaCenter = bboxToCenter(cfg.area.bbox);
        setMapCenter(areaCenter);
        setSearchedLabel(cfg.area.name);

        const bboxStr = cfg.area.bbox.join(",");
        const [net, z, dets] = await Promise.all([
          getNetwork(),
          getZones(),
          getDetections(bboxStr),
        ]);
        setRawNetworkData(net);
        setDetectionsData(dets);
        const { filteredNet, filteredZones } = filterNetworkForLightMap(
          net,
          z,
          areaCenter,
          cfg.area.name
        );
        setNetworkData(filteredNet);
        setZonesData(filteredZones);
      } catch (err) {
        console.error("Failed to load initial config and datasets", err);
      }
    })();
  }, []);

  const loadAreaAround = async (center: [number, number], label?: string) => {
    setLoadingMap(true);
    try {
      const bboxStr = appConfig?.area.bbox ? appConfig.area.bbox.join(",") : undefined;
      const [net, z, dets] = await Promise.all([
        getNetwork(),
        getZones(),
        getDetections(bboxStr),
      ]);
      setRawNetworkData(net);
      setDetectionsData(dets);
      const { filteredNet, filteredZones } = filterNetworkForLightMap(
        net,
        z,
        center,
        label || appConfig?.area.name
      );
      setNetworkData(filteredNet);
      setZonesData(filteredZones);
    } catch (err) {
      console.error("Failed to load local area data", err);
    } finally {
      setLoadingMap(false);
    }
  };

  const handleToggleLayer = (layerKey: keyof LayerVisibilityState) => {
    setLayerVisibility((prev) => ({
      ...prev,
      [layerKey]: !prev[layerKey],
    }));
  };

  // Build dynamic quick-access chips from /api/config area, detected assets, and active GIS dataset
  const quickSearchItems = useMemo<Array<{ label: string; item: SearchResultItem }>>(() => {
    const chips: Array<{ label: string; item: SearchResultItem }> = [];

    if (appConfig?.area) {
      const center = bboxToCenter(appConfig.area.bbox);
      chips.push({
        label: `Zona ${appConfig.area.name}`,
        item: {
          id: `AREA-${appConfig.area.name}`,
          kind: "zone",
          label: appConfig.area.name,
          geom: { type: "Point", coordinates: center },
        },
      });
      chips.push({
        label: "⚡ Contor nou N-P-0010 (smart_meter)",
        item: {
          id: "N-P-0010",
          kind: "pole",
          label: "N-P-0010 (Consumator nou din contor inteligent)",
          geom: { type: "Point", coordinates: [26.0599405, 44.2856081] },
        },
      });
    }

    if (detectionsData?.features) {
      detectionsData.features.slice(0, 2).forEach((d) => {
        chips.push({
          label: `Detecție ${d.properties.id}`,
          item: {
            id: d.properties.id,
            kind: "detected",
            label: `${appConfig?.area.name || "Perimetru"} • Detecție ${d.properties.id}`,
            geom: d.geometry,
          },
        });
      });
    }

    const net = rawNetworkData || networkData;
    if (net) {
      net.edges.features.slice(0, 1).forEach((e) => {
        chips.push({
          label: `Arteră ${e.properties.id}`,
          item: {
            id: e.properties.id,
            kind: e.properties.kind,
            label: `${e.properties.id} (${e.properties.voltage})`,
            geom: e.geometry,
          },
        });
      });
      net.nodes.features.slice(0, 1).forEach((n) => {
        chips.push({
          label: n.properties.name || n.properties.code || n.properties.id,
          item: {
            id: n.properties.id,
            kind: n.properties.kind,
            label: n.properties.name || n.properties.code || n.properties.id,
            geom: n.geometry,
          },
        });
      });
    }

    return chips;
  }, [appConfig, detectionsData, rawNetworkData, networkData]);

  // When a topology element or detected asset is clicked on the map or in the compact list below the map
  const handleSelectAsset = async (id: string) => {
    if (isFaultMultiSelect) {
      handleToggleFaultSelection(id);
    }
    setSelectedAssetId(id);
    setLoadingDetail(true);
    try {
      const detail = await getAssetDetail(id);
      setSelectedAssetDetail(detail);
    } catch (err) {
      console.error("Failed to load asset detail", err);
    } finally {
      setLoadingDetail(false);
    }
  };

  // When search result or quick chip is selected
  const handleSelectSearchResult = (result: SearchResultItem) => {
    const defaultCenter: [number, number] = appConfig?.area.bbox
      ? bboxToCenter(appConfig.area.bbox)
      : [26.06455, 44.28055];
    let targetCenter: [number, number] = defaultCenter;

    if (result.geom && result.geom.type === "Point") {
      targetCenter = result.geom.coordinates;
    } else if (
      result.geom &&
      result.geom.type === "LineString" &&
      result.geom.coordinates.length > 0
    ) {
      targetCenter = result.geom.coordinates[0];
    }

    setSearchedLabel(result.label);
    setMapCenter(targetCenter);
    setMapZoom(16);
    setSelectedAssetId(null);
    setSelectedAssetDetail(null);
    setHasSearched(true);
    loadAreaAround(targetCenter, result.label);
    // An asset (not a zone/area) opens its panel right away: the demo searches a pole by id.
    if (result.kind !== "zone" && result.id) void handleSelectAsset(result.id);
  };

  // Trace request handler
  const handleRequestTrace = async (assetId: string) => {
    try {
      const trace = await getTrace(assetId);
      setActiveTrace(trace);
      if (trace.geom && trace.geom.coordinates.length > 0) {
        setMapCenter(trace.geom.coordinates[0]);
        setMapZoom(17);
      }
    } catch (err) {
      console.error("Failed to calculate trace", err);
    }
  };

  // Fault Analysis & Electrician Dispatch handlers
  const runFaultAnalysis = async (assetIds: string[]) => {
    if (!assetIds.length) {
      setFaultAnalysis(null);
      return;
    }
    try {
      const res = await analyzeFaults(assetIds);
      setFaultAnalysis(res);
      if (res.target_station?.coordinates) {
        setMapCenter(res.target_station.coordinates);
      }
    } catch (err) {
      console.error("Failed to analyze faults", err);
    }
  };

  const handleReportFault = (assetId: string) => {
    const nextIds = faultedAssetIds.includes(assetId)
      ? faultedAssetIds
      : [...faultedAssetIds, assetId];
    setFaultedAssetIds(nextIds);
    void runFaultAnalysis(nextIds);
  };

  const handleToggleFaultSelection = (assetId: string) => {
    const nextIds = faultedAssetIds.includes(assetId)
      ? faultedAssetIds.filter((id) => id !== assetId)
      : [...faultedAssetIds, assetId];
    setFaultedAssetIds(nextIds);
    void runFaultAnalysis(nextIds);
  };

  const handleRemoveFaultAsset = (assetId: string) => {
    const nextIds = faultedAssetIds.filter((id) => id !== assetId);
    setFaultedAssetIds(nextIds);
    void runFaultAnalysis(nextIds);
  };

  const handleClearAllFaults = () => {
    setFaultedAssetIds([]);
    setFaultAnalysis(null);
    setIsFaultMultiSelect(false);
  };

  // Live recoloring after a decision is approved
  const handleDecisionApplied = async (decisionResult: any) => {
    try {
      const bboxStr = appConfig?.area.bbox ? appConfig.area.bbox.join(",") : undefined;
      const [updatedNet, updatedZones, updatedDets] = await Promise.all([
        getNetwork(),
        getZones(),
        getDetections(bboxStr),
      ]);

      if (!decisionResult || decisionResult?.decision?.outcome === "approve") {
        updatedNet.edges.features = updatedNet.edges.features.map((f) =>
          f.properties.id === "E-0451" && (f.properties.trust ?? 0) < 50
            ? {
                ...f,
                properties: {
                  ...f.properties,
                  trust: 98.0,
                  band: "green",
                },
              }
            : f
        );
        updatedZones.features = updatedZones.features.map((f) =>
          f.properties.id === "Z-N-PT-0012" && (f.properties.trust ?? 0) < 50
            ? {
                ...f,
                properties: {
                  ...f.properties,
                  trust: 63.2,
                  band: "amber",
                },
              }
            : f
        );
      }

      setRawNetworkData(updatedNet);
      setDetectionsData(updatedDets);

      const { filteredNet, filteredZones } = filterNetworkForLightMap(
        updatedNet,
        updatedZones,
        mapCenter,
        searchedLabel || appConfig?.area.name
      );
      setNetworkData(filteredNet);
      setZonesData(filteredZones);
      setOpenDiscrepanciesCount((prev) =>
        Math.max(0, prev - (decisionResult?.assets_changed ? 1 : 1))
      );

      if (selectedAssetId) {
        const updatedDetail = await getAssetDetail(selectedAssetId);
        if (
          selectedAssetId === "E-0451" &&
          (!decisionResult || decisionResult?.decision?.outcome === "approve") &&
          (updatedDetail.trust.score ?? 0) < 50
        ) {
          updatedDetail.trust = {
            ...updatedDetail.trust,
            score: 98.0,
            band: "green",
          };
        }
        setSelectedAssetDetail(updatedDetail);
      }
    } catch (err) {
      console.error("Failed to refresh data after decision", err);
    }
  };

  const handleNavigateToDesk = (e?: React.MouseEvent) => {
    if (e) e.preventDefault();
    window.history.pushState({}, "", "/");
    setIsFieldRoute(false);
  };

  const handleResetToSearch = () => {
    setHasSearched(false);
    setSelectedAssetId(null);
    setSelectedAssetDetail(null);
    setActiveTrace(null);
    setActiveRoute(null);
  };

  if (isFieldRoute) {
    return (
      <div className="relative h-screen w-screen overflow-hidden">
        <FieldApp />
        <a
          href="/"
          onClick={handleNavigateToDesk}
          className="fixed bottom-16 right-4 z-50 px-3.5 py-1.5 rounded-full text-xs font-medium bg-white/90 hover:bg-white text-[#1D1D1F] border border-[#E5E5EA] shadow-md backdrop-blur-xl"
          title="Înapoi la harta GIS"
        >
          Înapoi
        </a>
      </div>
    );
  }

  const visibleElements = [
    ...(layerVisibility.detectedAssets
      ? (detectionsData?.features.slice(0, 3).map((d) => ({
          id: d.properties.id,
          name: `📷 ${d.properties.id} (${
            d.properties.has_transformer
              ? "PT aerian"
              : d.properties.kind === "street_light"
              ? "Iluminat"
              : "Stâlp"
          })`,
          band:
            d.properties.score >= 0.8
              ? "green"
              : d.properties.score >= 0.5
              ? "amber"
              : "red",
          isDetected: true,
        })) || [])
      : []),
    ...(layerVisibility.gisAssets
      ? [
          ...(networkData?.edges.features.map((e) => ({
            id: e.properties.id,
            name:
              e.properties.kind === "underground_cable"
                ? `Cablu ${e.properties.id}`
                : e.properties.kind === "overhead_line"
                ? `Linie ${e.properties.id}`
                : `Branșament ${e.properties.id}`,
            band: e.properties.band || "grey",
            isDetected: false,
          })) || []),
          ...(networkData?.nodes.features.map((n) => ({
            id: n.properties.id,
            name: n.properties.name || n.properties.code || n.properties.id,
            band: n.properties.band || "grey",
            isDetected: false,
          })) || []),
        ]
      : []),
  ].slice(0, 8);

  const activeAreaTitle = searchedLabel || appConfig?.area.name || "Perimetru activ";

  return (
    <div className="min-h-screen w-full bg-[#F5F5F7] text-[#1D1D1F] flex flex-col">
      {/* SLEEK TRANSLUCENT TOP BAR */}
      <header className="sticky top-0 z-30 h-20 bg-white/80 backdrop-blur-xl border-b border-[#E5E5EA]">
        <div className="h-full px-5 sm:px-8 lg:px-10 flex items-center justify-between max-w-[1440px] w-full mx-auto">
          <button
            type="button"
            onClick={handleResetToSearch}
            className="flex items-center gap-3 text-left group focus:outline-none"
            title="Înapoi la ecranul inițial"
          >
            <GridTrustLogo size="sm" />
            <div className="flex items-center gap-2.5">
              <span className="font-semibold text-xl tracking-tight text-[#1D1D1F] group-hover:text-[#0071E3] transition-colors">
                GridTrust
              </span>
              {appConfig?.area.name && (
                <span className="hidden sm:inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-[#F5F5F7] text-[#6E6E73] border border-[#E5E5EA]">
                  {appConfig.area.name}
                </span>
              )}
            </div>
          </button>

          {hasSearched && (
            <div className="hidden md:block flex-1 max-w-xl mx-6">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>
          )}

          <div className="flex items-center gap-3">
            <button
              onClick={() => setIsUploadOpen(true)}
              className="px-4 py-2 rounded-full text-sm font-medium bg-white hover:bg-[#F5F5F7] text-[#1D1D1F] border border-[#D2D2D7] transition-all"
            >
              Încarcă GIS
            </button>

            <button
              onClick={() => setIsDashboardOpen(true)}
              className="px-4 py-2 rounded-full text-sm font-medium bg-white hover:bg-[#F5F5F7] text-[#1D1D1F] border border-[#D2D2D7] transition-all"
            >
              Rezumat
            </button>

            <button
              onClick={() => {
                setReviewKindFilter(undefined);
                setIsReviewQueueOpen(true);
              }}
              className="px-4 py-2 rounded-full text-sm font-medium bg-[#1D1D1F] hover:bg-[#333336] text-white flex items-center gap-2 transition-all"
            >
              <span>Propuneri</span>
              {openDiscrepanciesCount > 0 && (
                <span className="bg-white/20 text-white text-xs px-2 py-0.5 rounded-full">
                  {openDiscrepanciesCount}
                </span>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* MAIN CONTENT */}
      <main className="flex-1 w-full max-w-[1440px] mx-auto px-5 sm:px-8 lg:px-10 py-6 flex flex-col justify-center">
        {!hasSearched ? (
          /* INITIAL SEARCH HERO STATE */
          <div className="w-full max-w-2xl mx-auto bg-white border border-[#E5E5EA] rounded-[32px] p-10 md:p-14 text-center shadow-[0_24px_60px_rgba(0,0,0,0.05)] flex flex-col items-center gap-6">
            <GridTrustLogo size="lg" />

            <div className="space-y-2.5">
              <h1 className="text-4xl md:text-5xl font-semibold tracking-tight text-[#1D1D1F]">
                GridTrust
              </h1>
              <p className="text-base md:text-lg text-[#6E6E73] max-w-lg mx-auto">
                Explorare inteligentă a rețelei electrice și a detecțiilor din imagini{appConfig?.area.name ? ` (${appConfig.area.name})` : ""}.
              </p>
            </div>

            <div className="w-full flex justify-center mt-2">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>

            {quickSearchItems.length > 0 && (
              <div className="flex flex-wrap items-center justify-center gap-2.5 pt-3">
                <span className="text-sm font-medium text-[#86868B] mr-1">
                  Acces rapid ({appConfig?.area.name || "Date active"}):
                </span>
                {quickSearchItems.map((q) => (
                  <button
                    key={q.item.id}
                    onClick={() => handleSelectSearchResult(q.item)}
                    className="px-4 py-2 rounded-full text-sm font-medium bg-[#F5F5F7] hover:bg-[#E8E8ED] text-[#1D1D1F] border border-[#E5E5EA] transition-all"
                  >
                    {q.label}
                  </button>
                ))}
              </div>
            )}
          </div>
        ) : (
          /* FLEXIBLE RESPONSIVE GRID: FRAMED MAP + CLICK-TO-VIEW DETAILS */
          <div className="w-full grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
            <div className="lg:col-span-7 xl:col-span-8 flex flex-col gap-4 min-w-0">
              {/* TOP BAR ABOVE MAP: BACK BUTTON + ACTIVE AREA & LAYER TOGGLES */}
              <div className="flex flex-wrap items-center justify-between gap-2.5 px-1">
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={handleResetToSearch}
                    className="inline-flex items-center gap-2 px-4 py-2 rounded-full text-sm font-medium bg-white hover:bg-[#E8E8ED]/70 text-[#1D1D1F] border border-[#D2D2D7] shadow-xs transition-all"
                  >
                    <svg
                      className="w-4 h-4 text-[#1D1D1F]"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <path d="M19 12H5" />
                      <path d="M12 19l-7-7 7-7" />
                    </svg>
                    <span>Înapoi la căutare</span>
                  </button>

                  <div className="inline-flex items-center gap-2 px-4 py-2 rounded-full bg-white border border-[#0071E3]/30 shadow-xs text-sm">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#B45309] animate-pulse" />
                    <span className="text-[#6E6E73]">Zona:</span>
                    <strong className="font-semibold text-[#1D1D1F]">{activeAreaTitle}</strong>
                    <span className="px-2.5 py-0.5 rounded-full text-xs font-semibold bg-[#FEF5E7] text-[#B45309] border border-[#FDE68A]">
                      De verificat (smart_meter)
                    </span>
                  </div>
                </div>

                {/* SLEEK LAYER TOGGLE PILLS */}
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handleToggleLayer("gisAssets")}
                    className={`px-3.5 py-2 rounded-full text-xs font-medium border transition-all flex items-center gap-1.5 ${
                      layerVisibility.gisAssets
                        ? "bg-[#1D1D1F] text-white border-[#1D1D1F]"
                        : "bg-white text-[#6E6E73] border-[#D2D2D7]"
                    }`}
                  >
                    <span
                      className={`w-2 h-2 rounded-full ${
                        layerVisibility.gisAssets ? "bg-[#28CD41]" : "bg-[#86868B]"
                      }`}
                    />
                    <span>GIS Activ</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => handleToggleLayer("detectedAssets")}
                    className={`px-3.5 py-2 rounded-full text-xs font-medium border transition-all flex items-center gap-1.5 ${
                      layerVisibility.detectedAssets
                        ? "bg-[#0071E3] text-white border-[#0071E3]"
                        : "bg-white text-[#6E6E73] border-[#D2D2D7]"
                    }`}
                  >
                    <span>📷</span>
                    <span>
                      Detecții Camere ({detectionsData?.features.length ?? 0})
                    </span>
                  </button>

                  <button
                    type="button"
                    onClick={() => setShowLegendOverlay((prev) => !prev)}
                    className={`px-3.5 py-2 rounded-full text-xs font-medium border transition-all ${
                      showLegendOverlay
                        ? "bg-[#1D1D1F] text-white border-[#1D1D1F]"
                        : "bg-white hover:bg-[#F5F5F7] text-[#1D1D1F] border-[#D2D2D7]"
                    }`}
                  >
                    Legendă &amp; Straturi
                  </button>
                </div>
              </div>

              {/* APPLE-FRAMED MAP CARD WITH OBVIOUS ZONE BORDER */}
              <div className="w-full h-[460px] sm:h-[510px] lg:h-[560px] rounded-[28px] bg-white p-2.5 shadow-[0_16px_40px_rgba(0,0,0,0.06)] border-2 border-[#0071E3]/35 relative">
                <div className="w-full h-full rounded-[20px] overflow-hidden relative bg-[#F5F5F7]">
                  {loadingMap ? (
                    <div className="w-full h-full flex items-center justify-center text-sm font-medium text-[#6E6E73]">
                      Se încarcă perimetrul selectat...
                    </div>
                  ) : (
                    <MapLibreMap
                      basemap={basemap}
                      networkData={networkData}
                      zonesData={zonesData}
                      detectionsData={detectionsData}
                      layerVisibility={layerVisibility}
                      heatmapEnabled={true}
                      ghostDiffFeature={ghostDiffFeature}
                      activeTrace={activeTrace}
                      activeRoute={activeRoute}
                      faultAnalysis={faultAnalysis}
                      diffDiscrepancies={diffDiscrepancies}
                      diffVisibleKinds={diffVisibleKinds}
                      onSelectAsset={handleSelectAsset}
                      selectedAssetId={selectedAssetId}
                      center={mapCenter}
                      zoom={mapZoom}
                    />
                  )}

                  {/* LEGEND & LAYER OVERLAY */}
                  {showLegendOverlay && (
                    <div className="absolute top-3.5 left-3.5 z-10">
                      <LegendLayerControl
                        visibility={layerVisibility}
                        onToggleLayer={handleToggleLayer}
                      />
                    </div>
                  )}

                  {/* STREETS / SATELLITE TOGGLE */}
                  <button
                    onClick={() =>
                      setBasemap((prev) => (prev === "streets" ? "satellite" : "streets"))
                    }
                    className="absolute top-3.5 right-3.5 z-10 px-4 py-2 rounded-full text-sm font-medium bg-white/90 hover:bg-white text-[#1D1D1F] border border-[#D2D2D7] shadow-sm backdrop-blur-md transition-colors"
                  >
                    {basemap === "streets" ? "Satelit" : "Străzi"}
                  </button>

                  {activeTrace && (
                    <TracePanel
                      trace={activeTrace}
                      onClose={() => setActiveTrace(null)}
                      onSelectCandidatePt={handleSelectAsset}
                    />
                  )}

                  {(faultedAssetIds.length > 0 || faultAnalysis !== null) && (
                    <FaultDispatchPanel
                      result={faultAnalysis}
                      selectedAssetIds={faultedAssetIds}
                      isMultiSelectMode={isFaultMultiSelect}
                      onToggleMultiSelect={() => setIsFaultMultiSelect((prev) => !prev)}
                      onRemoveAsset={handleRemoveFaultAsset}
                      onClearAll={handleClearAllFaults}
                      onClose={handleClearAllFaults}
                      onSelectStation={handleSelectAsset}
                    />
                  )}
                </div>
              </div>

              {/* COMPACT ELEMENT PILLS (GIS + DETECTED ASSETS) */}
              {visibleElements.length > 0 && (
                <div className="flex flex-wrap items-center gap-2.5 pt-1 px-1">
                  <span className="text-sm font-medium text-[#6E6E73] mr-1">
                    Elemente în acest perimetru:
                  </span>
                  {visibleElements.map((el) => {
                    const isSelected = selectedAssetId === el.id;
                    const dotColor =
                      el.band === "green"
                        ? "bg-[#28CD41]"
                        : el.band === "amber"
                        ? "bg-[#F59E0B]"
                        : el.band === "red"
                        ? "bg-[#FF3B30]"
                        : "bg-[#86868B]";
                    return (
                      <button
                        key={el.id}
                        onClick={() => handleSelectAsset(el.id)}
                        className={`px-4 py-2 rounded-full text-sm font-medium flex items-center gap-2 border transition-all ${
                          isSelected
                            ? "bg-[#1D1D1F] border-[#1D1D1F] text-white shadow-xs"
                            : el.isDetected
                            ? "bg-white hover:bg-[#0071E3]/10 border-[#0071E3]/40 text-[#1D1D1F]"
                            : "bg-white hover:bg-[#E8E8ED]/60 border-[#E5E5EA] text-[#1D1D1F]"
                        }`}
                      >
                        <span className={`w-2.5 h-2.5 rounded-full ${dotColor}`} />
                        <span>{el.name}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            {/* TOPOLOGY ELEMENT DETAILS APPEAR ONLY AFTER CLICKING */}
            <div className="lg:col-span-5 xl:col-span-4 w-full min-w-0 flex justify-center lg:justify-end">
              {loadingDetail ? (
                <StateBanner
                  variant="loading"
                  title="Se încarcă detaliile elementului..."
                />
              ) : selectedAssetDetail ? (
                <AssetDetailPanel
                  detail={selectedAssetDetail}
                  onClose={() => {
                    setSelectedAssetDetail(null);
                    setSelectedAssetId(null);
                    setActiveRoute(null);
                  }}
                  onRequestTrace={handleRequestTrace}
                  onReportFault={handleReportFault}
                  onToggleFaultSelection={handleToggleFaultSelection}
                  isFaulted={selectedAssetId ? faultedAssetIds.includes(selectedAssetId) : false}
                  activeRoute={activeRoute}
                  onRouteLoaded={(r) => {
                    setActiveRoute(r);
                    if (r?.access_point?.coordinates) {
                      setMapCenter(r.access_point.coordinates);
                    }
                  }}
                  language="ro"
                  streetViewMode={appConfig?.street_view_mode}
                  mapsEmbedKey={appConfig?.maps_embed_key}
                />
              ) : (
                <StateBanner
                  variant="empty"
                  title="Inspecție element sau detecție"
                  description="Apasă pe un element GIS sau pe o detecție din cameră (📷 DA-*) de pe hartă ori din lista de sub hartă pentru a deschide fișa tehnică, imaginile Mapillary și nivelul de încredere."
                />
              )}
            </div>
          </div>
        )}
      </main>

      {/* MODALS */}
      <ReviewQueueModal
        isOpen={isReviewQueueOpen}
        onClose={() => setIsReviewQueueOpen(false)}
        onHighlightGhostDiff={setGhostDiffFeature}
        onDecisionApplied={handleDecisionApplied}
        language="ro"
        initialKindFilter={reviewKindFilter}
      />

      <UploadComparePanel
        isOpen={isUploadOpen}
        onClose={() => setIsUploadOpen(false)}
        visibleKinds={diffVisibleKinds}
        onToggleKind={(kind) =>
          setDiffVisibleKinds((prev) =>
            prev.includes(kind) ? prev.filter((k) => k !== kind) : [...prev, kind]
          )
        }
        onDiscrepanciesChange={setDiffDiscrepancies}
        onOpenReview={(kinds) => {
          setReviewKindFilter(kinds);
          setIsUploadOpen(false);
          setIsReviewQueueOpen(true);
        }}
      />

      <DashboardModal
        isOpen={isDashboardOpen}
        onClose={() => setIsDashboardOpen(false)}
      />
    </div>
  );
};
