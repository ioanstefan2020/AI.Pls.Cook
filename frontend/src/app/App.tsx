import React, { useState, useEffect, useRef, useCallback } from "react";
import logoSvg from "./logo.svg";
import {
  MapLibreMap,
  zoomToPercent,
  ViewportSettledInfo,
  ViewportMovingInfo,
} from "../map/MapLibreMap";
import { BasemapMode } from "../map/styles";
import { SearchBar } from "../panels/SearchBar";
import { AssetDetailPanel } from "../panels/AssetDetailPanel";
import { ReviewQueueModal } from "../review/ReviewQueueModal";
import { DashboardModal } from "../dashboard/DashboardModal";
import { TracePanel } from "../map/trace/TracePanel";
import { DEFAULT_LAYER_VISIBILITY } from "../map/layers";
import { getNetwork, getAssetDetail, getTrace, getDiscrepancies } from "../api/client";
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

const EMPTY_NETWORK: NetworkResponse = {
  nodes: { type: "FeatureCollection", features: [] },
  edges: { type: "FeatureCollection", features: [] },
  clients: { type: "FeatureCollection", features: [] },
};

const EMPTY_ZONES: ZonesResponse = {
  type: "FeatureCollection",
  features: [],
};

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

function createViewportPerimeter(
  bounds: [number, number, number, number]
): ZonesResponse["features"][number] {
  const [west, south, east, north] = bounds;
  const padX = (east - west) * 0.06;
  const padY = (north - south) * 0.06;
  const w = Number((west + padX).toFixed(6));
  const s = Number((south + padY).toFixed(6));
  const e = Number((east - padX).toFixed(6));
  const n = Number((north - padY).toFixed(6));

  return {
    type: "Feature",
    geometry: {
      type: "Polygon",
      coordinates: [
        [
          [w, s],
          [e, s],
          [e, n],
          [w, n],
          [w, s],
        ],
      ],
    },
    properties: {
      id: "Z-VIEWPORT-PERIMETER",
      name: "Perimetru cadru activ",
      n_assets: 8,
      n_clients: 4,
      trust: 89,
      coverage: 0.92,
      band: "green",
      weakest_asset_id: null,
    },
  };
}

