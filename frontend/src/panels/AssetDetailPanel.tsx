import React from "react";
import type { AssetDetailResponse, RouteResponse } from "../api/types";
import { VerifyButtons } from "./verify/VerifyButtons";
import { ImageryViewer } from "../imagery/ImageryViewer";
import { RouteControl } from "../map/route/RouteControl";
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
  onReportFault?: (assetId: string) => void;
  onToggleFaultSelection?: (assetId: string) => void;
  isFaulted?: boolean;
  onLocateOnMap?: (coords: [number, number]) => void;
  onRefreshDetail?: () => void;
  language?: Language;
  viewerSlot?: React.ReactNode;
  routeSlot?: React.ReactNode;
  activeRoute?: RouteResponse | null;
  onRouteLoaded?: (route: RouteResponse | null) => void;
  streetViewMode?: "embed" | "link";
  mapsEmbedKey?: string | null;
}

function formatAttrValue(val: unknown): string {
  if (val === null || val === undefined) return "—";
  if (typeof val === "boolean") return val ? "Da" : "Nu";
  if (typeof val === "object") return JSON.stringify(val);
  return String(val);
}

export const AssetDetailPanel: React.FC<AssetDetailPanelProps> = ({
  detail,
  onClose,
  onRequestTrace,
  onReportFault,
  onToggleFaultSelection,
  isFaulted,
  onRefreshDetail,
  viewerSlot,
  routeSlot,
  activeRoute,
  onRouteLoaded,
  streetViewMode,
  mapsEmbedKey,
}) => {
  const {
    asset,
    asset_type,
    techspec,
    trust,
    observations = [],
    discrepancies = [],
    decisions = [],
    detected_asset,
  } = detail;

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

  const edgeLength =
    asset_type === "edge"
      ? (asset as any).length_m ?? techspec?.length_m
      : undefined;

  const rawAttrs: Record<string, any> =
    asset.attrs && typeof asset.attrs.raw === "object" && asset.attrs.raw !== null
      ? asset.attrs.raw
      : {};

  const topLevelAttrs = Object.entries(asset.attrs || {}).filter(
    ([key]) => key !== "raw"
  );
  const rawAttrEntries = Object.entries(rawAttrs);

  const detectedInfo =
    detected_asset ||
    ((asset as any).source === "imagery_detection" && asset.attrs
      ? {
          id: asset.id,
          kind: asset.attrs.detected_kind || "pole",
          has_transformer: Boolean(asset.attrs.has_transformer),
          sigma_m: Number(asset.attrs.sigma_m ?? 2.0),
          score: Number(asset.attrs.score ?? (trust.score ?? 75) / 100),
          n_images: Number(asset.attrs.n_images ?? trust.coverage ?? 1),
          method: asset.attrs.method || "triangulated",
          first_seen: asset.attrs.first_seen || "—",
          last_seen: asset.attrs.last_seen || asset.gis_last_update || "—",
        }
      : null);

  return (
    <aside className="w-full max-h-[82vh] lg:max-h-none overflow-y-auto bg-white rounded-[24px] sm:rounded-[28px] border border-[#E5E5EA] p-5 sm:p-7 shadow-[0_12px_36px_rgba(0,0,0,0.06)] text-[#1D1D1F] flex flex-col justify-between">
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
              {asset.voltage && (
                <span className="text-xs px-2 py-0.5 rounded-full bg-[#F5F5F7] border border-[#E5E5EA] text-[#6E6E73] font-medium">
                  {asset.voltage}
                </span>
              )}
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
            <div className="flex items-center gap-2">
              <span className="text-xs uppercase tracking-wider px-2 py-0.5 rounded-full bg-white border border-[#E5E5EA] text-[#6E6E73] font-semibold">
                {trust.band}
              </span>
              <span
                className={`text-sm px-3.5 py-1 rounded-full font-medium ${bandBgColor}`}
              >
                {statusLabel}
              </span>
            </div>
          </div>
          <div className="space-y-1.5">
            <div className="w-full bg-[#E5E5EA] rounded-full h-2.5 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${bandBarColor}`}
                style={{ width: `${trust.score ?? 0}%` }}
              />
            </div>
            <div className="flex items-center justify-between text-xs text-[#6E6E73] pt-0.5">
              <span>Acoperire surse: {trust.coverage ?? 0}</span>
              {trust.last_verified && (
                <span>Verificat: {trust.last_verified}</span>
              )}
              <span className="text-sm font-semibold text-[#6E6E73]">
                {trust.score ?? 0}%
              </span>
            </div>
          </div>
        </div>

        {/* 3. DE CE? (MOTIVUL PE SCURT + PROVENIENȚĂ) */}
        {trust.explanation && trust.explanation.length > 0 && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-[#6E6E73]">
              De ce?
            </h4>
            <div className="p-4 rounded-2xl bg-[#F5F5F7] space-y-2.5 text-sm leading-relaxed text-[#1D1D1F]">
              {trust.explanation.map((item, idx) => {
                const pts = item.effect_points;
                const formattedPts =
                  pts > 0 ? `+${pts} pt` : `${pts} pt`;
                return (
                  <div key={idx} className="space-y-1">
                    <div className="leading-relaxed">
                      &bull; {translateExplanation(item.text, "ro")}
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 pl-3 text-xs text-[#6E6E73]">
                      {item.source_id && (
                        <span className="px-2 py-0.5 rounded-md bg-white border border-[#E5E5EA] font-mono">
                          {item.source_id}
                        </span>
                      )}
                      {item.obs_id && (
                        <span className="px-2 py-0.5 rounded-md bg-white border border-[#E5E5EA] font-mono">
                          {item.obs_id}
                        </span>
                      )}
                      <span
                        className={`px-2 py-0.5 rounded-md font-semibold ${
                          pts >= 0
                            ? "bg-[#EAF7EE] text-[#1D8348]"
                            : "bg-[#FDEDEC] text-[#C0392B]"
                        }`}
                      >
                        {formattedPts}
                      </span>
                    </div>
                  </div>
                );
              })}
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

        {/* 5. TECHSPEC CARD */}
        {techspec && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-[#6E6E73]">
              Specificație tehnică (TechSpec)
            </h4>
            <div className="bg-[#F5F5F7] rounded-2xl p-4 text-sm space-y-2.5 text-[#1D1D1F]">
              <div className="flex justify-between">
                <span className="text-[#6E6E73]">Cod catalog</span>
                <span className="font-mono font-medium">{techspec.spec_code}</span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2">
                <span className="text-[#6E6E73]">Material</span>
                <span className="font-medium">{techspec.material}</span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2">
                <span className="text-[#6E6E73]">Secțiune nominală</span>
                <span className="font-medium">{techspec.section_mm2} mm²</span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2">
                <span className="text-[#6E6E73]">Lungime catalog</span>
                <span className="font-medium">{techspec.length_m} m (catalog)</span>
              </div>
            </div>
          </div>
        )}

        {/* 6. DETECTED ASSET CARD (3D CAMERA / MAPILLARY) */}
        {detectedInfo && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-[#6E6E73]">
              Detecție optică 3D (Cameră)
            </h4>
            <div className="bg-[#F5F5F7] rounded-2xl p-4 text-sm space-y-2.5 text-[#1D1D1F]">
              <div className="flex justify-between items-center">
                <span className="text-[#6E6E73]">Metodă localizare</span>
                <span className="px-2.5 py-0.5 rounded-full bg-white border border-[#E5E5EA] font-mono text-xs font-medium">
                  {detectedInfo.method}
                </span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2">
                <span className="text-[#6E6E73]">Precizie poziție (σ)</span>
                <span className="font-medium">±{detectedInfo.sigma_m} m</span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2">
                <span className="text-[#6E6E73]">Scor detecție</span>
                <span className="font-medium">
                  {Math.round(detectedInfo.score * 100)}% ({detectedInfo.n_images} imagini)
                </span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2">
                <span className="text-[#6E6E73]">Echipare</span>
                <span className="font-medium">
                  Transformator pe stâlp: {detectedInfo.has_transformer ? "Da" : "Nu"}
                </span>
              </div>
              <div className="flex justify-between border-t border-[#E5E5EA] pt-2 text-xs text-[#6E6E73]">
                <span>Prima vedere: {detectedInfo.first_seen}</span>
                <span>Ultima vedere: {detectedInfo.last_seen}</span>
              </div>
            </div>
          </div>
        )}

        {/* 7. ALL ATTRIBUTES & RAW GIS FIELDS */}
        {(topLevelAttrs.length > 0 ||
          rawAttrEntries.length > 0 ||
          (asset as any).from_node ||
          (asset as any).to_node ||
          (asset as any).source) && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-[#6E6E73]">
              Atribute &amp; Câmpuri Raw GIS
            </h4>
            <div className="bg-[#F5F5F7] rounded-2xl p-4 text-sm space-y-2 text-[#1D1D1F]">
              {(asset as any).from_node && (asset as any).to_node && (
                <div className="flex justify-between gap-2 pb-2 border-b border-[#E5E5EA]">
                  <span className="text-[#6E6E73]">Conectivitate</span>
                  <span className="font-mono text-xs font-medium">
                    {(asset as any).from_node} &rarr; {(asset as any).to_node}
                  </span>
                </div>
              )}
              {(asset as any).source && (
                <div className="flex justify-between gap-2 pb-2 border-b border-[#E5E5EA]">
                  <span className="text-[#6E6E73]">Sursă primară</span>
                  <span className="font-mono text-xs font-medium">
                    {(asset as any).source}
                  </span>
                </div>
              )}
              {topLevelAttrs.map(([key, val]) => (
                <div
                  key={`attr-${key}`}
                  className="flex justify-between gap-2 py-1 border-b border-[#E5E5EA] last:border-b-0"
                >
                  <span className="text-[#6E6E73]">{key}</span>
                  <span className="font-medium text-right break-all">
                    {formatAttrValue(val)}
                  </span>
                </div>
              ))}
              {rawAttrEntries.length > 0 && (
                <div className="pt-2 space-y-1.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[#86868B]">
                    Câmpuri originale fișier (attrs.raw)
                  </div>
                  {rawAttrEntries.map(([rKey, rVal]) => (
                    <div
                      key={`raw-${rKey}`}
                      className="flex justify-between gap-2 py-1 border-b border-[#E5E5EA] last:border-b-0 text-xs"
                    >
                      <span className="text-[#6E6E73] font-mono">{rKey}</span>
                      <span className="font-medium text-right break-all">
                        {formatAttrValue(rVal)}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 8. PROVENANCE, OBSERVATIONS, DISCREPANCIES & DECISIONS HISTORY */}
        {(observations.length > 0 ||
          discrepancies.length > 0 ||
          decisions.length > 0) && (
          <div className="space-y-2">
            <h4 className="text-sm font-medium text-[#6E6E73]">
              Proveniență &amp; Istoric ({observations.length} obs)
            </h4>
            <div className="bg-[#F5F5F7] rounded-2xl p-4 text-sm space-y-3 text-[#1D1D1F]">
              {observations.map((obs) => {
                const isRefuted = obs.status === "refuted";
                return (
                  <div
                    key={obs.id}
                    data-status={obs.status || "active"}
                    className={`p-3 rounded-xl bg-white border border-[#E5E5EA] space-y-1.5 ${
                      isRefuted ? "opacity-65 line-through" : ""
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 text-xs">
                      <span className="font-mono font-semibold text-[#1D1D1F]">
                        {obs.id} &middot; {obs.source_id}
                      </span>
                      <span className="text-[#86868B]">
                        {obs.claim} &middot; {obs.observed_at?.slice(0, 10)}
                      </span>
                    </div>
                    {obs.raw_ref?.uri && (
                      <div className="text-xs font-mono text-[#6E6E73] break-all">
                        Sursă: {obs.raw_ref.uri}
                        {obs.raw_ref.page ? ` (p. ${obs.raw_ref.page})` : ""}
                      </div>
                    )}
                    {obs.raw_ref?.snippet && (
                      <div
                        className={`text-xs italic text-[#6E6E73] ${
                          isRefuted ? "line-through" : ""
                        }`}
                      >
                        &ldquo;{obs.raw_ref.snippet}&rdquo;
                      </div>
                    )}
                  </div>
                );
              })}

              {discrepancies.length > 0 && (
                <div className="pt-2 border-t border-[#E5E5EA] space-y-1.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[#86868B]">
                    Discrepanțe asociate
                  </div>
                  {discrepancies.map((d) => (
                    <div
                      key={d.id}
                      className="p-2.5 rounded-xl bg-white border border-[#E5E5EA] flex items-center justify-between text-xs"
                    >
                      <span className="font-mono font-semibold">
                        {d.id} ({d.kind})
                      </span>
                      <span className="px-2 py-0.5 rounded-full bg-[#F5F5F7] text-[#6E6E73]">
                        {d.lane} &middot; {d.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}

              {decisions.length > 0 && (
                <div className="pt-2 border-t border-[#E5E5EA] space-y-1.5">
                  <div className="text-xs font-semibold uppercase tracking-wider text-[#86868B]">
                    Istoric decizii (Audit Log)
                  </div>
                  {decisions.map((dec) => (
                    <div
                      key={dec.id}
                      className="p-2.5 rounded-xl bg-white border border-[#E5E5EA] space-y-1 text-xs"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold">
                          {dec.id} &middot; {dec.outcome}
                        </span>
                        <span className="text-[#86868B]">
                          {dec.actor} ({dec.role})
                        </span>
                      </div>
                      {dec.note && (
                        <div className="text-[#1D1D1F]">{dec.note}</div>
                      )}
                      <div className="flex items-center justify-between text-[11px] font-mono text-[#86868B]">
                        <span>{dec.ts?.slice(0, 19).replace("T", " ")}</span>
                        <span>#{dec.hash?.slice(0, 8)}</span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* 9. OPTIONAL SLOTS FOR VIEWER (T-62) AND ROUTE (T-63) */}
        <div>
          {viewerSlot ?? (
            <ImageryViewer
              assetId={asset.id}
              imagery={detail.imagery}
              streetView={detail.street_view}
              fallbackCoordinates={assetCoords}
              streetViewMode={streetViewMode}
              mapsEmbedKey={mapsEmbedKey}
            />
          )}
        </div>
        <div>
          {routeSlot ?? (
            <RouteControl
              assetId={asset.id}
              activeRoute={activeRoute}
              onRouteLoaded={onRouteLoaded}
            />
          )}
        </div>

        {/* 10. ACȚIUNI RAPIDE & DISPECERAT AVARII */}
        <div className="space-y-3">
          {/* FAULT REPORTING & ROOT-CAUSE TRACE */}
          {onReportFault && (
            <div className="p-3.5 rounded-2xl bg-[#FFF5F5] border border-[#FCA5A5] space-y-2.5">
              <div className="flex items-center justify-between text-xs font-bold text-[#991B1B]">
                <span className="flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-[#DC2626]" />
                  Diagnostic Avarie & Dispecerat
                </span>
                {isFaulted && (
                  <span className="px-2 py-0.5 rounded-full bg-[#EF4444] text-white text-[10px] font-semibold">
                    MARCAT DEFECT
                  </span>
                )}
              </div>

              <div className="flex flex-col gap-2">
                <button
                  onClick={() => onReportFault(asset.id)}
                  className="w-full py-2.5 px-4 rounded-xl text-xs font-semibold flex items-center justify-center gap-2 bg-[#DC2626] hover:bg-[#B91C1C] text-white transition-colors shadow-2xs"
                >
                  <span>⚡</span>
                  <span>{isFaulted ? "Reanalizează defectul & postul PT" : "Raportează defect & Găsește postul PT"}</span>
                </button>

                {onToggleFaultSelection && (
                  <button
                    onClick={() => onToggleFaultSelection(asset.id)}
                    className="w-full py-2 px-3 rounded-xl bg-white hover:bg-[#F5F5F7] border border-[#E5E5EA] text-[#1D1D1F] text-xs font-medium flex items-center justify-center gap-1.5 transition-colors"
                  >
                    <span>{isFaulted ? "✕ Elimină din selecția multiplă" : "➕ Adaugă la selecție multiplă avarii"}</span>
                  </button>
                )}
              </div>
            </div>
          )}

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
