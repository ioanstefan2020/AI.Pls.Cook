import React, { useState } from "react";
import type { FaultAnalysisResult } from "../../api/types";

interface FaultDispatchPanelProps {
  result: FaultAnalysisResult | null;
  selectedAssetIds: string[];
  isMultiSelectMode: boolean;
  onToggleMultiSelect: () => void;
  onRemoveAsset: (id: string) => void;
  onClearAll: () => void;
  onClose: () => void;
  onSelectStation?: (stationId: string) => void;
}

export const FaultDispatchPanel: React.FC<FaultDispatchPanelProps> = ({
  result,
  selectedAssetIds,
  isMultiSelectMode,
  onToggleMultiSelect,
  onRemoveAsset,
  onClearAll,
  onClose,
  onSelectStation,
}) => {
  const [dispatchedStationId, setDispatchedStationId] = useState<string | null>(null);
  const [dispatchOrderNumber, setDispatchOrderNumber] = useState<string | null>(null);

  if (!selectedAssetIds.length && !result) {
    return null;
  }

  const handleDispatch = (stationId: string) => {
    const orderNo = `ORD-PPC-${Math.floor(1000 + Math.random() * 9000)}`;
    setDispatchedStationId(stationId);
    setDispatchOrderNumber(orderNo);
  };

  return (
    <div className="absolute top-20 right-6 z-30 w-96 md:w-[440px] max-h-[85vh] flex flex-col bg-white border border-[#E5E5EA] rounded-[28px] shadow-[0_20px_50px_rgba(0,0,0,0.12)] text-[#1D1D1F] overflow-hidden pointer-events-auto transition-all">
      {/* HEADER */}
      <div className="p-5 pb-3 border-b border-[#E5E5EA] flex items-start justify-between bg-gradient-to-r from-[#FFF5F5] to-white">
        <div className="space-y-0.5">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-[#EF4444] animate-ping" />
            <h3 className="text-lg font-bold tracking-tight text-[#1D1D1F] leading-tight">
              Dispecerat Avarii & Localizare Defect
            </h3>
          </div>
          <p className="text-xs text-[#6E6E73]">
            Urmărire automată în amonte & optimizare intervenție
          </p>
        </div>
        <button
          onClick={onClose}
          className="w-8 h-8 flex items-center justify-center text-[#86868B] hover:text-[#1D1D1F] rounded-full hover:bg-[#F5F5F7] text-xl leading-none transition-colors shrink-0"
          title="Închide panoul de avarii"
        >
          &times;
        </button>
      </div>

      <div className="p-5 overflow-y-auto space-y-4 text-sm">
        {/* ASSET CHIPS / SELECTION */}
        <div className="space-y-2">
          <div className="flex items-center justify-between text-xs text-[#6E6E73] font-medium">
            <span>
              Active raportate ca defecte ({selectedAssetIds.length})
            </span>
            <div className="flex items-center gap-2">
              <button
                onClick={onToggleMultiSelect}
                className={`px-2.5 py-1 rounded-full text-xs font-medium transition-colors ${
                  isMultiSelectMode
                    ? "bg-[#EF4444] text-white shadow-sm"
                    : "bg-[#F5F5F7] text-[#1D1D1F] hover:bg-[#E5E5EA]"
                }`}
              >
                {isMultiSelectMode ? "✓ Mod adăugare activ" : "+ Adaugă din hartă"}
              </button>
              <button
                onClick={onClearAll}
                className="text-[#86868B] hover:text-[#EF4444] text-xs transition-colors"
              >
                Șterge tot
              </button>
            </div>
          </div>

          <div className="flex flex-wrap gap-1.5 max-h-24 overflow-y-auto p-1 bg-[#F5F5F7] rounded-xl border border-[#E5E5EA]">
            {selectedAssetIds.map((id) => {
              const rep = result?.reported_assets.find((r) => r.id === id);
              return (
                <div
                  key={id}
                  className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-white border border-[#E5E5EA] rounded-lg text-xs font-medium text-[#1D1D1F] shadow-2xs"
                >
                  <span className="w-2 h-2 rounded-full bg-[#EF4444]" />
                  <span>{rep?.name || id}</span>
                  {rep?.kind && (
                    <span className="text-[10px] text-[#86868B]">({rep.kind})</span>
                  )}
                  <button
                    onClick={() => onRemoveAsset(id)}
                    className="ml-0.5 text-[#86868B] hover:text-[#EF4444] font-bold leading-none"
                    title={`Elimină ${id}`}
                  >
                    &times;
                  </button>
                </div>
              );
            })}
          </div>
        </div>

        {/* DIAGNOSIS BANNER */}
        {result && (
          <div className="space-y-3.5">
            {result.has_common_cause ? (
              <div className="p-4 rounded-2xl bg-[#FEF2F2] border border-[#FCA5A5] space-y-2.5 shadow-sm">
                <div className="flex items-center gap-2 text-[#991B1B] font-bold text-xs uppercase tracking-wide">
                  <span className="p-1 rounded-full bg-[#FEE2E2]">⚡</span>
                  Cauză Comună Detectată pe Ramură
                </div>
                <p className="text-xs text-[#7F1D1D] leading-relaxed">
                  {result.summary_ro}
                </p>
                {result.time_savings_min > 0 && (
                  <div className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#DC2626] text-white text-xs font-semibold shadow-xs">
                    <span>⏱️ Economie timp: ~{result.time_savings_min} min</span>
                  </div>
                )}
              </div>
            ) : selectedAssetIds.length > 1 ? (
              <div className="p-4 rounded-2xl bg-[#FFFBEB] border border-[#FDE68A] space-y-1.5">
                <div className="flex items-center gap-2 text-[#92400E] font-bold text-xs uppercase tracking-wide">
                  <span>ℹ️</span>
                  Avarii pe Posturi de Transformare Separate
                </div>
                <p className="text-xs text-[#78350F] leading-relaxed">
                  {result.summary_ro}
                </p>
              </div>
            ) : (
              <div className="p-4 rounded-2xl bg-[#F0FDF4] border border-[#BBF7D0] space-y-1.5">
                <div className="flex items-center gap-2 text-[#166534] font-bold text-xs uppercase tracking-wide">
                  <span>📍</span>
                  Traseu Avarie către Postul de Alimentare
                </div>
                <p className="text-xs text-[#14532D] leading-relaxed">
                  {result.summary_ro}
                </p>
              </div>
            )}

            {/* COMMON ROOT CAUSE ASSET CALLOUT */}
            {result.common_root_asset_id && (
              <div className="p-3.5 rounded-2xl bg-[#F5F5F7] border border-[#E5E5EA] space-y-1">
                <div className="text-[11px] font-semibold text-[#86868B] uppercase tracking-wider">
                  Origine probabilă defecțiune (Joncțiune comună)
                </div>
                <div className="flex items-center justify-between">
                  <div className="font-semibold text-sm text-[#1D1D1F]">
                    {result.common_root_asset_name || result.common_root_asset_id}
                  </div>
                  {result.common_root_asset_kind && (
                    <span className="text-xs text-[#6E6E73] px-2 py-0.5 rounded-md bg-white border border-[#E5E5EA]">
                      {result.common_root_asset_kind}
                    </span>
                  )}
                </div>
              </div>
            )}

            {/* TARGET TRANSFORMER STATIONS DISPATCH CARDS */}
            <div className="space-y-2">
              <div className="text-xs font-semibold text-[#1D1D1F] flex items-center justify-between">
                <span>Post de intervenție electrician:</span>
                <span className="text-[11px] text-[#2563EB]">
                  {result.target_stations.length === 1 ? "Recomandare optimă" : `${result.target_stations.length} stații`}
                </span>
              </div>

              {result.target_stations.map((st) => {
                const isDispatched = dispatchedStationId === st.id;
                return (
                  <div
                    key={st.id}
                    className="p-4 rounded-2xl bg-white border border-[#E5E5EA] hover:border-[#10B981] space-y-3 transition-colors shadow-xs"
                  >
                    <div className="flex items-start justify-between">
                      <div>
                        <div
                          onClick={() => onSelectStation?.(st.id)}
                          className="font-bold text-[#1D1D1F] hover:text-[#10B981] cursor-pointer text-sm"
                        >
                          {st.name}
                        </div>
                        <div className="text-xs text-[#86868B] mt-0.5 flex items-center gap-2">
                          <span>ID: {st.id}</span>
                          {st.voltage && <span>• {st.voltage}</span>}
                          {st.code && <span>• {st.code}</span>}
                        </div>
                      </div>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-[#EAF7EE] text-[#1D8348]">
                        STAȚIE FIXARE
                      </span>
                    </div>

                    {/* DISPATCH NOTIFICATION IF ACTIVE */}
                    {isDispatched && (
                      <div className="p-2.5 rounded-xl bg-[#EAF7EE] border border-[#A7F3D0] text-xs text-[#065F46] font-medium flex items-center gap-2">
                        <span>✓</span>
                        <span>
                          Ordin {dispatchOrderNumber} emis! Echipaj PPC alocat la {st.id}.
                        </span>
                      </div>
                    )}

                    {/* ACTION BUTTONS */}
                    <div className="flex items-center gap-2 pt-1">
                      {st.nav_url && (
                        <a
                          href={st.nav_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="flex-1 py-2 px-3 rounded-xl bg-[#1D1D1F] hover:bg-[#333336] text-white text-xs font-semibold text-center flex items-center justify-center gap-1.5 transition-colors shadow-2xs"
                        >
                          <span>🚗</span>
                          <span>GPS Electrician</span>
                        </a>
                      )}
                      <button
                        onClick={() => handleDispatch(st.id)}
                        disabled={isDispatched}
                        className={`py-2 px-3 rounded-xl text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors ${
                          isDispatched
                            ? "bg-[#E5E5EA] text-[#86868B] cursor-not-allowed"
                            : "bg-[#10B981] hover:bg-[#059669] text-white shadow-2xs"
                        }`}
                      >
                        <span>🛠️</span>
                        <span>{isDispatched ? "Ordin Emis" : "Trimite Echipaj"}</span>
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>

            {/* RECOMMENDATION BOX */}
            <div className="p-3 bg-[#F5F5F7] rounded-xl text-xs text-[#6E6E73] leading-relaxed border border-[#E5E5EA]">
              <span className="font-semibold text-[#1D1D1F]">Plan intervenție: </span>
              {result.recommendation_ro}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
