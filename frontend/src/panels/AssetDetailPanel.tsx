import React from "react";
import type { AssetDetailResponse } from "../api/types";
import { VerifyButtons } from "./verify/VerifyButtons";
import { Language, translateExplanation } from "../app/theme/i18n";

const KIND_LABELS: Record<string, string> = {
  underground_cable: "Cablu subteran",
  overhead_line: "Linie aeriană",
  service_drop: "Branșament casă",
  transformer_post: "Transformator electric",
  pole_transformer: "Transformator electric",
  pole: "Stâlp electric",
  distribution_box: "Cutie electrică",
  branch_box: "Cutie electrică",
  service_point: "Punct consum",
};

interface AssetDetailPanelProps {
  detail: AssetDetailResponse;
  onClose: () => void;
  onRequestTrace?: (assetId: string) => void;
  onLocateOnMap?: (coords: [number, number]) => void;
  onRefreshDetail?: () => void;
  language?: Language;
}

export const AssetDetailPanel: React.FC<AssetDetailPanelProps> = ({
  detail,
  onClose,
  onRequestTrace,
  onRefreshDetail,
}) => {
  const { asset, asset_type, techspec, trust, observations } = detail;

  const friendlyKind = KIND_LABELS[asset.kind] || asset.kind.replace(/_/g, " ");

  const statusLabel =
    trust.band === "green"
      ? "Date sigure"
      : trust.band === "amber"
      ? "De verificat"
      : trust.band === "red"
      ? "Nepotrivire pe teren"
      : "Fără date recente";

  const bandBgColor =
    trust.band === "green"
      ? "bg-[#EAF7EE] text-[#1D8348]"
      : trust.band === "amber"
      ? "bg-[#FEF5E7] text-[#B45309]"
      : trust.band === "red"
      ? "bg-[#FDEDEC] text-[#C0392B]"
      : "bg-[#F5F5F7] text-[#6E6E73]";

  const bandBarColor =
    trust.band === "green"
      ? "bg-[#1D8348]"
      : trust.band === "amber"
      ? "bg-[#B45309]"
      : "bg-[#C0392B]";

  const assetCoords: [number, number] =
    asset.geom && asset.geom.type === "Point"
      ? asset.geom.coordinates
      : asset.geom && asset.geom.type === "LineString" && asset.geom.coordinates.length > 0
      ? asset.geom.coordinates[0]
      : [26.1025, 44.4308];

  const firstSnippet = observations.find((obs) => obs.raw_ref?.snippet)?.raw_ref?.snippet;
  const edgeLength =
    asset_type === "edge"
      ? (asset as any).length_m ?? techspec?.length_m
      : undefined;

  return (
    <aside className="w-full bg-white rounded-[28px] border border-[#E5E5EA] p-6 sm:p-7 shadow-[0_12px_36px_rgba(0,0,0,0.06)] text-[#1D1D1F] flex flex-col justify-between">
      <div className="space-y-4">
        {/* 1. HEADER */}
        <div className="flex items-start justify-between pb-3 border-b border-[#E5E5EA]">
          <div>
            <div className="flex items-center gap-2.5 flex-wrap">
              <span className="text-sm font-medium text-[#6E6E73]">
                {friendlyKind}
              </span>
              <span className="text-sm px-2.5 py-0.5 rounded-full bg-[#F5F5F7] border border-[#E5E5EA] text-[#6E6E73] font-medium">
                ID: {asset.id}
              </span>
            </div>
            <h2 className="text-2xl font-semibold tracking-tight text-[#1D1D1F] mt-1 leading-snug">
              {(asset as any).name || (asset as any).code || asset.id}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="w-9 h-9 flex items-center justify-center text-[#86868B] hover:text-[#1D1D1F] rounded-full hover:bg-[#F5F5F7] text-xl leading-none transition-colors shrink-0"
            title="Închide"
          >
            &times;
          </button>
        </div>

        {/* 2. STARE SIGURANȚĂ DATE (TRUST) */}
        <div className="p-4 bg-[#F5F5F7] rounded-2xl space-y-3">
          <div className="flex justify-between items-center gap-2">
            <span className="text-sm font-medium text-[#6E6E73]">
              Stare date
            </span>
            <span
              className={`text-sm px-3.5 py-1 rounded-full font-medium ${bandBgColor}`}
            >
              {statusLabel}
            </span>
          </div>
          <div className="space-y-1.5">
            <div className="w-full bg-[#E5E5EA] rounded-full h-2.5 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${bandBarColor}`}
                style={{ width: `${trust.score ?? 0}%` }}
              />
            </div>
            <div className="text-right text-sm font-semibold text-[#6E6E73]">
              {trust.score ?? 0}%
            </div>
          </div>
        </div>

        {/* 3. DE CE? (MOTIVUL PE SCURT) */}
        {((trust.explanation && trust.explanation.length > 0) || firstSnippet) && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-[#6E6E73]">
              De ce?
            </h4>
            <div className="p-4 rounded-2xl bg-[#F5F5F7] space-y-2 text-sm leading-relaxed text-[#1D1D1F]">
              {trust.explanation &&
                trust.explanation.map((item, idx) => (
                  <div key={idx} className="leading-relaxed">
                    &bull; {translateExplanation(item.text, "ro")}
                  </div>
                ))}
              {firstSnippet && (
                <div className="pt-2 border-t border-[#E5E5EA] italic text-[#6E6E73]">
                  &ldquo;{firstSnippet}&rdquo;
                </div>
              )}
            </div>
          </div>
        )}

        {/* 4. DETALII DE BAZĂ */}
        <div className="bg-[#F5F5F7] rounded-2xl p-4 text-sm space-y-3 text-[#1D1D1F]">
          <div className="flex justify-between">
            <span className="text-[#6E6E73]">Zonă</span>
            <span className="font-medium">{asset.zone_id || "Nespecificată"}</span>
          </div>
          {edgeLength !== undefined && (
            <div className="flex justify-between border-t border-[#E5E5EA] pt-2.5">
              <span className="text-[#6E6E73]">Lungime</span>
              <span className="font-medium">{edgeLength} m</span>
            </div>
          )}
          <div className="flex justify-between border-t border-[#E5E5EA] pt-2.5">
            <span className="text-[#6E6E73]">Actualizat</span>
            <span className="font-medium">
              {asset.gis_last_update || "Necunoscută"}
            </span>
          </div>
        </div>

        {/* 5. ACȚIUNI RAPIDE */}
        <div className="space-y-3">
          {onRequestTrace && (
            <button
              onClick={() => onRequestTrace(asset.id)}
              className="w-full py-3 px-5 rounded-full bg-[#F5F5F7] hover:bg-[#EBEBED] border border-[#E5E5EA] text-[#1D1D1F] text-sm font-medium flex items-center justify-center transition-colors"
            >
              Arată traseul până la transformator
            </button>
          )}

          <VerifyButtons
            assetId={asset.id}
            coordinates={assetCoords}
            onObservationAdded={onRefreshDetail}
          />
        </div>
      </div>
    </aside>
  );
};
