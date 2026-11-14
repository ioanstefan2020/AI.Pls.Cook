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
  service_point: "Punct consum (Casă)",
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
      ? "Date Sigure"
      : trust.band === "amber"
      ? "Necesită atenție"
      : trust.band === "red"
      ? "Nepotrivire pe teren"
      : "Fără date recente";

  const bandBgColor =
    trust.band === "green"
      ? "bg-emerald-500/20 text-emerald-300 border-emerald-500/40"
      : trust.band === "amber"
      ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
      : trust.band === "red"
      ? "bg-red-500/20 text-red-300 border-red-500/40"
      : "bg-slate-700 text-slate-300 border-slate-600";

  const bandBarColor =
    trust.band === "green"
      ? "bg-emerald-500"
      : trust.band === "amber"
      ? "bg-amber-500"
      : "bg-red-500";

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
    <aside className="w-84 md:w-96 bg-slate-900/95 backdrop-blur-md border-l border-slate-700/80 p-5 overflow-y-auto flex flex-col justify-between shadow-2xl z-20 text-slate-100">
      <div className="space-y-5">
        {/* 1. HEADER */}
        <div className="flex items-start justify-between pb-3 border-b border-slate-800">
          <div>
            <span className="text-xs font-medium text-indigo-400">
              {friendlyKind}
            </span>
            <h2 className="text-lg font-bold text-white mt-0.5 leading-snug">
              {(asset as any).name || (asset as any).code || asset.id}
            </h2>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1.5 rounded-lg hover:bg-slate-800 text-xl leading-none"
            title="Închide"
          >
            &times;
          </button>
        </div>

        {/* 2. STARE SIGURANȚĂ DATE (TRUST) */}
        <div className="p-4 bg-slate-950/80 rounded-xl border border-slate-800 space-y-3">
          <div className="flex justify-between items-center gap-2">
            <span className="text-xs font-medium text-slate-300">
              Stare Siguranță Date
            </span>
            <span
              className={`text-xs px-2.5 py-0.5 rounded-full font-semibold border ${bandBgColor}`}
            >
              {statusLabel}
            </span>
          </div>
          <div className="space-y-1">
            <div className="w-full bg-slate-800 rounded-full h-2.5 overflow-hidden">
              <div
                className={`h-full transition-all duration-500 ${bandBarColor}`}
                style={{ width: `${trust.score ?? 0}%` }}
              />
            </div>
            <div className="text-right text-xs font-semibold text-slate-300">
              {trust.score ?? 0}%
            </div>
          </div>
        </div>

        {/* 3. CE AM GĂSIT (MOTIVUL PE SCURT) */}
        {((trust.explanation && trust.explanation.length > 0) || firstSnippet) && (
          <div className="space-y-2">
            <h4 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
              Ce am găsit
            </h4>
            <div className="p-3.5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-2 text-xs text-slate-200">
              {trust.explanation &&
                trust.explanation.map((item, idx) => (
                  <div key={idx} className="leading-relaxed">
                    &bull; {translateExplanation(item.text, "ro")}
                  </div>
                ))}
              {firstSnippet && (
                <div className="pt-2 border-t border-slate-800/80 italic text-slate-300">
                  &ldquo;{firstSnippet}&rdquo;
                </div>
              )}
            </div>
          </div>
        )}

        {/* 4. DETALII DE BAZĂ */}
        <div className="space-y-2">
          <h4 className="text-xs font-semibold text-slate-400 uppercase tracking-wider">
            Detalii de bază
          </h4>
          <div className="bg-slate-950/80 rounded-xl border border-slate-800 p-3.5 text-xs space-y-2 text-slate-200">
            <div className="flex justify-between">
              <span className="text-slate-400">Zona:</span>
              <span className="font-medium">{asset.zone_id || "Nespecificată"}</span>
            </div>
            {edgeLength !== undefined && (
              <div className="flex justify-between border-t border-slate-800/60 pt-2">
                <span className="text-slate-400">Lungime:</span>
                <span className="font-medium">{edgeLength} m</span>
              </div>
            )}
            <div className="flex justify-between border-t border-slate-800/60 pt-2">
              <span className="text-slate-400">Ultima actualizare:</span>
              <span className="font-medium">
                {asset.gis_last_update || "Necunoscută"}
              </span>
            </div>
          </div>
        </div>

        {/* 5. ACȚIUNI RAPIDE */}
        <div className="space-y-2.5 pt-1">
          {onRequestTrace && (
            <button
              onClick={() => onRequestTrace(asset.id)}
              className="w-full py-2 px-3 rounded-xl bg-cyan-600/20 hover:bg-cyan-600/30 border border-cyan-500/40 text-cyan-300 text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors"
            >
              <span>⚡</span>
              <span>Arată traseul până la transformator</span>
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
