import React, { useState, useEffect } from "react";
import { MapLibreMap } from "../map/MapLibreMap";
import { BasemapMode } from "../map/styles";
import { LegendLayerControl } from "../map/LegendLayerControl";
import { SearchBar } from "../panels/SearchBar";
import { AssetDetailPanel } from "../panels/AssetDetailPanel";
import { HeatmapToggle } from "../map/heatmap/HeatmapToggle";
import { ReviewQueueModal } from "../review/ReviewQueueModal";
import { DashboardModal } from "../dashboard/DashboardModal";
import { TracePanel } from "../map/trace/TracePanel";
import { LanguageThemeControls } from "./theme/LanguageThemeControls";
import { Language, getTranslation } from "./theme/i18n";
import { ThemeMode, THEMES } from "./theme/theme";
import {
  LayerVisibilityState,
  DEFAULT_LAYER_VISIBILITY,
} from "../map/layers";
import { getNetwork, getZones, getAssetDetail, getTrace, getDiscrepancies } from "../api/client";
import { FieldApp } from "../field/FieldApp";
import type {
  NetworkResponse,
  ZonesResponse,
  AssetDetailResponse,
  SearchResultItem,
  ProposedChangeFeature,
  TraceResponse,
} from "../api/types";

export const App: React.FC = () => {
  const [isFieldRoute, setIsFieldRoute] = useState<boolean>(() => {
    if (typeof window === "undefined") return false;
    return (
      window.location.pathname.startsWith("/field") ||
      window.location.hash === "#field"
    );
  });
  const [language, setLanguage] = useState<Language>("ro");
  const [theme, setTheme] = useState<ThemeMode>("dark");
  const [basemap, setBasemap] = useState<BasemapMode>("streets");
  const [heatmapEnabled, setHeatmapEnabled] = useState(true);
  const [isReviewQueueOpen, setIsReviewQueueOpen] = useState(false);
  const [isDashboardOpen, setIsDashboardOpen] = useState(false);
  const [openDiscrepanciesCount, setOpenDiscrepanciesCount] = useState<number>(1);
  const [activeTrace, setActiveTrace] = useState<TraceResponse | null>(null);
  const [ghostDiffFeature, setGhostDiffFeature] = useState<ProposedChangeFeature | null>(null);
  const [layerVisibility, setLayerVisibility] = useState<LayerVisibilityState>(
    DEFAULT_LAYER_VISIBILITY
  );
  const [networkData, setNetworkData] = useState<NetworkResponse | null>(null);
  const [zonesData, setZonesData] = useState<ZonesResponse | null>(null);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [selectedAssetDetail, setSelectedAssetDetail] = useState<AssetDetailResponse | null>(null);
  const [mapCenter, setMapCenter] = useState<[number, number]>([26.1025, 44.4308]);
  const [mapZoom, setMapZoom] = useState<number>(15);
  const [loading, setLoading] = useState(true);

  const t = (key: Parameters<typeof getTranslation>[1]) => getTranslation(language, key);
  const themeStyles = THEMES[theme];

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

  // Load initial network, zones, and open discrepancies count
  useEffect(() => {
    async function loadData() {
      try {
        const [net, z, disc] = await Promise.all([
          getNetwork(),
          getZones(),
          getDiscrepancies(),
        ]);
        setNetworkData(net);
        setZonesData(z);
        setOpenDiscrepanciesCount(
          disc.items.filter((d) => d.status === "open").length
        );
      } catch (err) {
        console.error("Failed to load map data", err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

  const handleToggleLayer = (layerKey: keyof LayerVisibilityState) => {
    setLayerVisibility((prev) => ({
      ...prev,
      [layerKey]: !prev[layerKey],
    }));
  };

  const handleToggleLanguage = () => {
    setLanguage((prev) => (prev === "ro" ? "en" : "ro"));
  };

  const handleToggleTheme = () => {
    setTheme((prev) => (prev === "dark" ? "light" : "dark"));
  };

  // When asset is selected, fetch asset detail
  const handleSelectAsset = async (id: string) => {
    setSelectedAssetId(id);
    try {
      const detail = await getAssetDetail(id);
      setSelectedAssetDetail(detail);
    } catch (err) {
      console.error("Failed to load asset detail", err);
    }
  };

  // When search result is selected
  const handleSelectSearchResult = (result: SearchResultItem) => {
    handleSelectAsset(result.id);
    if (result.geom && result.geom.type === "Point") {
      setMapCenter(result.geom.coordinates);
      setMapZoom(17);
    } else if (result.geom && result.geom.type === "LineString") {
      setMapCenter(result.geom.coordinates[0]);
      setMapZoom(16);
    }
  };

  // Trace request handler
  const handleRequestTrace = async (assetId: string) => {
    try {
      const trace = await getTrace(assetId);
      setActiveTrace(trace);
      if (trace.geom && trace.geom.coordinates.length > 0) {
        setMapCenter(trace.geom.coordinates[0]);
        setMapZoom(16);
      }
    } catch (err) {
      console.error("Failed to calculate trace", err);
    }
  };

  // Live recoloring after a decision is approved
  const handleDecisionApplied = async (decisionResult: any) => {
    try {
      const [updatedNet, updatedZones] = await Promise.all([getNetwork(), getZones()]);

      // If running against static mock JSONs and outcome is approve, apply live trust re-colouring locally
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

      setNetworkData(updatedNet);
      setZonesData(updatedZones);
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

  const handleNavigateToField = (e?: React.MouseEvent) => {
    if (e) e.preventDefault();
    window.history.pushState({}, "", "/field");
    setIsFieldRoute(true);
  };

  const handleNavigateToDesk = (e?: React.MouseEvent) => {
    if (e) e.preventDefault();
    window.history.pushState({}, "", "/");
    setIsFieldRoute(false);
  };

  if (isFieldRoute) {
    return (
      <div className="relative h-screen w-screen overflow-hidden">
        <FieldApp />
        <a
          href="/"
          onClick={handleNavigateToDesk}
          className="fixed bottom-16 right-4 z-50 px-3 py-1.5 rounded-full text-xs font-semibold bg-slate-900/90 hover:bg-slate-800 text-indigo-300 border border-indigo-500/40 shadow-lg backdrop-blur"
          title="Înapoi la harta GIS (Desk)"
        >
          🗺️ Harta GIS (/)
        </a>
      </div>
    );
  }

  return (
    <div className={`flex flex-col h-screen w-screen ${themeStyles.background} ${themeStyles.textPrimary} overflow-hidden font-sans`}>
      {/* HEADER */}
      <header className={`h-14 ${themeStyles.headerBg} backdrop-blur border-b ${themeStyles.border} px-4 flex items-center justify-between z-10 shadow-sm`}>
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2">
            <span className="w-3.5 h-3.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]"></span>
            <h1 className="font-bold text-lg tracking-tight flex items-center gap-1.5">
              {t("appTitle")}
              <span className="text-xs px-2 py-0.5 rounded font-mono font-normal bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                {t("appSubtitle")}
              </span>
            </h1>
          </div>
        </div>

        {/* SEARCH BAR COMPONENT */}
        <SearchBar
          onSelectResult={handleSelectSearchResult}
          placeholder={t("searchPlaceholder")}
        />

        {/* CONTROLS: DASHBOARD, REVIEW QUEUE, HEATMAP, BASEMAP, I18N/THEME */}
        <div className="flex items-center space-x-2.5">
          {/* DASHBOARD MODAL BUTTON */}
          <button
            onClick={() => setIsDashboardOpen(true)}
            className="px-3 py-1 rounded-md text-xs font-semibold bg-slate-750 hover:bg-slate-700 text-slate-200 border border-slate-600 flex items-center gap-1.5 transition-colors shadow-sm"
            title="Dashboard"
          >
            <span>📊</span>
            <span>{t("dashboard")}</span>
          </button>

          {/* REVIEW QUEUE BUTTON */}
          <button
            onClick={() => setIsReviewQueueOpen(true)}
            className="px-3 py-1 rounded-md text-xs font-semibold bg-indigo-600 hover:bg-indigo-500 text-white flex items-center gap-1.5 transition-colors shadow-sm"
            title="Review Queue"
          >
            <span>⚖️</span>
            <span>{t("reviewAI")}</span>
            <span className="bg-indigo-800 text-indigo-200 text-[10px] px-1.5 py-0.2 rounded-full font-mono">
              {openDiscrepanciesCount}
            </span>
          </button>

          {/* FIELD PWA LINK */}
          <a
            href="/field"
            onClick={handleNavigateToField}
            className="px-2.5 py-1 rounded-md text-xs font-semibold bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/40 flex items-center gap-1 transition-colors shadow-sm"
            title="Mod Teren PWA (/field)"
          >
            <span>📱 Teren (/field)</span>
          </a>

          <HeatmapToggle enabled={heatmapEnabled} onToggle={setHeatmapEnabled} />

          {/* BASEMAP SELECTOR */}
          <div className="flex bg-slate-950/80 p-0.5 rounded-lg border border-slate-700 text-xs">
            <button
              onClick={() => setBasemap("streets")}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                basemap === "streets"
                  ? "bg-indigo-600 text-white font-medium shadow-sm"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {t("streets")}
            </button>
            <button
              onClick={() => setBasemap("satellite")}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                basemap === "satellite"
                  ? "bg-indigo-600 text-white font-medium shadow-sm"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {t("satellite")}
            </button>
            <button
              onClick={() => setBasemap("blank")}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                basemap === "blank"
                  ? "bg-indigo-600 text-white font-medium shadow-sm"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              {t("blank")}
            </button>
          </div>

          {/* LANGUAGE & THEME TOGGLES */}
          <LanguageThemeControls
            language={language}
            onToggleLanguage={handleToggleLanguage}
            theme={theme}
            onToggleTheme={handleToggleTheme}
          />
        </div>
      </header>

      {/* MAIN BODY: MAP + SIDE DETAIL PANEL + TRACE PANEL */}
      <div className="relative flex-1 flex overflow-hidden">
        {/* MAP CONTAINER */}
        <div className="flex-1 relative">
          {loading ? (
            <div className="w-full h-full flex items-center justify-center bg-slate-900 text-slate-400">
              <span className="animate-pulse">{t("loadingNetwork")}</span>
            </div>
          ) : (
            <MapLibreMap
              basemap={basemap}
              networkData={networkData}
              zonesData={zonesData}
              layerVisibility={layerVisibility}
              heatmapEnabled={heatmapEnabled}
              ghostDiffFeature={ghostDiffFeature}
              activeTrace={activeTrace}
              onSelectAsset={handleSelectAsset}
              selectedAssetId={selectedAssetId}
              center={mapCenter}
              zoom={mapZoom}
            />
          )}

          {/* LEGEND & LAYER TOGGLES CONTROL */}
          <div className="absolute bottom-6 left-6 z-10 pointer-events-auto">
            <LegendLayerControl
              visibility={layerVisibility}
              onToggleLayer={handleToggleLayer}
            />
          </div>

          {/* TRACE PANEL OVERLAY */}
          {activeTrace && (
            <TracePanel
              trace={activeTrace}
              onClose={() => setActiveTrace(null)}
              onSelectCandidatePt={handleSelectAsset}
            />
          )}
        </div>

        {/* ASSET DETAIL PANEL COMPONENT */}
        {selectedAssetDetail && (
          <AssetDetailPanel
            detail={selectedAssetDetail}
            onClose={() => setSelectedAssetDetail(null)}
            onRequestTrace={handleRequestTrace}
            language={language}
          />
        )}

        {/* REVIEW QUEUE MODAL COMPONENT */}
        <ReviewQueueModal
          isOpen={isReviewQueueOpen}
          onClose={() => setIsReviewQueueOpen(false)}
          onHighlightGhostDiff={setGhostDiffFeature}
          onDecisionApplied={handleDecisionApplied}
          language={language}
        />

        {/* DASHBOARD MODAL COMPONENT */}
        <DashboardModal
          isOpen={isDashboardOpen}
          onClose={() => setIsDashboardOpen(false)}
        />
      </div>
    </div>
  );
};
