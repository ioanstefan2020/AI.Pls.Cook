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
  /** Restrict "Toate" to these kinds (e.g. from the upload & compare view). */
  initialKindFilter?: string[];
}

function formatProposalSummary(d: Discrepancy): string {
  const diff = d.proposed_change?.properties?.diff;
  if (d.source_id === "smart_meter" || diff?.add === "consumer") {
    return "Consumator nou detectat din contoare inteligente (lipsă în GIS)";
  }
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
  initialKindFilter,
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
      const first = initialKindFilter?.length
        ? res.items.find((d) => initialKindFilter.includes(d.kind))
        : res.items[0];
      if (first && !selectedId) {
        setSelectedId(first.id);
        onHighlightGhostDiff(first.proposed_change);
      }
    } catch (err) {
      console.error("Failed to load discrepancies", err);
    }
  }

  if (!isOpen) return null;

  const filteredItems = discrepancies.filter((d) => {
    if (kindFilter !== "all" && d.kind !== kindFilter) return false;
    if (kindFilter === "all" && initialKindFilter?.length && !initialKindFilter.includes(d.kind)) {
      return false;
    }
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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/25 backdrop-blur-md p-4 font-sans text-[#1D1D1F]">
      <div className="bg-white border border-[#E5E5EA] rounded-[28px] w-full max-w-5xl h-[80vh] flex flex-col shadow-[0_20px_50px_rgba(0,0,0,0.08)] overflow-hidden">
        {/* HEADER */}
        <div className="px-7 py-5 bg-white border-b border-[#E5E5EA] flex items-center justify-between">
          <h2 className="text-2xl font-semibold tracking-tight text-[#1D1D1F]">
            Propuneri de actualizare
          </h2>
          <button
            onClick={() => {
              onHighlightGhostDiff(null);
              onClose();
            }}
            className="w-9 h-9 flex items-center justify-center text-[#86868B] hover:text-[#1D1D1F] rounded-full hover:bg-[#F5F5F7] text-xl leading-none transition-colors"
          >
            &times;
          </button>
        </div>

        {/* SIMPLE FILTER BAR */}
        <div className="px-7 py-3.5 bg-[#F5F5F7] border-b border-[#E5E5EA] flex items-center justify-between text-sm">
          <div className="flex items-center gap-3">
            <span className="text-[#6E6E73]">Afișează:</span>
            <select
              value={kindFilter}
              onChange={(e) => setKindFilter(e.target.value)}
              className="bg-white border border-[#E5E5EA] rounded-full px-4 py-2 text-sm text-[#1D1D1F] font-medium focus:outline-none"
            >
              <option value="all">Toate</option>
              <option value="moved">Mutate pe teren</option>
              <option value="missing_in_gis">Lipsă pe hartă</option>
              <option value="ghost_in_gis">Fantomă în GIS</option>
              <option value="attribute_mismatch">Atribute diferite</option>
            </select>
          </div>
          <span className="text-sm font-medium text-[#6E6E73]">
            {filteredItems.length} propuneri
          </span>
        </div>

        {/* CONTENT SPLIT */}
        <div className="flex-1 flex overflow-hidden">
          {/* LEFT: SIMPLE LIST */}
          <div className="w-2/5 border-r border-[#E5E5EA] overflow-y-auto divide-y divide-[#E5E5EA]">
            {filteredItems.map((d) => (
              <div
                key={d.id}
                onClick={() => handleSelectDiscrepancy(d)}
                className={`p-5 cursor-pointer transition-colors ${
                  selectedId === d.id
                    ? "bg-[#F5F5F7]"
                    : "hover:bg-[#F5F5F7]/60"
                }`}
              >
                <div className="text-base font-medium text-[#1D1D1F] truncate">
                  {d.title || d.asset_id}
                </div>
                <div className="text-sm text-[#6E6E73] mt-1.5 flex justify-between items-center gap-2">
                  <span className="truncate">{formatProposalSummary(d)}</span>
                  {d.status !== "open" && (
                    <span
                      className={`px-3 py-0.5 rounded-full text-xs font-medium shrink-0 ${
                        d.status === "approved"
                          ? "bg-[#EAF7EE] text-[#1D8348]"
                          : "bg-[#FDEDEC] text-[#C0392B]"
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
            <div className="flex-1 p-7 sm:p-8 flex flex-col justify-between">
              <div className="space-y-5">
                <div className="p-6 rounded-2xl bg-[#F5F5F7] space-y-5 text-base">
                  <div>
                    <div className="text-sm text-[#6E6E73]">Element</div>
                    <div className="text-xl font-semibold tracking-tight text-[#1D1D1F] mt-1">
                      {selectedItem.title || selectedItem.asset_id}
                    </div>
                  </div>

                  <div className="border-t border-[#E5E5EA] pt-4">
                    <div className="text-sm text-[#6E6E73]">Schimbare propusă</div>
                    <div className="text-base font-medium text-[#B45309] mt-1">
                      {formatProposalSummary(selectedItem)}
                    </div>
                  </div>

                  <div className="border-t border-[#E5E5EA] pt-4">
                    <div className="text-sm text-[#6E6E73]">Sursă semnalare</div>
                    <div className="text-base font-medium text-[#1D1D1F] mt-1 flex flex-wrap items-center gap-2">
                      <span className="px-2.5 py-0.5 rounded-full bg-white border border-[#E5E5EA] font-mono text-xs text-[#1D1D1F]">
                        {selectedItem.source_id || "sursă combinată"}
                      </span>
                      {selectedItem.source_id === "smart_meter" && (
                        <span className="text-xs text-[#B45309] font-medium bg-[#FEF5E7] px-2.5 py-0.5 rounded-full border border-[#FDE68A]">
                          Telemetrie contor inteligent • Nicio detecție video pe stradă
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="border-t border-[#E5E5EA] pt-4">
                    <div className="text-sm text-[#6E6E73]">Clienți afectați</div>
                    <div className="text-base font-medium text-[#1D1D1F] mt-1">
                      {selectedItem.impact_clients}
                    </div>
                  </div>
                </div>

                {statusMessage && (
                  <div className="p-4 bg-[#EAF7EE] text-sm text-[#1D8348] font-medium rounded-2xl">
                    {statusMessage}
                  </div>
                )}
              </div>

              <div className="pt-5 border-t border-[#E5E5EA] flex items-center justify-end gap-3.5">
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("reject")}
                  className="px-5 py-2.5 rounded-full bg-[#F5F5F7] hover:bg-[#EBEBED] text-[#1D1D1F] text-sm font-medium transition-colors"
                >
                  Respinge
                </button>
                <button
                  disabled={isSubmitting}
                  onClick={() => handleAction("approve")}
                  className="px-5 py-2.5 rounded-full bg-[#1D1D1F] hover:bg-[#333336] text-white text-sm font-medium transition-colors"
                >
                  Aprobă schimbarea
                </button>
              </div>
            </div>
          ) : (
            <div className="flex-1 flex items-center justify-center text-base text-[#86868B]">
              Alegeți o propunere din listă.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
