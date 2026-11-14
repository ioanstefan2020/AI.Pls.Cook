import React, { useState, useEffect } from "react";
import { getDiscrepancies, submitDecision } from "../api/client";
import type { Discrepancy, ProposedChangeFeature } from "../api/types";

interface ReviewQueueModalProps {
  isOpen: boolean;
  onClose: () => void;
  onHighlightGhostDiff: (feature: ProposedChangeFeature | null) => void;
  onDecisionApplied?: (res: any) => void;
}

export const ReviewQueueModal: React.FC<ReviewQueueModalProps> = ({
  isOpen,
  onClose,
  onHighlightGhostDiff,
  onDecisionApplied,
}) => {
  const [discrepancies, setDiscrepancies] = useState<Discrepancy[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [laneFilter, setLaneFilter] = useState<string>("all");
  const [kindFilter, setKindFilter] = useState<string>("all");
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

  const filteredItems = discrepancies.filter((d) => {
    if (laneFilter !== "all" && d.lane !== laneFilter) return false;
    if (kindFilter !== "all" && d.kind !== kindFilter) return false;
    return true;
  });

  const selectedItem = discrepancies.find((d) => d.id === selectedId);

  const handleSelectDiscrepancy = (d: Discrepancy) => {
    setSelectedId(d.id);
    onHighlightGhostDiff(d.proposed_change);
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

      setStatusMessage(
        `Decizie înregistrată! ${res.assets_changed} active actualizate live.`
      );

      // Re-colour and notify map
      if (onDecisionApplied) {
        onDecisionApplied(res);
      }

      // Remove or update item status locally
      setDiscrepancies((prev) =>
        prev.map((d) => (d.id === selectedItem.id ? { ...d, status: outcome === "approve" ? "approved" : "rejected" } : d))
      );
      setDecisionNote("");
    } catch (err) {
      console.error("Failed to submit decision", err);
      setStatusMessage("Eroare la aplicarea deciziei.");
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
        <div className="px-5 py-2.5 bg-slate-950/60 border-b border-slate-800 flex items-center gap-4 text-xs">
          <div className="flex items-center gap-2">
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

          <div className="flex items-center gap-2">
            <span className="text-slate-400">Tip Discrepanță:</span>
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

          <span className="text-slate-400 font-mono ml-auto">
            {filteredItems.length} propuneri
          </span>
        </div>

        {/* CONTENT SPLIT: LIST & COMPARISON */}
        <div className="flex-1 flex overflow-hidden">
          {/* LIST OF DISCREPANCIES */}
          <div className="w-1/3 border-r border-slate-800 overflow-y-auto divide-y divide-slate-800/80">
            {filteredItems.map((d) => (
              <div
                key={d.id}
                onClick={() => handleSelectDiscrepancy(d)}
                className={`p-3 cursor-pointer transition-colors ${
                  selectedId === d.id ? "bg-indigo-950/50 border-l-4 border-indigo-500" : "hover:bg-slate-850"
                }`}
              >
                <div className="flex justify-between items-center mb-1">
                  <span className="text-xs font-bold text-amber-300">{d.kind}</span>
                  <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-slate-900 text-slate-300">
                    {(d.confidence * 100).toFixed(0)}% încredere
                  </span>
                </div>
                <div className="text-xs text-slate-200 font-medium truncate">
                  {d.title || d.asset_id}
                </div>
                <div className="text-[11px] text-slate-400 mt-1 flex justify-between">
                  <span>Activ: {d.asset_id}</span>
                  <span>Impact: {d.impact_clients} clienți</span>
                </div>
              </div>
            ))}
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
                        <td className="py-2 px-3 font-semibold text-slate-400">Traseu Geometrie</td>
                        <td className="py-2 px-3 font-mono text-sky-400">Geometrie anterioară GIS</td>
                        <td className="py-2 px-3 font-mono text-amber-400">
                          {selectedItem.proposed_change?.properties?.diff?.geom || "Traseu actualizat"} (
                          {selectedItem.proposed_change?.properties?.diff?.max_offset_m ?? 14.2}m offset)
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
