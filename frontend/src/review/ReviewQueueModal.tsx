import React, { useState, useEffect } from "react";
import { getDiscrepancies, submitDecision } from "../api/client";
import type { Discrepancy, ProposedChangeFeature } from "../api/types";
import type { Language } from "../app/theme/i18n";

interface ReviewQueueModalProps {
  isOpen: boolean;
  onClose: () => void;
  onHighlightGhostDiff: (feature: ProposedChangeFeature | null) => void;
  onDecisionApplied?: (res: any) => void;
  language?: Language;
}

function formatProposalSummary(d: Discrepancy): string {
  const diff = d.proposed_change?.properties?.diff;
  if (d.kind === "moved" || diff?.max_offset_m !== undefined) {
    return `Mutat pe teren (${diff?.max_offset_m ?? 14.2}m diferență)`;
  }
  if (d.kind === "missing_in_gis") {
    return diff?.kind
      ? `Element nou găsit (${diff.kind})`
      : `Element nou găsit pe teren (${d.asset_kind || "echipament"})`;
  }
  if (d.kind === "ghost_in_gis") {
    return "Element inexistent pe teren (de șters de pe hartă)";
  }
  if (d.kind === "attribute_mismatch") {
    return "Date tehnice diferite pe teren";
  }
  if (d.kind === "connectivity_mismatch") {
    return diff?.parent
      ? `Alimentat din ${diff.parent}`
      : "Schimbare legătură la transformator";
  }
  return diff?.geom ? String(diff.geom) : `Actualizare (${d.kind})`;
}

export const ReviewQueueModal: React.FC<ReviewQueueModalProps> = ({
  isOpen,
  onClose,
  onHighlightGhostDiff,
  onDecisionApplied,
}) => {
  const [discrepancies, setDiscrepancies] = useState<Discrepancy[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [kindFilter, setKindFilter] = useState<string>("all");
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
    if (kindFilter !== "all" && d.kind !== kindFilter) return false;
    return true;
  });

  const selectedItem = discrepancies.find((d) => d.id === selectedId);

  const handleSelectDiscrepancy = (d: Discrepancy) => {
    setSelectedId(d.id);
    setStatusMessage(null);
    onHighlightGhostDiff(d.proposed_change);
  };

  const handleAction = async (outcome: "approve" | "reject") => {
    if (!selectedItem) return;
    setIsSubmitting(true);
    setStatusMessage(null);

    try {
      const res = await submitDecision(selectedItem.id, {
        outcome,
        method: "desk",
        actor: "operator",
        role: "reviewer",
        note: `Decizie ${outcome}`,
      });

      setStatusMessage(
        outcome === "approve"
          ? "Schimbarea a fost aprobată și harta a fost actualizată."
          : "Propunerea a fost respinsă."
      );

      if (onDecisionApplied) {
        onDecisionApplied(res);
      }

      setDiscrepancies((prev) =>
        prev.map((d) =>
          d.id === selectedItem.id
            ? { ...d, status: outcome === "approve" ? "approved" : "rejected" }
            : d
        )
      );
    } catch (err) {
      console.error("Failed to submit decision", err);
      setStatusMessage("Eroare la salvarea deciziei.");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 font-sans text-slate-100">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-3xl h-[75vh] flex flex-col shadow-2xl overflow-hidden">
        {/* HEADER */}
        <div className="px-6 py-4 bg-slate-850 border-b border-slate-800 flex items-center justify-between">
          <h2 className="text-lg font-bold text-white">
            Propuneri de actualizare
          </h2>
          <button
            onClick={() => {
              onHighlightGhostDiff(null);
              onClose();
            }}
            className="text-slate-400 hover:text-white p-1 text-2xl leading-none"
          >
            &times;
          </button>
        </div>

        {/* SIMPLE FILTER BAR */}
        <div className="px-6 py-3 bg-slate-950/60 border-b border-slate-800 flex items-center justify-between text-xs">
          <div className="flex items-center gap-2">
            <span className="text-slate-400">Afișează:</span>
            <select
              value={kindFilter}
              onChange={(e) => setKindFilter(e.target.value)}
              className="bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-slate-200"
            >
              <option value="all">Toate</option>
              <option value="moved">Mutate pe teren</option>
              <option value="missing_in_gis">Lipsă pe hartă</option>
            </select>
          </div>
          <span className="text-slate-400">
            {filteredItems.length} propuneri
          </span>
        </div>

        {/* CONTENT SPLIT */}
        <div className="flex-1 flex overflow-hidden">
          {/* LEFT: SIMPLE LIST */}
          <div className="w-2/5 border-r border-slate-800 overflow-y-auto divide-y divide-slate-800/60">
            {filteredItems.map((d) => (
              <div
                key={d.id}
                onClick={() => handleSelectDiscrepancy(d)}
                className={`p-4 cursor-pointer transition-colors ${
                  selectedId === d.id
                    ? "bg-indigo-950/50 border-l-4 border-indigo-500"
                    : "hover:bg-slate-800/40"
                }`}
              >
                <div className="text-sm font-medium text-white truncate">
                  {d.title || d.asset_id}
                </div>
                <div className="text-xs text-slate-400 mt-1 flex justify-between items-center">
                  <span>{formatProposalSummary(d)}</span>
                  {d.status !== "open" && (
                    <span
                      className={`px-2 py-0.5 rounded text-[10px] font-semibold ${
                        d.status === "approved"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : "bg-red-500/20 text-red-300"
                      }`}
                    >
                      {d.status === "approved" ? "Aprobat" : "Respins"}
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>

          {/* RIGHT: 3 SIMPLE LINES + 2 CLEAR BUTTONS */}
          {selectedItem ? (
            <div className="flex-1 p-6 flex flex-col justify-between">
              <div className="space-y-4">
                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-4 text-sm">
                  <div>
                    <div className="text-xs text-slate-400">Element</div>
                    <div className="font-bold text-white mt-0.5">
                      {selectedItem.title || selectedItem.asset_id}
                    </div>
                  </div>

                  <div className="border-t border-slate-800/80 pt-3">
                    <div className="text-xs text-slate-400">Schimbare propusă</div>
                    <div className="font-semibold text-amber-300 mt-0.5">
                      {formatProposalSummary(selectedItem)}
                    </div>
                  </div>

                  <div className="border-t border-slate-800/80 pt-3">
                    <div className="text-xs text-slate-400">Clienți afectați</div>
                    <div className="font-semibold text-white mt-0.5">
                      {selectedItem.impact_clients}
                    </div>
                  </div>
                </div>

                {statusMessage && (
                  <div className="p-3 bg-emerald-950/60 border border-emerald-500/50 text-xs text-emerald-300 rounded-xl">
                    {statusMessage}
                  </div>
                )}
              </div>

              <div className="pt-4 border-t border-slate-800 flex items-center justify-end gap-3">
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("reject")}
                  className="px-4 py-2 rounded-xl bg-red-600/20 hover:bg-red-600/30 text-red-300 border border-red-500/40 text-sm font-semibold transition-colors"
                >
                  Respinge
                </button>
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("approve")}
                  className="px-5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-sm font-bold shadow-md transition-colors"
                >
                  Aprobă schimbarea
                </button>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center text-sm text-slate-400">
              Alegeți o propunere din listă.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
