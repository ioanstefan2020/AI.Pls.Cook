import React, { useState } from "react";
import type { AssetDetailResponse } from "../api/types";
import { VerifyButtons } from "./verify/VerifyButtons";
import {
  Language,
  getTranslation,
  translateExplanation,
} from "../app/theme/i18n";

const SYNTHETIC_SOURCES = new Set([
  "field_crew",
  "pif",
  "work_order",
  "smart_meter",
  "outage_inference",
  "atr",
  "mapillary",
  "citizen",
]);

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
  language = "ro",
}) => {
  const [tab, setTab] = useState<"overview" | "evidence" | "discrepancies" | "attributes">("overview");
  const { asset, asset_type, techspec, trust, observations, decisions, discrepancies } = detail;

  const bandBgColor =
    trust.band === "green"
      ? "bg-emerald-500/20 text-emerald-400 border-emerald-500/40"
      : trust.band === "amber"
      ? "bg-amber-500/20 text-amber-400 border-amber-500/40"
      : trust.band === "red"
      ? "bg-red-500/20 text-red-400 border-red-500/40"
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

  return (
    <aside className="w-84 md:w-96 bg-slate-900/95 backdrop-blur-md border-l border-slate-700/80 p-4 overflow-y-auto flex flex-col justify-between shadow-2xl z-20 text-slate-100">
      <div className="space-y-4">
        {/* PANEL HEADER */}
        <div className="flex items-start justify-between pb-3 border-b border-slate-700">
          <div>
            <div className="flex items-center gap-1.5 flex-wrap">
              <span className="text-[10px] font-mono uppercase tracking-wider px-1.5 py-0.5 rounded bg-slate-800 text-slate-400 border border-slate-700">
                {asset_type} &bull; {asset.voltage || "LV"}
              </span>
              <span className="text-xs font-semibold text-indigo-400 capitalize">
                {asset.kind.replace("_", " ")}
              </span>
              {Boolean(asset.attrs && asset.attrs.synthetic_link) && (
                <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/30">
                  Legătură sintetică PT
                </span>
              )}
            </div>
            <h2 className="text-base font-bold text-white mt-1 leading-snug">
              {(asset as any).name || (asset as any).code || asset.id}
            </h2>
            <div className="text-xs font-mono text-slate-400 mt-0.5">
              ID: <span className="text-slate-300">{asset.id}</span>
              {(asset as any).code && ` • Cod: ${(asset as any).code}`}
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1 rounded-lg hover:bg-slate-800 text-lg leading-none"
            title="Închide panoul"
          >
            &times;
          </button>
        </div>

        {/* TRACE ACTION BUTTON IF APPLICABLE */}
        {onRequestTrace && (
          <button
            onClick={() => onRequestTrace(asset.id)}
            className="w-full py-1.5 px-3 rounded-lg bg-cyan-600/20 hover:bg-cyan-600/30 border border-cyan-500/40 text-cyan-300 text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors shadow-sm"
          >
            <span>⚡</span>
            <span>Urmărește Traseu spre PT (Trace)</span>
          </button>
        )}

        {/* VERIFY BUTTONS: STREET VIEW & SATELLITE DEEP LINKS */}
        <VerifyButtons
          assetId={asset.id}
          coordinates={assetCoords}
          onObservationAdded={onRefreshDetail}
        />

        {/* TABS NAVIGATION */}
        <div className="flex border-b border-slate-800 text-xs">
          <button
            onClick={() => setTab("overview")}
            className={`pb-1.5 px-2 font-medium border-b-2 transition-colors ${
              tab === "overview"
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            {language === "en" ? "Trust & Spec" : "Încredere & Spec"}
          </button>
          <button
            onClick={() => setTab("evidence")}
            className={`pb-1.5 px-2 font-medium border-b-2 transition-colors flex items-center gap-1 ${
              tab === "evidence"
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span>{language === "en" ? "Evidence" : "Dovezi"}</span>
            <span className="text-[10px] px-1 rounded-full bg-slate-800 text-slate-300">
              {observations.length}
            </span>
          </button>
          <button
            onClick={() => setTab("discrepancies")}
            className={`pb-1.5 px-2 font-medium border-b-2 transition-colors flex items-center gap-1 ${
              tab === "discrepancies"
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <span>{language === "en" ? "Discrepancies" : "Discrepanțe"}</span>
            {discrepancies.length > 0 && (
              <span className="text-[10px] px-1 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/30">
                {discrepancies.length}
              </span>
            )}
          </button>
          <button
            onClick={() => setTab("attributes")}
            className={`pb-1.5 px-2 font-medium border-b-2 transition-colors ${
              tab === "attributes"
                ? "border-indigo-500 text-indigo-400"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            {language === "en" ? "Attributes" : "Atribute"}
          </button>
        </div>

        {/* TAB 1: OVERVIEW & TRUST GAUGE */}
        {tab === "overview" && (
          <div className="space-y-4">
            {/* TRUST GAUGE CARD */}
            <div className="p-3.5 bg-slate-950/80 rounded-xl border border-slate-800 space-y-2.5">
              <div className="flex justify-between items-center">
                <span className="text-xs font-semibold text-slate-200">
                  {getTranslation(language, "trustScore")}
                </span>
                <span
                  className={`text-xs px-2.5 py-0.5 rounded-full font-bold uppercase border ${bandBgColor}`}
                >
                  {trust.score ?? "N/A"}% &bull; {trust.band}
                </span>
              </div>
              <div className="w-full bg-slate-800 rounded-full h-2.5 overflow-hidden">
                <div
                  className={`h-full transition-all duration-500 ${bandBarColor}`}
                  style={{ width: `${trust.score ?? 0}%` }}
                />
              </div>
              <div className="flex justify-between items-center text-[11px] text-slate-400 pt-1">
                <span>
                  {language === "en"
                    ? `${getTranslation(language, "verifiedEvidence")}: `
                    : "Dovezi independente: "}
                  <strong className="text-slate-200">{trust.coverage}</strong>
                </span>
                {trust.last_verified && <span>Verificat: {trust.last_verified}</span>}
              </div>
            </div>

            {/* EXPLANATION BREAKDOWN */}
            {trust.explanation && trust.explanation.length > 0 && (
              <div>
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
                  {language === "en"
                    ? getTranslation(language, "factorsExplanations")
                    : "Factori De Încredere"}
                </h4>
                <div className="space-y-1.5">
                  {trust.explanation.map((item, idx) => (
                    <div
                      key={idx}
                      className="p-2.5 rounded-lg bg-slate-800/60 border border-slate-700/50 flex justify-between items-start gap-2 text-xs"
                    >
                      <span className="text-slate-300">
                        {translateExplanation(item.text, language)}
                      </span>
                      <span
                        className={`font-mono font-bold whitespace-nowrap text-xs ${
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

            {/* TECHSPEC TABLE */}
            {techspec && (
              <div>
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
                  {getTranslation(language, "techSpecs")}
                </h4>
                <div className="bg-slate-950/80 rounded-lg border border-slate-800 p-2.5 text-xs font-mono space-y-1.5">
                  <div className="flex justify-between border-b border-slate-800 pb-1">
                    <span className="text-slate-400">Cod Spec:</span>
                    <span className="text-indigo-300 font-semibold">{techspec.spec_code}</span>
                  </div>
                  <div className="flex justify-between border-b border-slate-800 pb-1">
                    <span className="text-slate-400">Material:</span>
                    <span className="text-slate-200">{techspec.material}</span>
                  </div>
                  <div className="flex justify-between border-b border-slate-800 pb-1">
                    <span className="text-slate-400">Secțiune:</span>
                    <span className="text-slate-200">{techspec.section_mm2} mm&sup2;</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-slate-400">Lungime proiectată:</span>
                    <span className="text-slate-200">{techspec.length_m} m</span>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* TAB 2: EVIDENCE & OBSERVATIONS LIST */}
        {tab === "evidence" && (
          <div className="space-y-3">
            {observations.length === 0 ? (
              <div className="p-4 text-center text-xs text-slate-400 bg-slate-950/50 rounded-lg">
                Nu există încă observații externe înregistrate pentru acest activ.
              </div>
            ) : (
              observations.map((obs) => {
                const isRefuted = obs.status === "refuted";
                return (
                  <div
                    key={obs.id}
                    className={`p-3 rounded-lg border text-xs space-y-2 transition-all ${
                      isRefuted
                        ? "bg-slate-950/40 border-slate-800/60 opacity-60"
                        : "bg-slate-950/80 border-slate-800"
                    }`}
                  >
                    <div className="flex justify-between items-center">
                      <div className="flex items-center gap-1.5">
                        <span className={`font-semibold ${isRefuted ? "line-through text-slate-400" : "text-indigo-300"}`}>
                          {obs.source_id}
                        </span>
                        {(SYNTHETIC_SOURCES.has(obs.source_id) || obs.source_id.includes("synthetic")) && (
                          <span className="px-1 py-0.2 bg-amber-500/20 text-amber-300 text-[10px] rounded border border-amber-500/30">
                            synthetic
                          </span>
                        )}
                        {isRefuted && (
                          <span className="px-1 py-0.2 bg-red-500/20 text-red-300 text-[10px] rounded border border-red-500/30 font-mono">
                            refutat
                          </span>
                        )}
                        {obs.position_sigma_m != null && (
                          <span className="text-[10px] font-mono text-slate-400">
                            &plusmn;{obs.position_sigma_m}m
                          </span>
                        )}
                      </div>
                      <span className="font-mono text-[10px] text-slate-400">
                        {(obs.extractor_confidence * 100).toFixed(0)}% încredere
                      </span>
                    </div>
                    <div className={`text-[11px] ${isRefuted ? "line-through text-slate-500" : "text-slate-300"}`}>
                      Revendicare: <strong className={isRefuted ? "text-slate-400" : "text-white"}>{obs.claim}</strong> &bull;{" "}
                      {JSON.stringify(obs.value)}
                    </div>
                    {obs.raw_ref && (
                      <div className="p-2 bg-slate-900 rounded border border-slate-800 text-[11px] space-y-1">
                        {obs.raw_ref.snippet && (
                          <div className={`italic ${isRefuted ? "line-through text-slate-500" : "text-slate-300"}`}>
                            &ldquo;{obs.raw_ref.snippet}&rdquo;
                          </div>
                        )}
                        <div className="text-[10px] text-slate-400 font-mono flex justify-between">
                          <span>Doc: {obs.raw_ref.uri?.split("/").pop()}</span>
                          {obs.raw_ref.page && <span>Pag. {obs.raw_ref.page}</span>}
                        </div>
                      </div>
                    )}
                    <div className="text-[10px] text-slate-400 flex justify-between">
                      <span>Obs: {obs.id}</span>
                      <span>{obs.observed_at.split("T")[0]}</span>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        )}

        {/* TAB 3: DISCREPANCIES & DECISIONS */}
        {tab === "discrepancies" && (
          <div className="space-y-3">
            {discrepancies.length === 0 ? (
              <div className="p-4 text-center text-xs text-slate-400 bg-slate-950/50 rounded-lg">
                Nu există discrepanțe deschise pentru acest activ.
              </div>
            ) : (
              discrepancies.map((d) => (
                <div
                  key={d.id}
                  className="p-3 rounded-lg bg-amber-950/30 border border-amber-600/40 text-xs space-y-2"
                >
                  <div className="flex justify-between items-center font-semibold text-amber-300">
                    <span>{d.kind}</span>
                    <span className="font-mono text-[10px] bg-slate-900 px-1.5 py-0.5 rounded text-amber-200">
                      Flux: {d.lane}
                    </span>
                  </div>
                  <div className="text-slate-300 text-xs">
                    Impact: <strong className="text-white">{d.impact_clients} clienți</strong>
                  </div>
                  {d.proposed_change?.properties?.diff && (
                    <div className="text-[11px] font-mono text-slate-300 bg-slate-900/80 p-1.5 rounded">
                      Offset: {d.proposed_change.properties.diff.max_offset_m} m
                    </div>
                  )}
                  <div className="flex justify-between items-center text-[10px] text-slate-400 pt-1">
                    <span>Status: {d.status}</span>
                    <span>Încredere: {(d.confidence * 100).toFixed(0)}%</span>
                  </div>
                </div>
              ))
            )}

            {decisions.length > 0 && (
              <div className="mt-4 pt-3 border-t border-slate-800 space-y-2">
                <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider">
                  Istoric Decizii
                </h4>
                {decisions.map((dec) => (
                  <div
                    key={dec.id}
                    className="p-2 rounded bg-slate-950/80 border border-slate-800 text-[11px] space-y-1"
                  >
                    <div className="flex justify-between text-slate-300 font-semibold">
                      <span>{dec.outcome.toUpperCase()}</span>
                      <span className="text-slate-400">{dec.actor}</span>
                    </div>
                    {dec.note && <div className="text-slate-400 italic">{dec.note}</div>}
                    <div className="text-[10px] font-mono text-slate-400">
                      Hash: {dec.hash.slice(0, 16)}...
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* TAB 4: GIS RAW ATTRIBUTES */}
        {tab === "attributes" && (
          <div className="space-y-2">
            <h4 className="text-xs font-semibold text-slate-300 uppercase tracking-wider mb-2">
              {getTranslation(language, "gisAttributes")}
            </h4>
            <div className="bg-slate-950/80 rounded-lg border border-slate-800 p-2 text-xs font-mono space-y-1 text-slate-300">
              <div className="flex justify-between border-b border-slate-800 pb-1">
                <span className="text-slate-400">ID:</span>
                <span>{asset.id}</span>
              </div>
              <div className="flex justify-between border-b border-slate-800 pb-1">
                <span className="text-slate-400">Tip Activ:</span>
                <span>{asset.kind}</span>
              </div>
              <div className="flex justify-between border-b border-slate-800 pb-1">
                <span className="text-slate-400">Zonă:</span>
                <span>{asset.zone_id || "N/A"}</span>
              </div>
              <div className="flex justify-between border-b border-slate-800 pb-1">
                <span className="text-slate-400">Ultimul update GIS:</span>
                <span>{asset.gis_last_update || "Necunoscut (date unknown • prior 0.6)"}</span>
              </div>
              {asset.attrs &&
                Object.entries(asset.attrs).map(([k, v]) => (
                  <div key={k} className="flex justify-between border-b border-slate-800/50 pb-1 last:border-none">
                    <span className="text-slate-400">{k}:</span>
                    <span>{String(v)}</span>
                  </div>
                ))}
            </div>
          </div>
        )}
      </div>

      {/* FOOTER */}
      <div className="pt-3 border-t border-slate-800 text-[11px] text-slate-400 flex justify-between items-center">
        <span>Sursă: {"source" in asset ? (asset as any).source || "gis" : "gis"}</span>
        <span className="text-slate-400 font-mono">{asset.zone_id || ""}</span>
      </div>
    </aside>
  );
};
