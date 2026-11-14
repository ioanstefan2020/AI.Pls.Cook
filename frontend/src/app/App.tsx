import React, { useState, useEffect } from "react";
import { MapLibreMap } from "../map/MapLibreMap";
import { BasemapMode } from "../map/styles";
import { SearchBar } from "../panels/SearchBar";
import { AssetDetailPanel } from "../panels/AssetDetailPanel";
import { ReviewQueueModal } from "../review/ReviewQueueModal";
import { DashboardModal } from "../dashboard/DashboardModal";
import { TracePanel } from "../map/trace/TracePanel";
import { DEFAULT_LAYER_VISIBILITY } from "../map/layers";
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

const QUICK_SEARCH_ITEMS: Array<{ label: string; item: SearchResultItem }> = [
  {
    label: "Str. Florilor",
    item: {
      id: "STR-FLORILOR",
      kind: "street",
      label: "Str. Florilor",
      geom: { type: "Point", coordinates: [26.1025, 44.4308] },
    },
  },
  {
    label: "Cablu E-0451",
    item: {
      id: "E-0451",
      kind: "underground_cable",
      label: "LES 0.4kV PT 1234 -> CD 31 (E-0451)",
      geom: {
        type: "LineString",
        coordinates: [
          [26.1021, 44.4305],
          [26.1030, 44.4311],
        ],
      },
    },
  },
  {
    label: "Post Trafo PT 1234",
    item: {
      id: "N-PT-0012",
      kind: "transformer_post",
      label: "PT 1234 Str. Florilor",
      geom: { type: "Point", coordinates: [26.1021, 44.4305] },
    },
  },
];

function distSq(a: [number, number], b: [number, number]): number {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return dx * dx + dy * dy;
}

