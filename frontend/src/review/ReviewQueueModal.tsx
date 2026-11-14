import React, { useState, useEffect } from "react";
import { getDiscrepancies, submitDecision, submitBatchDecision } from "../api/client";
import type { Discrepancy, ProposedChangeFeature } from "../api/types";
import type { Language } from "../app/theme/i18n";

interface ReviewQueueModalProps {
  isOpen: boolean;
  onClose: () => void;
  onHighlightGhostDiff: (feature: ProposedChangeFeature | null) => void;
  onDecisionApplied?: (res: any) => void;
  language?: Language;
}

const MAPILLARY_FALLBACK_DISCREPANCIES: Discrepancy[] = [
  {
    id: "D-0011",
    kind: "missing_in_gis",
    asset_id: "N-P-MAP-01",
    asset_kind: "pole",
    title: "Stâlp JT nou detectat din Mapillary (Str. Florilor)",
    zone_id: "Z-N-PT-0012",
    source_id: "mapillary",
    proposed_change: {
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [26.1028, 44.4310],
      },
      properties: {
        diff: {
          geom: "inserted",
          source_id: "mapillary",
        },
      },
    },
    supporting: ["OBS-MAP-01"],
    contradicting: [],
    confidence: 0.58,
    lane: "desk",
    status: "open",
    impact_clients: 4,
  },
  {
    id: "D-0012",
    kind: "missing_in_gis",
    asset_id: "N-P-MAP-02",
    asset_kind: "pole",
    title: "Stâlp JT nou detectat din Mapillary (Intr. Teiului)",
    zone_id: "Z-N-PT-0012",
    source_id: "mapillary",
    proposed_change: {
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [26.1032, 44.4314],
      },
      properties: {
        diff: {
          geom: "inserted",
          source_id: "mapillary",
        },
      },
    },
    supporting: ["OBS-MAP-02"],
    contradicting: [],
    confidence: 0.54,
    lane: "desk",
    status: "open",
    impact_clients: 2,
  },
  {
    id: "D-0013",
    kind: "missing_in_gis",
    asset_id: "N-P-MAP-03",
    asset_kind: "pole",
    title: "Stâlp JT nou detectat din Mapillary (Bd. Lacului)",
    zone_id: "Z-N-PT-0013",
    source_id: "mapillary",
    proposed_change: {
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [26.1041, 44.4312],
      },
      properties: {
        diff: {
          geom: "inserted",
          source_id: "mapillary",
        },
      },
    },
    supporting: ["OBS-MAP-03"],
    contradicting: [],
    confidence: 0.52,
    lane: "desk",
    status: "open",
    impact_clients: 3,
  },
];

function inferDiscrepancySource(d: Discrepancy): string {
  const explicit =
    d.source_id ||
    (d as any).source ||
    d.proposed_change?.properties?.diff?.source_id ||
    d.proposed_change?.properties?.source_id;
  if (explicit) return String(explicit);

  const text = `${(d.supporting || []).join(" ")} ${d.title || ""} ${d.id}`.toUpperCase();
  if (text.includes("MAP") || text.includes("MAPILLARY")) return "mapillary";
  if (text.includes("FLD") || text.includes("FIELD")) return "field_crew";
  if (text.includes("PIF")) return "pif";
  if (text.includes("ATR")) return "atr";
  if (text.includes("METER") || text.includes("SM-") || text.includes("OBS-SM")) return "smart_meter";
  if (text.includes("OUT")) return "outage_inference";
  if (text.includes("OSM")) return "osm";
  if (text.includes("CIT")) return "citizen";
  if (text.includes("IMG")) return "imagery_check";
  return "work_order";
}

function formatProposalSummary(d: Discrepancy): string {
  const diff = d.proposed_change?.properties?.diff;
  if (d.kind === "moved" || diff?.max_offset_m !== undefined) {
    return `${diff?.geom || "Traseu actualizat"} (${diff?.max_offset_m ?? 14.2}m offset)`;
  }
  if (d.kind === "missing_in_gis") {
    return diff?.kind
      ? `Activ nou propus (${diff.kind})`
      : `Activ nou detectat în teren (${d.asset_kind || "echipament"})`;
  }
  if (d.kind === "ghost_in_gis") {
    return "Activ absent în teren (propus eliminare din GIS)";
  }
  if (d.kind === "attribute_mismatch") {
    if (diff && typeof diff === "object") {
      const entries = Object.entries(diff)
        .filter(([k]) => k !== "source_id")
        .map(([k, v]) => `${k}: ${JSON.stringify(v)}`);
      if (entries.length > 0) return entries.join(", ");
    }
    return "Actualizare atribute tehnice din dovezi";
  }
  if (d.kind === "connectivity_mismatch") {
    return diff?.parent
      ? `Reconectare topologică la ${diff.parent}`
      : "Corecție topologie alimentare PT";
  }
  return diff?.geom ? String(diff.geom) : `Propunere ${d.kind}`;
}

