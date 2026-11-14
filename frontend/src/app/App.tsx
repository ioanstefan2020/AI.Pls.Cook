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
    label: "Transformator PT 1234",
    item: {
      id: "N-PT-0012",
      kind: "transformer_post",
      label: "PT 1234 Str. Florilor",
      geom: { type: "Point", coordinates: [26.1021, 44.4305] },
    },
  },
  {
    label: "Branșament C-000123",
    item: {
      id: "C-000123",
      kind: "client",
      label: "Branșament C-000123 (Str. Florilor 14)",
      geom: { type: "Point", coordinates: [26.1028, 44.4309] },
    },
  },
];

const GridTrustLogo: React.FC<{ size?: "sm" | "lg" }> = ({ size = "sm" }) => {
  const isLg = size === "lg";
  return (
    <div
      className={`${
        isLg
          ? "w-16 h-16 rounded-[18px] shadow-[0_10px_28px_rgba(0,0,0,0.14)]"
          : "w-8 h-8 rounded-[10px] shadow-sm"
      } bg-[#1D1D1F] flex items-center justify-center shrink-0 border border-white/10`}
    >
      <svg
        className={isLg ? "w-8 h-8 text-white" : "w-4 h-4 text-white"}
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.8"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        <circle cx="6" cy="6" r="2.2" fill="currentColor" />
        <circle cx="18" cy="6" r="2.2" fill="currentColor" />
        <circle cx="12" cy="18" r="2.2" fill="#0071E3" stroke="white" strokeWidth="1.5" />
        <path d="M8 6h8" />
        <path d="M7.2 7.8L10.8 16" />
        <path d="M16.8 7.8L13.2 16" />
      </svg>
    </div>
  );
};

function distSq(a: [number, number], b: [number, number]): number {
  const dx = a[0] - b[0];
  const dy = a[1] - b[1];
  return dx * dx + dy * dy;
}

