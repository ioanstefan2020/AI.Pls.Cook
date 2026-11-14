import React, { useState, useEffect } from "react";
import { MapLibreMap } from "../map/MapLibreMap";
import { BasemapMode } from "../map/styles";
import { getNetwork, getZones, getAssetDetail, searchAssets } from "../api/client";
import type {
  NetworkResponse,
  ZonesResponse,
  AssetDetailResponse,
  SearchResultItem,
} from "../api/types";

export const App: React.FC = () => {
  const [basemap, setBasemap] = useState<BasemapMode>("streets");
  const [networkData, setNetworkData] = useState<NetworkResponse | null>(null);
  const [zonesData, setZonesData] = useState<ZonesResponse | null>(null);
  const [selectedAssetId, setSelectedAssetId] = useState<string | null>(null);
  const [selectedAssetDetail, setSelectedAssetDetail] = useState<AssetDetailResponse | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<SearchResultItem[]>([]);
  const [loading, setLoading] = useState(true);

  // Load initial network and zones
  useEffect(() => {
    async function loadData() {
      try {
        const [net, z] = await Promise.all([getNetwork(), getZones()]);
        setNetworkData(net);
        setZonesData(z);
      } catch (err) {
        console.error("Failed to load map data", err);
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, []);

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

  // Search handler
  const handleSearch = async (q: string) => {
    setSearchQuery(q);
    if (!q.trim()) {
      setSearchResults([]);
      return;
    }
    try {
      const res = await searchAssets(q);
      setSearchResults(res.results);
    } catch (err) {
      console.error("Search failed", err);
    }
  };

  return (
    <div className="flex flex-col h-screen w-screen bg-slate-900 text-slate-100 overflow-hidden font-sans">
      {/* HEADER */}
      <header className="h-14 bg-slate-800/90 backdrop-blur border-b border-slate-700/60 px-4 flex items-center justify-between z-10 shadow-sm">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2">
            <span className="w-3.5 h-3.5 rounded-full bg-emerald-500 shadow-[0_0_8px_rgba(16,185,129,0.8)]"></span>
            <h1 className="font-bold text-lg tracking-tight text-white flex items-center gap-1.5">
              GridTrust
              <span className="text-xs px-2 py-0.5 rounded font-mono font-normal bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                PPC GIS Sidecar
              </span>
            </h1>
          </div>
        </div>

        {/* SEARCH BAR */}
        <div className="relative w-72 md:w-96">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => handleSearch(e.target.value)}
            placeholder="Căutare după ID, POD, PT, adresă..."
            className="w-full bg-slate-950/80 border border-slate-700 text-sm rounded-lg px-3 py-1.5 focus:outline-none focus:border-indigo-500 text-slate-200 placeholder-slate-400"
          />
          {searchResults.length > 0 && (
            <div className="absolute top-10 left-0 right-0 bg-slate-800 border border-slate-700 rounded-lg shadow-xl overflow-hidden z-50 max-h-60 overflow-y-auto">
              {searchResults.map((item) => (
                <div
                  key={item.id}
                  onClick={() => {
                    handleSelectAsset(item.id);
                    setSearchResults([]);
                    setSearchQuery(item.label);
                  }}
                  className="px-3 py-2 hover:bg-slate-700 cursor-pointer border-b border-slate-700/50 last:border-none flex items-center justify-between"
                >
                  <span className="text-sm font-medium text-slate-200">{item.label}</span>
                  <span className="text-xs font-mono px-1.5 py-0.5 rounded bg-slate-900 text-slate-400">
                    {item.kind}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* CONTROLS & BASEMAP SWITCH */}
        <div className="flex items-center space-x-3">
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
              Străzi (OSM)
            </button>
            <button
              onClick={() => setBasemap("satellite")}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                basemap === "satellite"
                  ? "bg-indigo-600 text-white font-medium shadow-sm"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Satelit (Esri)
            </button>
            <button
              onClick={() => setBasemap("blank")}
              className={`px-2.5 py-1 rounded-md transition-colors ${
                basemap === "blank"
                  ? "bg-indigo-600 text-white font-medium shadow-sm"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              Neutru
            </button>
          </div>
        </div>
      </header>

      {/* MAIN BODY: MAP + SIDE PANEL */}
      <div className="relative flex-1 flex overflow-hidden">
        {/* MAP CONTAINER */}
        <div className="flex-1 relative">
          {loading ? (
            <div className="w-full h-full flex items-center justify-center bg-slate-900 text-slate-400">
              <span className="animate-pulse">Se încarcă rețeaua GIS...</span>
            </div>
          ) : (
            <MapLibreMap
              basemap={basemap}
              networkData={networkData}
              zonesData={zonesData}
              onSelectAsset={handleSelectAsset}
              selectedAssetId={selectedAssetId}
            />
          )}

          {/* LEGEND OVERLAY */}
          <div className="absolute bottom-6 left-6 bg-slate-900/90 backdrop-blur border border-slate-700/80 rounded-lg p-3 text-xs shadow-lg space-y-2 pointer-events-auto">
            <div className="font-semibold text-slate-300 border-b border-slate-700 pb-1">
              Legendă &amp; Tensiune
            </div>
            <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-slate-400">
              <div className="flex items-center gap-1.5">
                <span className="w-3 h-1 bg-purple-500 rounded"></span>
                <span>ÎT (110 kV)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3 h-1 bg-red-500 rounded"></span>
                <span>MT (20 kV)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3 h-1 bg-blue-500 rounded"></span>
                <span>JT (0.4 kV)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3 h-1 border-t-2 border-dashed border-blue-400"></span>
                <span>LES subteran</span>
              </div>
            </div>
            <div className="font-semibold text-slate-300 border-b border-slate-700 pt-1 pb-1">
              Nivel Încredere (Trust)
            </div>
            <div className="flex items-center gap-3 text-slate-400">
              <div className="flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
                <span>&ge; 80%</span>
              </div>
              <div className="flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span>
                <span>50-79%</span>
              </div>
              <div className="flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-red-500"></span>
                <span>&lt; 50%</span>
              </div>
            </div>
          </div>
        </div>

        {/* SIDE DETAIL PANEL */}
        {selectedAssetDetail && (
          <aside className="w-80 md:w-96 bg-slate-850/95 backdrop-blur border-l border-slate-700 p-4 overflow-y-auto flex flex-col justify-between shadow-2xl z-20">
            <div>
              <div className="flex items-start justify-between pb-3 border-b border-slate-700">
                <div>
                  <span className="text-xs font-mono uppercase tracking-wider text-slate-400">
                    {selectedAssetDetail.asset_type} &bull; {selectedAssetDetail.asset.kind}
                  </span>
                  <h2 className="text-base font-bold text-white leading-tight mt-0.5">
                    {(selectedAssetDetail.asset as any).name || selectedAssetDetail.asset.id}
                  </h2>
                  <span className="text-xs font-mono text-slate-400">
                    ID: {selectedAssetDetail.asset.id}
                  </span>
                </div>
                <button
                  onClick={() => setSelectedAssetDetail(null)}
                  className="text-slate-400 hover:text-white p-1"
                >
                  &times;
                </button>
              </div>

              {/* TRUST GAUGE */}
              <div className="my-4 p-3 bg-slate-900 rounded-lg border border-slate-700/80">
                <div className="flex justify-between items-center mb-1.5">
                  <span className="text-xs font-medium text-slate-300">Scor Încredere (Trust)</span>
                  <span
                    className={`text-xs px-2 py-0.5 rounded-full font-bold uppercase ${
                      selectedAssetDetail.trust.band === "green"
                        ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                        : selectedAssetDetail.trust.band === "amber"
                        ? "bg-amber-500/20 text-amber-400 border border-amber-500/30"
                        : selectedAssetDetail.trust.band === "red"
                        ? "bg-red-500/20 text-red-400 border border-red-500/30"
                        : "bg-slate-700 text-slate-300"
                    }`}
                  >
                    {selectedAssetDetail.trust.score ?? "N/A"}% &bull;{" "}
                    {selectedAssetDetail.trust.band}
                  </span>
                </div>
                <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden">
                  <div
                    className={`h-full ${
                      selectedAssetDetail.trust.band === "green"
                        ? "bg-emerald-500"
                        : selectedAssetDetail.trust.band === "amber"
                        ? "bg-amber-500"
                        : "bg-red-500"
                    }`}
                    style={{ width: `${selectedAssetDetail.trust.score ?? 0}%` }}
                  />
                </div>
                <div className="mt-2 text-xs text-slate-400 flex justify-between">
                  <span>Dovezi independente: {selectedAssetDetail.trust.coverage}</span>
                  {selectedAssetDetail.trust.last_verified && (
                    <span>Verificat: {selectedAssetDetail.trust.last_verified}</span>
                  )}
                </div>
              </div>

              {/* EXPLANATIONS */}
              {selectedAssetDetail.trust.explanation.length > 0 && (
                <div className="mb-4">
                  <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
                    Factori &amp; Explicații
                  </h3>
                  <div className="space-y-1.5">
                    {selectedAssetDetail.trust.explanation.map((item, idx) => (
                      <div
                        key={idx}
                        className="text-xs p-2 rounded bg-slate-800/60 border border-slate-700/50 flex justify-between items-start gap-2"
                      >
                        <span className="text-slate-300">{item.text}</span>
                        <span
                          className={`font-mono font-bold whitespace-nowrap ${
                            item.effect_points >= 0 ? "text-emerald-400" : "text-red-400"
                          }`}
                        >
                          {item.effect_points > 0 ? `+${item.effect_points}` : item.effect_points} pt
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* DISCREPANCIES */}
              {selectedAssetDetail.discrepancies.length > 0 && (
                <div className="mb-4">
                  <h3 className="text-xs font-semibold text-amber-400 uppercase tracking-wider mb-2 flex items-center gap-1.5">
                    <span>Discrepanțe Identificate</span>
                    <span className="px-1.5 py-0.2 bg-amber-500/20 text-amber-300 rounded font-mono text-[10px]">
                      {selectedAssetDetail.discrepancies.length}
                    </span>
                  </h3>
                  {selectedAssetDetail.discrepancies.map((d) => (
                    <div
                      key={d.id}
                      className="p-2.5 rounded-lg bg-amber-950/30 border border-amber-600/40 text-xs space-y-1.5"
                    >
                      <div className="flex justify-between items-center font-semibold text-amber-200">
                        <span>{d.kind}</span>
                        <span className="font-mono text-[10px] bg-slate-900 px-1 rounded text-slate-300">
                          {d.lane}
                        </span>
                      </div>
                      <div className="text-slate-300">
                        Impact clienți: <strong className="text-white">{d.impact_clients}</strong>
                      </div>
                      <div className="text-slate-400 text-[11px]">
                        Încredere propunere: {(d.confidence * 100).toFixed(0)}%
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* ATTRIBUTES */}
              {selectedAssetDetail.asset.attrs && (
                <div className="mb-4">
                  <h3 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
                    Atribute Tehnice
                  </h3>
                  <div className="bg-slate-900 rounded p-2 text-xs space-y-1 font-mono text-slate-300">
                    {Object.entries(selectedAssetDetail.asset.attrs).map(([k, v]) => (
                      <div key={k} className="flex justify-between">
                        <span className="text-slate-400">{k}:</span>
                        <span>{String(v)}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            <div className="pt-3 border-t border-slate-700/80 text-[11px] text-slate-400 flex justify-between items-center">
              <span>Sursă: {selectedAssetDetail.asset.source || "gis"}</span>
              <span className="text-slate-400 font-mono">
                {selectedAssetDetail.asset.zone_id || ""}
              </span>
            </div>
          </aside>
        )}
      </div>
    </div>
  );
};