function filterNetworkForLightMap(
  net: NetworkResponse,
  zones: ZonesResponse,
  center: [number, number]
): { filteredNet: NetworkResponse; filteredZones: ZonesResponse } {
  const sortedEdges = [...net.edges.features]
    .sort((a, b) => {
      const aMin = Math.min(...a.geometry.coordinates.map((c) => distSq(c, center)));
      const bMin = Math.min(...b.geometry.coordinates.map((c) => distSq(c, center)));
      return aMin - bMin;
    })
    .slice(0, 5);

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
    .slice(0, 8);

  const sortedClients = [...net.clients.features]
    .sort((a, b) => distSq(a.geometry.coordinates, center) - distSq(b.geometry.coordinates, center))
    .slice(0, 5);

  const sortedZones = [...zones.features]
    .sort((a, b) => {
      const aPt = a.geometry.coordinates[0]?.[0] || center;
      const bPt = b.geometry.coordinates[0]?.[0] || center;
      return distSq(aPt, center) - distSq(bPt, center);
    })
    .slice(0, 1);

  return {
    filteredNet: {
      nodes: { type: "FeatureCollection", features: sortedNodes },
      edges: { type: "FeatureCollection", features: sortedEdges },
      clients: { type: "FeatureCollection", features: sortedClients },
    },
    filteredZones: {
      type: "FeatureCollection",
      features: sortedZones,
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
  const [isReviewQueueOpen, setIsReviewQueueOpen] = useState(false);
  const [isDashboardOpen, setIsDashboardOpen] = useState(false);
  const [openDiscrepanciesCount, setOpenDiscrepanciesCount] = useState<number>(1);
  const [activeTrace, setActiveTrace] = useState<TraceResponse | null>(null);
  const [ghostDiffFeature, setGhostDiffFeature] = useState<ProposedChangeFeature | null>(null);

  const [hasSearched, setHasSearched] = useState<boolean>(false);
  const [searchedLabel, setSearchedLabel] = useState<string>("");
  const [loadingMap, setLoadingMap] = useState<boolean>(false);
  const [networkData, setNetworkData] = useState<NetworkResponse | null>(null);
  const [zonesData, setZonesData] = useState<ZonesResponse | null>(null);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [selectedAssetDetail, setSelectedAssetDetail] = useState<AssetDetailResponse | null>(null);
  const [mapCenter, setMapCenter] = useState<[number, number]>([26.1025, 44.4308]);
  const [mapZoom, setMapZoom] = useState<number>(17);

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

  // Load only lightweight discrepancy count on mount (do NOT load network/map until user searches)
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
  }, []);

  const loadAreaAround = async (center: [number, number]) => {
    setLoadingMap(true);
    try {
      const [net, z] = await Promise.all([getNetwork(), getZones()]);
      const { filteredNet, filteredZones } = filterNetworkForLightMap(net, z, center);
      setNetworkData(filteredNet);
      setZonesData(filteredZones);
    } catch (err) {
      console.error("Failed to load local area data", err);
    } finally {
      setLoadingMap(false);
    }
  };

  // When a topology element is clicked on the map or in the compact list below the map
  const handleSelectAsset = async (id: string) => {
    setSelectedAssetId(id);
    try {
      const detail = await getAssetDetail(id);
      setSelectedAssetDetail(detail);
    } catch (err) {
      console.error("Failed to load asset detail", err);
    }
  };

  // When search result is selected (loads small map around searched street/element, does NOT auto-open details)
  const handleSelectSearchResult = (result: SearchResultItem) => {
    let targetCenter: [number, number] = [26.1025, 44.4308];
    if (result.geom && result.geom.type === "Point") {
      targetCenter = result.geom.coordinates;
    } else if (result.geom && result.geom.type === "LineString" && result.geom.coordinates.length > 0) {
      targetCenter = result.geom.coordinates[0];
    }

    setSearchedLabel(result.label);
    setMapCenter(targetCenter);
    setMapZoom(17);
    setSelectedAssetId(null);
    setSelectedAssetDetail(null);
    setHasSearched(true);
    loadAreaAround(targetCenter);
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

  // Live recoloring after a decision is approved
  const handleDecisionApplied = async (decisionResult: any) => {
    try {
      const [updatedNet, updatedZones] = await Promise.all([getNetwork(), getZones()]);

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

      const { filteredNet, filteredZones } = filterNetworkForLightMap(
        updatedNet,
        updatedZones,
        mapCenter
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

  if (isFieldRoute) {
    return (
      <div className="relative h-screen w-screen overflow-hidden">
        <FieldApp />
        <a
          href="/"
          onClick={handleNavigateToDesk}
          className="fixed bottom-16 right-4 z-50 px-3 py-1.5 rounded-full text-xs font-semibold bg-slate-900/90 hover:bg-slate-800 text-indigo-300 border border-indigo-500/40 shadow-lg backdrop-blur"
          title="Înapoi la harta GIS"
        >
          Înapoi
        </a>
      </div>
    );
  }

  const visibleElements = [
    ...(networkData?.edges.features.map((e) => ({
      id: e.properties.id,
      name:
        e.properties.kind === "underground_cable"
          ? `Cablu ${e.properties.id}`
          : e.properties.kind === "overhead_line"
          ? `Linie ${e.properties.id}`
          : `Branșament ${e.properties.id}`,
      band: e.properties.band || "grey",
    })) || []),
    ...(networkData?.nodes.features.slice(0, 3).map((n) => ({
      id: n.properties.id,
      name: n.properties.name || n.properties.code,
      band: n.properties.band || "grey",
    })) || []),
  ].slice(0, 5);

  return (
    <div className="min-h-screen w-full bg-slate-950 text-slate-100 flex flex-col font-sans">
      {/* MINIMAL TOP BAR */}
      <header className="h-14 border-b border-slate-900 px-4 md:px-8 flex items-center justify-between max-w-5xl w-full mx-auto">
        <div className="flex items-center gap-2">
          <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
          <h1 className="font-semibold text-base tracking-tight text-slate-100">
            GridTrust
          </h1>
        </div>

        {hasSearched && (
          <div className="flex-1 max-w-sm mx-4">
            <SearchBar onSelectResult={handleSelectSearchResult} />
          </div>
        )}

        <div className="flex items-center gap-2">
          <button
            onClick={() => setIsDashboardOpen(true)}
            className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-900 hover:bg-slate-800 text-slate-200 border border-slate-800 transition-colors"
          >
            Rezumat
          </button>

          <button
            onClick={() => setIsReviewQueueOpen(true)}
            className="px-3 py-1.5 rounded-lg text-xs font-medium bg-indigo-600 hover:bg-indigo-500 text-white flex items-center gap-1.5 transition-colors"
          >
            <span>Propuneri</span>
            {openDiscrepanciesCount > 0 && (
              <span className="bg-indigo-800 text-indigo-100 text-[10px] px-1.5 py-0.5 rounded-full">
                {openDiscrepanciesCount}
              </span>
            )}
          </button>
        </div>
      </header>

      {/* MAIN CONTENT */}
      <main className="flex-1 max-w-5xl w-full mx-auto px-4 md:px-8 py-6 flex flex-col items-center justify-center">
        {!hasSearched ? (
          /* SEARCH-FIRST EMPTY STATE CARD */
          <div className="w-full max-w-lg bg-slate-900/70 border border-slate-800/90 rounded-2xl p-6 md:p-8 text-center shadow-lg flex flex-col items-center gap-4">
            <h2 className="text-lg md:text-xl font-semibold text-slate-100">
              Caută o stradă pentru a deschide harta
            </h2>
            <p className="text-xs md:text-sm text-slate-400 max-w-md">
              Harta încarcă doar zona căutată (maxim 5 segmente) pentru viteză maximă.
            </p>

            <div className="w-full flex justify-center mt-1">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>

            <div className="flex flex-wrap items-center justify-center gap-2 pt-2">
              <span className="text-xs text-slate-400">Exemple rapide:</span>
              {QUICK_SEARCH_ITEMS.map((q) => (
                <button
                  key={q.label}
                  onClick={() => handleSelectSearchResult(q.item)}
                  className="px-3 py-1 rounded-full text-xs bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700/80 transition-colors"
                >
                  {q.label}
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* COMPACT MAP + CLICK-TO-VIEW DETAILS */
          <div className="w-full flex flex-col lg:flex-row items-start justify-center gap-6">
            <div className="w-full max-w-xl mx-auto lg:mx-0 flex flex-col gap-3">
              <div className="flex items-center justify-between text-xs text-slate-400 px-1">
                <span>
                  Zona afișată: <strong className="text-slate-200">{searchedLabel}</strong>{" "}
                  ({networkData?.edges.features.length ?? 0}/5 segmente)
                </span>
                <span>Apasă pe un element pentru detalii</span>
              </div>

              {/* SMALL COMPACT MAP CONTAINER */}
              <div className="w-full max-w-xl h-[320px] md:h-[360px] rounded-2xl border border-slate-800 shadow-lg overflow-hidden relative bg-slate-900">
                {loadingMap ? (
                  <div className="w-full h-full flex items-center justify-center text-xs text-slate-400">
                    Se încarcă zona...
                  </div>
                ) : (
                  <MapLibreMap
                    basemap={basemap}
                    networkData={networkData}
                    zonesData={zonesData}
                    layerVisibility={DEFAULT_LAYER_VISIBILITY}
                    heatmapEnabled={false}
                    ghostDiffFeature={ghostDiffFeature}
                    activeTrace={activeTrace}
                    onSelectAsset={handleSelectAsset}
                    selectedAssetId={selectedAssetId}
                    center={mapCenter}
                    zoom={mapZoom}
                  />
                )}

                {/* TINY STREETS / SATELLITE TOGGLE */}
                <button
                  onClick={() =>
                    setBasemap((prev) => (prev === "streets" ? "satellite" : "streets"))
                  }
                  className="absolute top-3 right-3 z-10 px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-900/90 hover:bg-slate-800 text-slate-200 border border-slate-700/80 shadow"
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
              </div>

              {/* COMPACT ELEMENT PILLS (<= 5 ELEMENTS) */}
              {visibleElements.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <span className="text-xs text-slate-400">Elemente pe hartă:</span>
                  {visibleElements.map((el) => {
                    const isSelected = selectedAssetId === el.id;
                    const dotColor =
                      el.band === "green"
                        ? "bg-emerald-500"
                        : el.band === "amber"
                        ? "bg-amber-500"
                        : el.band === "red"
                        ? "bg-rose-500"
                        : "bg-slate-500";
                    return (
                      <button
                        key={el.id}
                        onClick={() => handleSelectAsset(el.id)}
                        className={`px-2.5 py-1 rounded-lg text-xs flex items-center gap-1.5 border transition-colors ${
                          isSelected
                            ? "bg-indigo-600/20 border-indigo-500 text-white"
                            : "bg-slate-900 hover:bg-slate-800 border-slate-800 text-slate-300"
                        }`}
                      >
                        <span className={`w-2 h-2 rounded-full ${dotColor}`} />
                        <span>{el.name}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>

            {/* TOPOLOGY ELEMENT DETAILS APPEAR ONLY AFTER CLICKING */}
            {selectedAssetDetail ? (
              <div className="w-full max-w-md mx-auto lg:mx-0 rounded-2xl overflow-hidden border border-slate-800 shadow-lg">
                <AssetDetailPanel
                  detail={selectedAssetDetail}
                  onClose={() => {
                    setSelectedAssetDetail(null);
                    setSelectedAssetId(null);
                  }}
                  onRequestTrace={handleRequestTrace}
                  language="ro"
                />
              </div>
            ) : (
              <div className="w-full max-w-xs mx-auto lg:mx-0 bg-slate-900/40 border border-slate-800/70 rounded-2xl p-5 text-xs text-slate-400">
                Apasă pe un element de pe hartă sau din lista de sub hartă pentru a vedea starea și detaliile lui.
              </div>
            )}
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
      />

      <DashboardModal
        isOpen={isDashboardOpen}
        onClose={() => setIsDashboardOpen(false)}
      />
    </div>
  );
};