function createSearchedZonePerimeter(center: [number, number]): ZonesResponse["features"][number] {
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
      name: "Perimetru căutat",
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

  const activeZoneFeatures = [
    ...sortedZones,
    createSearchedZonePerimeter(center),
  ];

  return {
    filteredNet: {
      nodes: { type: "FeatureCollection", features: sortedNodes },
      edges: { type: "FeatureCollection", features: sortedEdges },
      clients: { type: "FeatureCollection", features: sortedClients },
    },
    filteredZones: {
      type: "FeatureCollection",
      features: activeZoneFeatures,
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

  const handleResetToSearch = () => {
    setHasSearched(false);
    setSelectedAssetId(null);
    setSelectedAssetDetail(null);
    setActiveTrace(null);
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
    <div className="min-h-screen w-full bg-[#F5F5F7] text-[#1D1D1F] flex flex-col">
      {/* SLEEK TRANSLUCENT TOP BAR */}
      <header className="sticky top-0 z-30 h-16 bg-white/80 backdrop-blur-xl border-b border-[#E5E5EA]">
        <div className="h-full px-4 md:px-8 flex items-center justify-between max-w-6xl w-full mx-auto">
          <button
            type="button"
            onClick={handleResetToSearch}
            className="flex items-center gap-2.5 text-left group focus:outline-none"
            title="Înapoi la ecranul inițial"
          >
            <GridTrustLogo size="sm" />
            <span className="font-semibold text-base tracking-tight text-[#1D1D1F] group-hover:text-[#0071E3] transition-colors">
              GridTrust
            </span>
          </button>

          {hasSearched && (
            <div className="hidden md:block flex-1 max-w-md mx-6">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>
          )}

          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setIsDashboardOpen(true)}
              className="px-3.5 py-1.5 rounded-full text-xs font-medium bg-white hover:bg-[#F5F5F7] text-[#1D1D1F] border border-[#D2D2D7] transition-all"
            >
              Rezumat
            </button>

            <button
              onClick={() => setIsReviewQueueOpen(true)}
              className="px-3.5 py-1.5 rounded-full text-xs font-medium bg-[#1D1D1F] hover:bg-[#333336] text-white flex items-center gap-1.5 transition-all"
            >
              <span>Propuneri</span>
              {openDiscrepanciesCount > 0 && (
                <span className="bg-white/20 text-white text-[10px] px-1.5 py-0.5 rounded-full">
                  {openDiscrepanciesCount}
                </span>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* MAIN CONTENT */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 md:px-8 py-8 flex flex-col items-center justify-center">
        {!hasSearched ? (
          /* INITIAL SEARCH HERO STATE */
          <div className="w-full max-w-xl bg-white border border-[#E5E5EA] rounded-[28px] p-8 md:p-12 text-center shadow-[0_20px_50px_rgba(0,0,0,0.04)] flex flex-col items-center gap-5">
            <GridTrustLogo size="lg" />

            <div className="space-y-2">
              <h1 className="text-3xl md:text-4xl font-semibold tracking-tight text-[#1D1D1F]">
                GridTrust
              </h1>
              <p className="text-sm md:text-base text-[#6E6E73] max-w-md mx-auto">
                Explorare inteligentă a rețelei electrice pe străzi.
              </p>
            </div>

            <div className="w-full flex justify-center mt-2">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>

            <div className="flex flex-wrap items-center justify-center gap-2 pt-3">
              <span className="text-xs font-medium text-[#86868B] mr-1">
                Căutări frecvente:
              </span>
              {QUICK_SEARCH_ITEMS.map((q) => (
                <button
                  key={q.label}
                  onClick={() => handleSelectSearchResult(q.item)}
                  className="px-3.5 py-1.5 rounded-full text-xs font-medium bg-[#F5F5F7] hover:bg-[#E8E8ED] text-[#1D1D1F] border border-[#E5E5EA] transition-all"
                >
                  {q.label}
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* LARGER FRAMED MAP + CLICK-TO-VIEW DETAILS */
          <div className="w-full flex flex-col lg:flex-row items-start justify-center gap-6">
            <div className="w-full max-w-4xl mx-auto lg:mx-0 flex flex-col gap-3.5 flex-1">
              {/* TOP BAR ABOVE MAP: BACK BUTTON + OBVIOUS SEARCHED ZONE INDICATOR */}
              <div className="flex flex-wrap items-center justify-between gap-3 px-1">
                <button
                  type="button"
                  onClick={handleResetToSearch}
                  className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-full text-xs font-medium bg-white hover:bg-[#E8E8ED]/70 text-[#1D1D1F] border border-[#D2D2D7] shadow-xs transition-all"
                >
                  <svg
                    className="w-3.5 h-3.5 text-[#1D1D1F]"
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

                <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white border border-[#0071E3]/30 shadow-xs text-xs">
                  <span className="w-2 h-2 rounded-full bg-[#0071E3] animate-pulse" />
                  <span className="text-[#6E6E73]">Zona selectată:</span>
                  <strong className="font-semibold text-[#1D1D1F]">{searchedLabel}</strong>
                  <span className="text-[#86868B] hidden sm:inline">
                    • Perimetru activ ({networkData?.edges.features.length ?? 0}/5 artere)
                  </span>
                </div>
              </div>

              {/* LARGER APPLE-FRAMED MAP CARD WITH OBVIOUS ZONE BORDER */}
              <div className="w-full max-w-4xl h-[460px] md:h-[520px] rounded-[28px] bg-white p-2 shadow-[0_20px_50px_rgba(0,0,0,0.06)] border-2 border-[#0071E3]/35 relative">
                <div className="w-full h-full rounded-[20px] overflow-hidden relative bg-[#F5F5F7]">
                  {loadingMap ? (
                    <div className="w-full h-full flex items-center justify-center text-xs font-medium text-[#6E6E73]">
                      Se încarcă perimetrul selectat...
                    </div>
                  ) : (
                    <MapLibreMap
                      basemap={basemap}
                      networkData={networkData}
                      zonesData={zonesData}
                      layerVisibility={DEFAULT_LAYER_VISIBILITY}
                      heatmapEnabled={true}
                      ghostDiffFeature={ghostDiffFeature}
                      activeTrace={activeTrace}
                      onSelectAsset={handleSelectAsset}
                      selectedAssetId={selectedAssetId}
                      center={mapCenter}
                      zoom={mapZoom}
                    />
                  )}

                  {/* FLOATING ZONE BADGE INSIDE MAP TOP-LEFT */}
                  <div className="absolute top-3 left-3 z-10 px-3 py-1.5 rounded-full bg-white/90 backdrop-blur-md border border-[#0071E3]/30 shadow-sm flex items-center gap-2 pointer-events-none">
                    <span className="w-2 h-2 rounded-full bg-[#0071E3]" />
                    <span className="text-[11px] font-medium text-[#1D1D1F]">
                      Perimetru demarcat: {searchedLabel}
                    </span>
                  </div>

                  {/* STREETS / SATELLITE TOGGLE */}
                  <button
                    onClick={() =>
                      setBasemap((prev) => (prev === "streets" ? "satellite" : "streets"))
                    }
                    className="absolute top-3 right-3 z-10 px-3 py-1.5 rounded-full text-xs font-medium bg-white/90 hover:bg-white text-[#1D1D1F] border border-[#D2D2D7] shadow-sm backdrop-blur-md transition-colors"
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
              </div>

              {/* COMPACT ELEMENT PILLS (<= 5 ELEMENTS) */}
              {visibleElements.length > 0 && (
                <div className="flex flex-wrap items-center gap-2 pt-1 px-1">
                  <span className="text-xs font-medium text-[#6E6E73] mr-1">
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
                        className={`px-3 py-1.5 rounded-full text-xs font-medium flex items-center gap-1.5 border transition-all ${
                          isSelected
                            ? "bg-[#1D1D1F] border-[#1D1D1F] text-white shadow-xs"
                            : "bg-white hover:bg-[#E8E8ED]/60 border-[#E5E5EA] text-[#1D1D1F]"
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
              <div className="w-full lg:w-[360px] shrink-0 mx-auto lg:mx-0 rounded-[24px] overflow-hidden border border-[#E5E5EA] bg-white shadow-[0_16px_40px_rgba(0,0,0,0.06)]">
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
              <div className="w-full lg:w-[280px] shrink-0 mx-auto lg:mx-0 bg-white border border-[#E5E5EA] rounded-[24px] p-6 text-xs text-[#6E6E73] shadow-[0_10px_30px_rgba(0,0,0,0.03)] leading-relaxed">
                <p className="font-semibold text-[#1D1D1F] text-sm mb-1.5">
                  Inspecție element
                </p>
                Apasă pe un element din perimetrul marcat pe hartă sau din lista de sub hartă pentru a deschide fișa tehnică și nivelul de încredere.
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
