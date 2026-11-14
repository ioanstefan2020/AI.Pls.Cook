import React from "react";
import type { TraceResponse } from "../../api/types";

interface TracePanelProps {
  trace: TraceResponse;
  onClose: () => void;
  onSelectCandidatePt?: (ptId: string) => void;
}

export const TracePanel: React.FC<TracePanelProps> = ({
  trace,
  onClose,
  onSelectCandidatePt,
}) => {
  const isLowTrust = trace.path_trust <= 50;

  return (
    <div className="absolute top-20 right-6 z-30 w-96 md:w-[420px] bg-white border border-[#E5E5EA] rounded-[28px] p-7 shadow-[0_20px_50px_rgba(0,0,0,0.08)] text-[#1D1D1F] space-y-5 pointer-events-auto">
      {/* HEADER */}
      <div className="flex items-start justify-between border-b border-[#E5E5EA] pb-3.5">
        <div>
          <h3 className="text-xl font-semibold tracking-tight text-[#1D1D1F] leading-tight">
            Traseu până la transformator
          </h3>
          <span className="text-sm text-[#6E6E73]">
            Legătura pe rețea
          </span>
        </div>
        <button
          onClick={onClose}
          className="w-9 h-9 flex items-center justify-center text-[#86868B] hover:text-[#1D1D1F] rounded-full hover:bg-[#F5F5F7] text-xl leading-none transition-colors shrink-0"
        >
          &times;
        </button>
      </div>

      {/* STATS */}
      <div className="grid grid-cols-2 gap-3.5 text-sm">
        <div className="p-4 rounded-2xl bg-[#F5F5F7]">
          <span className="text-xs text-[#6E6E73] font-medium">
            Transformator
          </span>
          <div className="font-semibold text-[#1D1D1F] text-base mt-0.5">{trace.pt_id}</div>
        </div>

        <div className="p-4 rounded-2xl bg-[#F5F5F7]">
          <span className="text-xs text-[#6E6E73] font-medium">
            Distanță
          </span>
          <div className="font-semibold text-[#1D1D1F] text-base mt-0.5">{trace.length_m} m</div>
        </div>
      </div>

      {/* PATH TRUST */}
      <div className="p-4 rounded-2xl bg-[#F5F5F7] space-y-2.5">
        <div className="flex justify-between items-center text-sm">
          <span className="text-[#6E6E73] font-medium">Siguranță traseu</span>
          <span
            className={`font-medium px-3 py-1 rounded-full text-sm ${
              trace.path_trust >= 80
                ? "bg-[#EAF7EE] text-[#1D8348]"
                : trace.path_trust > 50
                ? "bg-[#FEF5E7] text-[#B45309]"
                : "bg-[#FDEDEC] text-[#C0392B]"
            }`}
          >
            {trace.path_trust.toFixed(0)}%
          </span>
        </div>
        <div className="w-full bg-[#E5E5EA] rounded-full h-2.5 overflow-hidden">
          <div
            className={`h-full rounded-full ${
              trace.path_trust >= 80
                ? "bg-[#1D8348]"
                : trace.path_trust > 50
                ? "bg-[#B45309]"
                : "bg-[#C0392B]"
            }`}
            style={{ width: `${trace.path_trust}%` }}
          />
        </div>
      </div>

      {/* NAVIGATION LINK */}
      {trace.nav_url && (
        <a
          href={trace.nav_url}
          target="_blank"
          rel="noopener noreferrer"
          className="w-full py-2.5 px-5 rounded-full bg-[#1D1D1F] hover:bg-[#333336] text-white text-sm font-medium flex items-center justify-center transition-colors"
        >
          Deschide în Google Maps
        </a>
      )}

      {/* CANDIDATES WHEN LOW TRUST (< 50) */}
      {isLowTrust && trace.candidates && trace.candidates.length > 0 && (
        <div className="pt-3.5 border-t border-[#E5E5EA] space-y-3">
          <div className="text-sm font-medium text-[#B45309]">
            Alte transformatoare posibile
          </div>
          <div className="space-y-2.5">
            {trace.candidates.map((cand) => (
              <div
                key={cand.pt_id}
                className="p-3.5 rounded-2xl bg-[#FEF5E7] text-sm space-y-1.5"
              >
                <div className="flex justify-between items-center font-semibold text-[#1D1D1F]">
                  <span
                    onClick={() => onSelectCandidatePt && onSelectCandidatePt(cand.pt_id)}
                    className="cursor-pointer hover:underline"
                  >
                    #{cand.rank} &bull; {cand.pt_id}
                  </span>
                  {cand.nav_url && (
                    <a
                      href={cand.nav_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-[#6E6E73] hover:text-[#1D1D1F] hover:underline"
                    >
                      Traseu &rarr;
                    </a>
                  )}
                </div>
                <div className="text-xs text-[#6E6E73] space-y-0.5">
                  {cand.reasons.map((r, i) => (
                    <div key={i} className="flex items-center gap-1">
                      <span>&bull;</span>
                      <span>{r}</span>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