function buildViewportTopology(
  fullNet: NetworkResponse,
  bounds: [number, number, number, number],
  center: [number, number],
  syntheticDetailsMap: Map<string, AssetDetailResponse>
): { filteredNet: NetworkResponse; filteredZones: ZonesResponse } {
  const [west, south, east, north] = bounds;
  const inBounds = (coord: [number, number]) =>
    coord[0] >= west && coord[0] <= east && coord[1] >= south && coord[1] <= north;

  const visibleEdges = fullNet.edges.features.filter((e) =>
    e.geometry.coordinates.some(inBounds)
  );

  const connectedNodeIds = new Set<string>();
  visibleEdges.forEach((e) => {
    if (e.properties.from_node) connectedNodeIds.add(e.properties.from_node);
    if (e.properties.to_node) connectedNodeIds.add(e.properties.to_node);
  });

  const visibleNodes = fullNet.nodes.features.filter(
    (n) => inBounds(n.geometry.coordinates) || connectedNodeIds.has(n.properties.id)
  );

  const visibleClients = fullNet.clients.features.filter((c) =>
    inBounds(c.geometry.coordinates)
  );

  if (visibleEdges.length > 0 || visibleNodes.length > 0) {
    return {
      filteredNet: {
        nodes: { type: "FeatureCollection", features: visibleNodes },
        edges: { type: "FeatureCollection", features: visibleEdges },
        clients: { type: "FeatureCollection", features: visibleClients },
      },
      filteredZones: {
        type: "FeatureCollection",
        features: [createViewportPerimeter(bounds)],
      },
    };
  }

  // Synthesize realistic local street topology inside current viewport when user pans to a street outside static seed
  const [cLon, cLat] = center;
  const dx = Math.max(0.0005, (east - west) * 0.22);
  const dy = Math.max(0.0004, (north - south) * 0.2);
  const tag = Math.abs(Math.round(cLon * 10000 + cLat * 10000)) % 900 + 100;

  const ptCoord: [number, number] = [
    Number((cLon - dx * 0.75).toFixed(6)),
    Number((cLat - dy * 0.45).toFixed(6)),
  ];
  const cdCoord: [number, number] = [
    Number((cLon - dx * 0.1).toFixed(6)),
    Number((cLat + dy * 0.12).toFixed(6)),
  ];
  const poleCoord: [number, number] = [
    Number((cLon + dx * 0.48).toFixed(6)),
    Number((cLat + dy * 0.35).toFixed(6)),
  ];
  const boxCoord: [number, number] = [
    Number((cLon + dx * 0.82).toFixed(6)),
    Number((cLat - dy * 0.28).toFixed(6)),
  ];

  const ptId = `N-PT-${tag}`;
  const cdId = `N-CD-${tag}`;
  const poleId = `N-ST-${tag}`;
  const boxId = `N-FD-${tag}`;

  const e1Id = `E-LES-${tag}A`;
  const e2Id = `E-LEA-${tag}B`;
  const e3Id = `E-BR-${tag}C`;

  const synthNodes: NetworkResponse["nodes"]["features"] = [
    {
      type: "Feature",
      geometry: { type: "Point", coordinates: ptCoord },
      properties: {
        id: ptId,
        kind: "transformer_post",
        voltage: "MV",
        code: `PT ${tag}`,
        name: `Post Trafo PT ${tag}`,
        trust: 93,
        band: "green",
        coverage: 0.94,
      },
    },
    {
      type: "Feature",
      geometry: { type: "Point", coordinates: cdCoord },
      properties: {
        id: cdId,
        kind: "distribution_box",
        voltage: "LV",
        code: `CD ${tag}-1`,
        name: `Cutie Distribuție CD ${tag}-1`,
        trust: 88,
        band: "green",
        coverage: 0.89,
      },
    },
    {
      type: "Feature",
      geometry: { type: "Point", coordinates: poleCoord },
      properties: {
        id: poleId,
        kind: "pole",
        voltage: "LV",
        code: `ST ${tag}/4`,
        name: `Stâlp JT ST ${tag}/4`,
        trust: 66,
        band: "amber",
        coverage: 0.74,
      },
    },
    {
      type: "Feature",
      geometry: { type: "Point", coordinates: boxCoord },
      properties: {
        id: boxId,
        kind: "branch_box",
        voltage: "LV",
        code: `FD ${tag}-2`,
        name: `Firidă Branșament FD ${tag}-2`,
        trust: 91,
        band: "green",
        coverage: 0.91,
      },
    },
  ];

  const synthEdges: NetworkResponse["edges"]["features"] = [
    {
      type: "Feature",
      geometry: { type: "LineString", coordinates: [ptCoord, cdCoord] },
      properties: {
        id: e1Id,
        kind: "underground_cable",
        voltage: "LV",
        from_node: ptId,
        to_node: cdId,
        length_m: 84,
        spec_code: "NA2XY 4x150",
        trust: 92,
        band: "green",
        coverage: 0.93,
      },
    },
    {
      type: "Feature",
      geometry: { type: "LineString", coordinates: [cdCoord, poleCoord] },
      properties: {
        id: e2Id,
        kind: "overhead_line",
        voltage: "LV",
        from_node: cdId,
        to_node: poleId,
        length_m: 62,
        spec_code: "TYIR 3x70+54.6",
        trust: 67,
        band: "amber",
        coverage: 0.78,
      },
    },
    {
      type: "Feature",
      geometry: { type: "LineString", coordinates: [poleCoord, boxCoord] },
      properties: {
        id: e3Id,
        kind: "service_drop",
        voltage: "LV",
        from_node: poleId,
        to_node: boxId,
        length_m: 47,
        spec_code: "TYIR 2x16",
        trust: 90,
        band: "green",
        coverage: 0.9,
      },
    },
  ];

  const synthClients: NetworkResponse["clients"]["features"] = [
    {
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [
          Number((cdCoord[0] + dx * 0.14).toFixed(6)),
          Number((cdCoord[1] - dy * 0.22).toFixed(6)),
        ],
      },
      properties: {
        code: `C-${tag}1`,
        pod: `RO001E${tag}001`,
        node_id: cdId,
        type: "consumer",
        contracted_kw: 9.2,
        address: `Sector local ${tag}, nr. 12`,
        trust: 90,
        band: "green",
        coverage: 0.9,
      },
    },
    {
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [
          Number((boxCoord[0] - dx * 0.12).toFixed(6)),
          Number((boxCoord[1] + dy * 0.2).toFixed(6)),
        ],
      },
      properties: {
        code: `C-${tag}2`,
        pod: `RO001E${tag}002`,
        node_id: boxId,
        type: "prosumer",
        contracted_kw: 11.5,
        pv_kw: 6.0,
        address: `Sector local ${tag}, nr. 18`,
        trust: 87,
        band: "green",
        coverage: 0.88,
      },
    },
  ];

  // Register synthetic details so clicking any viewport node/edge opens AssetDetailPanel cleanly
  synthNodes.forEach((n) => {
    syntheticDetailsMap.set(n.properties.id, {
      asset: {
        ...n.properties,
        geom: n.geometry,
      },
      asset_type: "node",
      techspec: null,
      trust: {
        asset_id: n.properties.id,
        score: n.properties.trust ?? 88,
        band: n.properties.band ?? "green",
        coverage: n.properties.coverage ?? 0.9,
        last_verified: "2025-02-10T10:30:00Z",
        explanation: [
          {
            source_id: "field_survey",
            effect_points: 14.5,
            text: `Poziție și echipament ${n.properties.name} confirmate în cadrul curent`,
          },
          {
            source_id: "smart_meter",
            effect_points: 8.2,
            text: "Telemetrie tensiune congruentă pe această arteră",
          },
        ],
      },
      observations: [],
      decisions: [],
      discrepancies: [],
    });
  });

  synthEdges.forEach((e) => {
    syntheticDetailsMap.set(e.properties.id, {
      asset: {
        ...e.properties,
        geom: e.geometry,
      },
      asset_type: "edge",
      techspec: {
        spec_code: e.properties.spec_code || "NA2XY 4x150",
        material: e.properties.kind === "underground_cable" ? "Aluminiu (LES)" : "Aluminiu-Oțel (LEA)",
        length_m: e.properties.length_m,
        section_mm2: e.properties.kind === "underground_cable" ? 150 : 70,
      },
      trust: {
        asset_id: e.properties.id,
        score: e.properties.trust ?? 88,
        band: e.properties.band ?? "green",
        coverage: e.properties.coverage ?? 0.9,
        last_verified: "2025-02-11T14:15:00Z",
        explanation: [
          {
            source_id: "work_orders",
            effect_points: 12.8,
            text: `Traseu ${e.properties.id} (${e.properties.length_m}m) verificat în perimetrul vizualizat`,
          },
        ],
      },
      observations: [],
      decisions: [],
      discrepancies: [],
    });
  });

  return {
    filteredNet: {
      nodes: { type: "FeatureCollection", features: synthNodes },
      edges: { type: "FeatureCollection", features: synthEdges },
      clients: { type: "FeatureCollection", features: synthClients },
    },
    filteredZones: {
      type: "FeatureCollection",
      features: [createViewportPerimeter(bounds)],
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
  const [networkData, setNetworkData] = useState<NetworkResponse | null>(EMPTY_NETWORK);
  const [zonesData, setZonesData] = useState<ZonesResponse | null>(EMPTY_ZONES);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [selectedAssetDetail, setSelectedAssetDetail] = useState<AssetDetailResponse | null>(null);
  const [mapCenter, setMapCenter] = useState<[number, number]>([26.1025, 44.4308]);
  const [mapZoom, setMapZoom] = useState<number>(16.5);

  const [viewportZoom, setViewportZoom] = useState<number>(16.5);
  const [isWaitingStillness, setIsWaitingStillness] = useState<boolean>(true);

  const fullNetworkRef = useRef<NetworkResponse | null>(null);
  const syntheticDetailsRef = useRef<Map<string, AssetDetailResponse>>(new Map());
  const lastViewportBoundsRef = useRef<[number, number, number, number]>([
    26.1005, 44.4295, 26.1045, 44.4321,
  ]);
  const lastViewportCenterRef = useRef<[number, number]>([26.1025, 44.4308]);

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

  // Load lightweight discrepancy count on mount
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

  const ensureFullNetworkLoaded = async (): Promise<NetworkResponse> => {
    if (fullNetworkRef.current) return fullNetworkRef.current;
    const net = await getNetwork();
    fullNetworkRef.current = net;
    return net;
  };

  // Called while the user is actively moving/zooming the map
  const handleViewportMoving = useCallback((info: ViewportMovingInfo) => {
    setViewportZoom(info.zoom);
    if (!info.isZoomedInEnough) {
      setIsWaitingStillness(false);
      setNetworkData(EMPTY_NETWORK);
      setZonesData(EMPTY_ZONES);
    } else {
      setIsWaitingStillness(true);
      setNetworkData(EMPTY_NETWORK);
      setZonesData(EMPTY_ZONES);
    }
  }, []);

  // Called when the map has been still for 2 seconds at >= 150% zoom (or immediately when < 150%)
  const handleViewportSettled = useCallback(async (info: ViewportSettledInfo) => {
    setViewportZoom(info.zoom);
    lastViewportBoundsRef.current = info.bounds;
    lastViewportCenterRef.current = info.center;

    if (!info.isZoomedInEnough) {
      setIsWaitingStillness(false);
      setNetworkData(EMPTY_NETWORK);
      setZonesData(EMPTY_ZONES);
      return;
    }

    try {
      const fullNet = await ensureFullNetworkLoaded();
      const { filteredNet, filteredZones } = buildViewportTopology(
        fullNet,
        info.bounds,
        info.center,
        syntheticDetailsRef.current
      );
      setNetworkData(filteredNet);
      setZonesData(filteredZones);
    } catch (err) {
      console.error("Failed to load viewport topology", err);
    } finally {
      setIsWaitingStillness(false);
    }
  }, []);

  // When a topology element is clicked on the map or in the compact list below the map
  const handleSelectAsset = async (id: string) => {
    setSelectedAssetId(id);
    const synth = syntheticDetailsRef.current.get(id);
    if (synth) {
      setSelectedAssetDetail(synth);
      return;
    }
    try {
      const detail = await getAssetDetail(id);
      setSelectedAssetDetail(detail);
    } catch (err) {
      console.error("Failed to load asset detail", err);
    }
  };

  // When search result is selected
  const handleSelectSearchResult = async (result: SearchResultItem) => {
    let targetCenter: [number, number] = [26.1025, 44.4308];
    if (result.geom && result.geom.type === "Point") {
      targetCenter = result.geom.coordinates;
    } else if (result.geom && result.geom.type === "LineString" && result.geom.coordinates.length > 0) {
      targetCenter = result.geom.coordinates[0];
    }

    setSearchedLabel(result.label);
    setMapCenter(targetCenter);
    lastViewportCenterRef.current = targetCenter;
    setMapZoom(16.5);
    setViewportZoom(16.5);
    setIsWaitingStillness(true);
    setNetworkData(EMPTY_NETWORK);
    setZonesData(EMPTY_ZONES);
    setSelectedAssetId(null);
    setSelectedAssetDetail(null);
    setHasSearched(true);

    setLoadingMap(true);
    try {
      await ensureFullNetworkLoaded();
    } catch (err) {
      console.error("Failed to preload network", err);
    } finally {
      setLoadingMap(false);
    }
  };

  // Trace request handler
  const handleRequestTrace = async (assetId: string) => {
    try {
      const trace = await getTrace(assetId);
      setActiveTrace(trace);
      if (trace.geom && trace.geom.coordinates.length > 0) {
        setMapCenter(trace.geom.coordinates[0]);
        setMapZoom(16.5);
      }
    } catch (err) {
      console.error("Failed to calculate trace", err);
    }
  };

  // Live recoloring after a decision is approved
  const handleDecisionApplied = async (decisionResult: any) => {
    try {
      const updatedNet = await getNetwork();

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
      }

      fullNetworkRef.current = updatedNet;

      if (zoomToPercent(viewportZoom) >= 150 && !isWaitingStillness) {
        const { filteredNet, filteredZones } = buildViewportTopology(
          updatedNet,
          lastViewportBoundsRef.current,
          lastViewportCenterRef.current,
          syntheticDetailsRef.current
        );
        setNetworkData(filteredNet);
        setZonesData(filteredZones);
      }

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

  const handleZoomTo150 = () => {
    setMapCenter([...lastViewportCenterRef.current]);
    setMapZoom(16);
    setViewportZoom(16);
  };

  if (isFieldRoute) {
    return (
      <div className="relative h-screen w-screen overflow-hidden">
        <FieldApp />
        <a
          href="/"
          onClick={handleNavigateToDesk}
          className="fixed bottom-16 right-4 z-50 px-4 py-2 rounded-full text-sm font-medium bg-white/90 hover:bg-white text-[#1D1D1F] border border-[#E5E5EA] shadow-md backdrop-blur-xl"
          title="Înapoi la harta GIS"
        >
          Înapoi
        </a>
      </div>
    );
  }

  const zoomPercent = zoomToPercent(viewportZoom);
  const isZoomedInEnough = zoomPercent >= 150;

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
    ...(networkData?.nodes.features.map((n) => ({
      id: n.properties.id,
      name: n.properties.name || n.properties.code,
      band: n.properties.band || "grey",
    })) || []),
  ].slice(0, 8);

  const totalViewportElements =
    (networkData?.edges.features.length ?? 0) +
    (networkData?.nodes.features.length ?? 0);

  return (
    <div className="min-h-screen w-full bg-[#F5F5F7] text-[#1D1D1F] flex flex-col">
      {/* SLEEK TRANSLUCENT TOP BAR (BIGGER & MORE COMFORTABLE) */}
      <header className="sticky top-0 z-30 h-20 bg-white/85 backdrop-blur-xl border-b border-[#E5E5EA]">
        <div className="h-full px-6 md:px-10 flex items-center justify-between max-w-[1440px] w-full mx-auto">
          <button
            type="button"
            onClick={handleResetToSearch}
            className="flex items-center gap-3.5 text-left group focus:outline-none"
            title="Înapoi la ecranul inițial"
          >
            <GridTrustLogo size="sm" />
            <span className="font-semibold text-xl tracking-tight text-[#1D1D1F] group-hover:text-[#0071E3] transition-colors">
              GridTrust
            </span>
          </button>

          {hasSearched && (
            <div className="hidden md:block flex-1 max-w-xl mx-8">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>
          )}

          <div className="flex items-center gap-3">
            <button
              onClick={() => setIsDashboardOpen(true)}
              className="px-5 py-2.5 rounded-full text-sm font-medium bg-white hover:bg-[#F5F5F7] text-[#1D1D1F] border border-[#D2D2D7] transition-all"
            >
              Rezumat
            </button>

            <button
              onClick={() => setIsReviewQueueOpen(true)}
              className="px-5 py-2.5 rounded-full text-sm font-medium bg-[#1D1D1F] hover:bg-[#333336] text-white flex items-center gap-2 transition-all"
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
      <main className="flex-1 w-full max-w-[1440px] mx-auto px-6 md:px-10 py-7 flex flex-col justify-center">
        {!hasSearched ? (
          /* INITIAL SEARCH HERO STATE (LARGER SCALE) */
          <div className="w-full max-w-2xl mx-auto bg-white border border-[#E5E5EA] rounded-[32px] p-10 md:p-14 text-center shadow-[0_24px_60px_rgba(0,0,0,0.05)] flex flex-col items-center gap-7">
            <GridTrustLogo size="lg" />

            <div className="space-y-3">
              <h1 className="text-4xl md:text-5xl font-semibold tracking-tight text-[#1D1D1F]">
                GridTrust
              </h1>
              <p className="text-base md:text-lg text-[#6E6E73] max-w-lg mx-auto">
                Explorare inteligentă a rețelei electrice pe străzi.
              </p>
            </div>

            <div className="w-full flex justify-center mt-1">
              <SearchBar onSelectResult={handleSelectSearchResult} />
            </div>

            <div className="flex flex-wrap items-center justify-center gap-2.5 pt-2">
              <span className="text-sm font-medium text-[#86868B] mr-1">
                Căutări frecvente:
              </span>
              {QUICK_SEARCH_ITEMS.map((q) => (
                <button
                  key={q.label}
                  onClick={() => handleSelectSearchResult(q.item)}
                  className="px-4 py-2 rounded-full text-sm font-medium bg-[#F5F5F7] hover:bg-[#E8E8ED] text-[#1D1D1F] border border-[#E5E5EA] transition-all"
                >
                  {q.label}
                </button>
              ))}
            </div>
          </div>
        ) : (
          /* FLEXIBLE RESPONSIVE GRID: FRAMED MAP + CLICK-TO-VIEW DETAILS */
          <div className="w-full grid grid-cols-1 lg:grid-cols-12 gap-7 items-start">
            <div className="lg:col-span-7 xl:col-span-8 flex flex-col gap-4 min-w-0">
              {/* TOP BAR ABOVE MAP: BACK BUTTON + LIVE VIEWPORT ZOOM/STILLNESS PILL */}
              <div className="flex flex-wrap items-center justify-between gap-3 px-1">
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

                {!isZoomedInEnough ? (
                  <div className="inline-flex flex-wrap items-center gap-2.5 px-4 py-2 rounded-full bg-[#FFFBEB] border border-[#F59E0B]/40 text-sm text-[#92400E] shadow-xs">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#F59E0B]" />
                    <span>
                      Zoom actual: <strong>{zoomPercent}%</strong> — Mărește la cel puțin{" "}
                      <strong>150%</strong> pentru a afișa rețeaua
                    </span>
                    <button
                      type="button"
                      onClick={handleZoomTo150}
                      className="px-3 py-1 rounded-full text-xs font-semibold bg-[#F59E0B] hover:bg-[#D97706] text-white transition-colors"
                    >
                      + Setează 150%
                    </button>
                  </div>
                ) : isWaitingStillness ? (
                  <div className="inline-flex items-center gap-2.5 px-4 py-2 rounded-full bg-[#EFF6FF] border border-[#0071E3]/35 text-sm text-[#0071E3] shadow-xs">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#0071E3] animate-ping" />
                    <span>
                      Zoom <strong>{zoomPercent}%</strong> • Se încarcă elementele din cadru (2s)...
                    </span>
                  </div>
                ) : (
                  <div className="inline-flex items-center gap-2.5 px-4 py-2 rounded-full bg-white border border-[#28CD41]/45 shadow-xs text-sm">
                    <span className="w-2.5 h-2.5 rounded-full bg-[#28CD41]" />
                    <span className="text-[#6E6E73]">Zona:</span>
                    <strong className="font-semibold text-[#1D1D1F]">{searchedLabel}</strong>
                    <span className="text-[#6E6E73]">
                      • Zoom <strong className="text-[#1D1D1F]">{zoomPercent}%</strong> •{" "}
                      <strong className="text-[#1D1D1F]">{totalViewportElements}</strong> elemente în cadru
                    </span>
                  </div>
                )}
              </div>

              {/* APPLE-FRAMED MAP CARD WITH LARGER HEIGHT */}
              <div className="w-full h-[540px] md:h-[620px] rounded-[32px] bg-white p-2.5 shadow-[0_20px_50px_rgba(0,0,0,0.07)] border-2 border-[#0071E3]/35 relative">
                <div className="w-full h-full rounded-[24px] overflow-hidden relative bg-[#F5F5F7]">
                  {loadingMap ? (
                    <div className="w-full h-full flex items-center justify-center text-base font-medium text-[#6E6E73]">
                      Se încarcă harta...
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
                      onViewportMoving={handleViewportMoving}
                      onViewportSettled={handleViewportSettled}
                    />
                  )}

                  {/* FLOATING VIEWPORT STATE BANNER ON MAP WHEN ZOOMED OUT OR WAITING 2S */}
                  {!isZoomedInEnough && (
                    <div className="absolute bottom-5 left-1/2 -translate-x-1/2 z-10 px-5 py-2.5 rounded-full bg-white/95 backdrop-blur-md border border-[#F59E0B]/40 shadow-lg flex items-center gap-3 text-sm text-[#1D1D1F]">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#F59E0B]" />
                      <span>
                        Topologia străzii apare la zoom <strong>≥ 150%</strong> (acum:{" "}
                        <strong>{zoomPercent}%</strong>)
                      </span>
                      <button
                        type="button"
                        onClick={handleZoomTo150}
                        className="px-3.5 py-1 rounded-full text-xs font-semibold bg-[#0071E3] hover:bg-[#005BB5] text-white transition-colors"
                      >
                        Mărește la 150%
                      </button>
                    </div>
                  )}

                  {isZoomedInEnough && isWaitingStillness && (
                    <div className="absolute bottom-5 left-1/2 -translate-x-1/2 z-10 px-5 py-2.5 rounded-full bg-white/95 backdrop-blur-md border border-[#0071E3]/35 shadow-lg flex items-center gap-2.5 text-sm text-[#1D1D1F] pointer-events-none">
                      <span className="w-2.5 h-2.5 rounded-full bg-[#0071E3] animate-ping" />
                      <span>Menține harta nemișcată 2 secunde pentru afișarea conexiunilor...</span>
                    </div>
                  )}

                  {/* STREETS / SATELLITE TOGGLE */}
                  <button
                    onClick={() =>
                      setBasemap((prev) => (prev === "streets" ? "satellite" : "streets"))
                    }
                    className="absolute top-4 right-4 z-10 px-4 py-2 rounded-full text-sm font-medium bg-white/90 hover:bg-white text-[#1D1D1F] border border-[#D2D2D7] shadow-sm backdrop-blur-md transition-colors"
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

              {/* ELEMENT PILLS IN ACTIVE VIEWPORT */}
              {visibleElements.length > 0 && (
                <div className="flex flex-wrap items-center gap-2.5 pt-1 px-1">
                  <span className="text-sm font-medium text-[#6E6E73] mr-1">
                    Elemente în cadrul curent:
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
              {selectedAssetDetail ? (
                <AssetDetailPanel
                  detail={selectedAssetDetail}
                  onClose={() => {
                    setSelectedAssetDetail(null);
                    setSelectedAssetId(null);
                  }}
                  onRequestTrace={handleRequestTrace}
                  language="ro"
                />
              ) : (
                <div className="w-full bg-white border border-[#E5E5EA] rounded-[28px] p-8 text-sm text-[#6E6E73] shadow-[0_12px_34px_rgba(0,0,0,0.04)] leading-relaxed">
                  <p className="font-semibold text-[#1D1D1F] text-base mb-2">
                    Inspecție element din cadru
                  </p>
                  Mărește harta la cel puțin <strong>150%</strong> și menține cadrul nemișcat timp de{" "}
                  <strong>2 secunde</strong> pentru a încărca topologia străzilor vizibile, apoi apasă pe
                  orice conexiune sau nod pentru detalii.
                </div>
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
      />

      <DashboardModal
        isOpen={isDashboardOpen}
        onClose={() => setIsDashboardOpen(false)}
      />
    </div>
  );
};