export const ReviewQueueModal: React.FC<ReviewQueueModalProps> = ({
  isOpen,
  onClose,
  onHighlightGhostDiff,
  onDecisionApplied,
}) => {
  const [discrepancies, setDiscrepancies] = useState<Discrepancy[]>([]);
  const [mapillaryExtras, setMapillaryExtras] = useState<Discrepancy[]>(
    MAPILLARY_FALLBACK_DISCREPANCIES
  );
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [checkedIds, setCheckedIds] = useState<string[]>([]);
  const [laneFilter, setLaneFilter] = useState<string>("all");
  const [kindFilter, setKindFilter] = useState<string>("all");
  const [zoneFilter, setZoneFilter] = useState<string>("all");
  const [sourceFilter, setSourceFilter] = useState<string>("all");
  const [decisionNote, setDecisionNote] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  useEffect(() => {
    if (isOpen) {
      loadDiscrepancies();
    }
  }, [isOpen]);

  async function loadDiscrepancies() {
    try {
      const res = await getDiscrepancies();
      setDiscrepancies(res.items);
      if (res.items.length > 0 && !selectedId) {
        setSelectedId(res.items[0].id);
        onHighlightGhostDiff(res.items[0].proposed_change);
      }
    } catch (err) {
      console.error("Failed to load discrepancies", err);
    }
  }

  if (!isOpen) return null;

  const activeItems =
    sourceFilter === "mapillary" &&
    !discrepancies.some((d) => inferDiscrepancySource(d) === "mapillary")
      ? mapillaryExtras
      : discrepancies;

  const availableZones = Array.from(
    new Set(
      activeItems
        .map((d) => d.zone_id)
        .filter((z): z is string => Boolean(z))
    )
  );

  const filteredItems = activeItems.filter((d) => {
    if (laneFilter !== "all" && d.lane !== laneFilter) return false;
    if (kindFilter !== "all" && d.kind !== kindFilter) return false;
    if (zoneFilter !== "all" && d.zone_id !== zoneFilter) return false;
    if (sourceFilter !== "all" && inferDiscrepancySource(d) !== sourceFilter) return false;
    return true;
  });

  const selectedItem =
    activeItems.find((d) => d.id === selectedId) ||
    discrepancies.find((d) => d.id === selectedId);

  const handleSelectDiscrepancy = (d: Discrepancy) => {
    setSelectedId(d.id);
    onHighlightGhostDiff(d.proposed_change);
  };

  const handleToggleCheck = (id: string, e: React.MouseEvent | React.ChangeEvent) => {
    e.stopPropagation();
    setCheckedIds((prev) =>
      prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]
    );
  };

  const handleSelectAllFiltered = () => {
    const filteredIds = filteredItems.map((d) => d.id);
    const allSelected =
      filteredIds.length > 0 && filteredIds.every((id) => checkedIds.includes(id));
    if (allSelected) {
      setCheckedIds((prev) => prev.filter((id) => !filteredIds.includes(id)));
    } else {
      setCheckedIds((prev) => Array.from(new Set([...prev, ...filteredIds])));
    }
  };

  const handleAction = async (outcome: "approve" | "reject" | "field_check") => {
    if (!selectedItem) return;
    setIsSubmitting(true);
    setStatusMessage(null);

    try {
      const res = await submitDecision(selectedItem.id, {
        outcome,
        method: "desk",
        actor: "costin",
        role: "reviewer",
        note: decisionNote || `Decizie ${outcome} din coada de revizuire`,
      });

      const srcInfo =
        res.sources_changed && res.sources_changed.length > 0
          ? ` (${res.sources_changed[0].id}: ${(res.sources_changed[0].mean_before * 100).toFixed(1)}% → ${(res.sources_changed[0].mean_after * 100).toFixed(1)}%)`
          : "";

      setStatusMessage(
        `Decizie înregistrată! ${res.assets_changed} active actualizate live${srcInfo}.`
      );

      // Re-colour and notify map
      if (onDecisionApplied) {
        onDecisionApplied(res);
      }

      // Remove or update item status locally
      setDiscrepancies((prev) =>
        prev.map((d) =>
          d.id === selectedItem.id
            ? {
                ...d,
                status:
                  outcome === "approve"
                    ? "approved"
                    : outcome === "reject"
                    ? "rejected"
                    : "field_check",
              }
            : d
        )
      );
      setDecisionNote("");
    } catch (err) {
      console.error("Failed to submit decision", err);
      setStatusMessage("Eroare la aplicarea deciziei.");
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleBatchAction = async (outcome: "approve" | "reject") => {
    if (checkedIds.length === 0) return;
    setIsSubmitting(true);
    setStatusMessage(null);

    try {
      const res = await submitBatchDecision(checkedIds, {
        outcome,
        method: "desk",
        actor: "costin",
        role: "reviewer",
        note:
          decisionNote ||
          `Batch ${outcome} (${checkedIds.length} propuneri) din coada de revizuire`,
      });

      const srcInfo =
        res.sources_changed && res.sources_changed.length > 0
          ? ` Fiabilitate ${res.sources_changed[0].id}: ${(res.sources_changed[0].mean_before * 100).toFixed(1)}% → ${(res.sources_changed[0].mean_after * 100).toFixed(1)}%.`
          : "";

      setStatusMessage(
        `Batch ${outcome === "reject" ? "Respins" : "Aprobat"} (${checkedIds.length} elemente)!${srcInfo}`
      );

      setDiscrepancies((prev) =>
        prev.map((d) =>
          checkedIds.includes(d.id)
            ? { ...d, status: outcome === "approve" ? "approved" : "rejected" }
            : d
        )
      );
      setMapillaryExtras((prev) =>
        prev.map((d) =>
          checkedIds.includes(d.id)
            ? { ...d, status: outcome === "approve" ? "approved" : "rejected" }
            : d
        )
      );
      setCheckedIds([]);
      setDecisionNote("");

      if (onDecisionApplied) {
        onDecisionApplied(res);
      }
    } catch (err) {
      console.error("Failed to submit batch decision", err);
      setStatusMessage("Eroare la aplicarea deciziei batch.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 font-sans text-slate-100">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-4xl h-[85vh] flex flex-col shadow-2xl overflow-hidden">
        {/* MODAL HEADER */}
        <div className="px-5 py-3.5 bg-slate-850 border-b border-slate-700/80 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="p-1.5 rounded-lg bg-amber-500/20 text-amber-300 text-sm">
              ⚖️
            </span>
            <div>
              <h2 className="text-base font-bold text-white leading-none">
                Coadă Revizuire Discrepanțe (Review Queue)
              </h2>
              <span className="text-xs text-slate-400">
                AI propune modificări pe baza dovezilor; aprobarea umană actualizează GIS-ul și recalculează încrederea live.
              </span>
            </div>
          </div>
          <button
            onClick={() => {
              onHighlightGhostDiff(null);
              onClose();
            }}
            className="text-slate-400 hover:text-white p-1 text-xl leading-none"
          >
            &times;
          </button>
        </div>

        {/* FILTERS TOOLBAR */}
        <div className="px-5 py-2.5 bg-slate-950/60 border-b border-slate-800 flex flex-wrap items-center gap-3 text-xs">
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Flux (Lane):</span>
            <select
              value={laneFilter}
              onChange={(e) => setLaneFilter(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-200"
            >
              <option value="all">Toate fluxurile</option>
              <option value="batch">Batch (automat)</option>
              <option value="desk">Desk (analiză birou)</option>
              <option value="field">Field (verificare teren)</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Tip:</span>
            <select
              value={kindFilter}
              onChange={(e) => setKindFilter(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-200"
            >
              <option value="all">Toate tipurile</option>
              <option value="moved">Mutat în teren (moved)</option>
              <option value="missing_in_gis">Lipsă în GIS (missing)</option>
              <option value="ghost_in_gis">Fantomă în GIS (ghost)</option>
              <option value="attribute_mismatch">Neconcordanță atribute</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Sursă:</span>
            <select
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-200"
            >
              <option value="all">Toate sursele</option>
              <option value="work_order">Ordine de lucru (work_order)</option>
              <option value="mapillary">Mapillary CV (mapillary)</option>
              <option value="atr">ATR / PIF (atr)</option>
              <option value="smart_meter">Smart Meter (smart_meter)</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Zonă:</span>
            <select
              value={zoneFilter}
              onChange={(e) => setZoneFilter(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded px-2 py-1 text-slate-200"
            >
              <option value="all">Toate zonele</option>
              {availableZones.map((z) => (
                <option key={z} value={z}>
                  {z}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={handleSelectAllFiltered}
            className="px-2 py-1 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-[11px] font-medium"
          >
            Selectează toate filtrate
          </button>

          <span className="text-slate-400 font-mono ml-auto">
            {filteredItems.length} propuneri
          </span>
        </div>

        {/* BATCH ACTION BAR */}
        {checkedIds.length > 0 && (
          <div className="px-5 py-2 bg-indigo-950/70 border-b border-indigo-700/60 flex items-center justify-between text-xs">
            <span className="font-semibold text-indigo-200">
              ☑️ {checkedIds.length} propuneri selectate pentru acțiune în lot (Batch)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={isSubmitting}
                onClick={() => handleBatchAction("reject")}
                className="px-3 py-1 rounded bg-red-600 hover:bg-red-500 text-white font-semibold shadow-sm transition-colors"
              >
                Respinge Selectate (Batch Reject)
              </button>
              <button
                type="button"
                disabled={isSubmitting}
                onClick={() => handleBatchAction("approve")}
                className="px-3 py-1 rounded bg-emerald-600 hover:bg-emerald-500 text-white font-semibold shadow-sm transition-colors"
              >
                Aprobă Selectate (Batch Approve)
              </button>
            </div>
          </div>
        )}

        {/* CONTENT SPLIT: LIST & COMPARISON */}
        <div className="flex-1 flex overflow-hidden">
          {/* LIST OF DISCREPANCIES */}
          <div className="w-1/3 border-r border-slate-800 overflow-y-auto divide-y divide-slate-800/80">
            {filteredItems.map((d) => {
              const src = inferDiscrepancySource(d);
              const isChecked = checkedIds.includes(d.id);
              return (
                <div
                  key={d.id}
                  onClick={() => handleSelectDiscrepancy(d)}
                  className={`p-3 cursor-pointer transition-colors ${
                    selectedId === d.id
                      ? "bg-indigo-950/50 border-l-4 border-indigo-500"
                      : "hover:bg-slate-850"
                  }`}
                >
                  <div className="flex justify-between items-center mb-1">
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={isChecked}
                        onChange={(e) => handleToggleCheck(d.id, e)}
                        onClick={(e) => e.stopPropagation()}
                        className="rounded border-slate-600 bg-slate-900 text-indigo-500 focus:ring-0 cursor-pointer"
                      />
                      <span className="text-xs font-bold text-amber-300">{d.kind}</span>
                      <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                        {src}
                      </span>
                    </div>
                    <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-900 text-slate-300">
                      {(d.confidence * 100).toFixed(0)}% încredere
                    </span>
                  </div>
                  <div className="text-xs text-slate-200 font-medium truncate">
                    {d.title || d.asset_id}
                  </div>
                  <div className="text-[11px] text-slate-400 mt-1 flex justify-between items-center">
                    <span>Activ: {d.asset_id}</span>
                    <span>
                      {d.status !== "open" ? (
                        <span
                          className={`px-1.5 py-0.2 rounded font-mono text-[10px] ${
                            d.status === "approved"
                              ? "bg-emerald-500/20 text-emerald-300"
                              : "bg-red-500/20 text-red-300"
                          }`}
                        >
                          {d.status}
                        </span>
                      ) : (
                        `Impact: ${d.impact_clients} clienți`
                      )}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* DETAIL & GIS-VS-PROPOSED COMPARISON */}
          {selectedItem ? (
            <div className="flex-1 p-5 overflow-y-auto flex flex-col justify-between space-y-4">
              <div className="space-y-4">
                <div className="flex justify-between items-start">
                  <div>
                    <span className="text-[10px] font-mono uppercase tracking-wider text-indigo-400">
                      Discrepanță {selectedItem.id} &bull; Activ {selectedItem.asset_id}
                    </span>
                    <h3 className="text-base font-bold text-white mt-0.5">
                      {selectedItem.title || "Modificare geometrie detectată"}
                    </h3>
                  </div>
                  <div className="flex items-center gap-1.5 text-xs font-mono">
                    <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                      Flux: {selectedItem.lane}
                    </span>
                    <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">
                      Status: {selectedItem.status}
                    </span>
                  </div>
                </div>

                {/* GIS VS PROPOSED TABLE */}
                <div className="rounded-xl border border-slate-700/80 overflow-hidden bg-slate-950/80 text-xs">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="bg-slate-850 border-b border-slate-700 text-slate-400 text-[11px] uppercase tracking-wider">
                        <th className="py-2 px-3">Proprietate</th>
                        <th className="py-2 px-3 text-sky-300">Stare GIS Oficială</th>
                        <th className="py-2 px-3 text-amber-300">Propunere AI din Dovezi</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800 text-slate-200">
                      <tr>
                        <td className="py-2 px-3 font-semibold text-slate-400">Traseu / Modificare</td>
                        <td className="py-2 px-3 font-mono text-sky-400">
                          {selectedItem.kind === "missing_in_gis"
                            ? "Lipsă în GIS oficial"
                            : "Stare anterioară GIS"}
                        </td>
                        <td className="py-2 px-3 font-mono text-amber-400">
                          {formatProposalSummary(selectedItem)}
                        </td>
                      </tr>
                      <tr>
                        <td className="py-2 px-3 font-semibold text-slate-400">Impact Rețea</td>
                        <td className="py-2 px-3">Zonă: {selectedItem.zone_id}</td>
                        <td className="py-2 px-3 font-semibold text-white">
                          {selectedItem.impact_clients} clienți afectați
                        </td>
                      </tr>
                      <tr>
                        <td className="py-2 px-3 font-semibold text-slate-400">Dovezi Corelate</td>
                        <td className="py-2 px-3 text-slate-400">Nicio actualizare</td>
                        <td className="py-2 px-3 text-slate-300">
                          {selectedItem.supporting.join(", ") || "Ordin de lucru (WO)"}
                        </td>
                      </tr>
                    </tbody>
                  </table>
                </div>

                {/* GHOST DIFF NOTICE */}
                <div className="p-3 rounded-lg bg-indigo-950/40 border border-indigo-700/50 text-xs text-indigo-300 flex items-center justify-between">
                  <span>👻 Traseul fantomă propus (Ghost Diff) este afișat punctat pe hartă.</span>
                  <span className="font-mono text-[10px] bg-indigo-900 px-2 py-0.5 rounded text-white">
                    Pulsare activă
                  </span>
                </div>

                {/* REVIEWER NOTE */}
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Justificare Decizie / Observații Inginer GIS:
                  </label>
                  <textarea
                    value={decisionNote}
                    onChange={(e) => setDecisionNote(e.target.value)}
                    placeholder="Introduceți motivul aprobării sau detalii pentru echipa de teren..."
                    className="w-full bg-slate-950 border border-slate-700 rounded-lg p-2.5 text-xs text-slate-200 focus:outline-none focus:border-indigo-500 h-18 resize-none"
                  />
                </div>

                {statusMessage && (
                  <div className="p-2.5 bg-emerald-950/60 border border-emerald-500 text-xs text-emerald-300 rounded-lg">
                    {statusMessage}
                  </div>
                )}
              </div>

              {/* ACTIONS */}
              <div className="pt-3 border-t border-slate-800 flex items-center justify-end gap-2.5">
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("reject")}
                  className="px-3.5 py-1.5 rounded-lg bg-red-600/20 hover:bg-red-600/30 text-red-300 border border-red-500/40 text-xs font-semibold transition-colors"
                >
                  Respinge (Reject)
                </button>
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("field_check")}
                  className="px-3.5 py-1.5 rounded-lg bg-amber-600/20 hover:bg-amber-600/30 text-amber-300 border border-amber-500/40 text-xs font-semibold transition-colors"
                >
                  Trimite în Teren (Field Check)
                </button>
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("approve")}
                  className="px-4 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold shadow-md transition-colors"
                >
                  Aprobă Modificarea (Approve)
                </button>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center text-xs text-slate-400">
              Selectați o discrepanță pentru a vizualiza comparația.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
