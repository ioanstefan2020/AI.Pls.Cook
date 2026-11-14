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
  const isLowTrust = trace.path_trust < 50;

  return (
    <div className="absolute top-20 right-6 z-30 w-80 md:w-96 bg-slate-900/95 backdrop-blur-md border border-cyan-500/50 rounded-2xl p-4 shadow-2xl text-slate-100 space-y-3 pointer-events-auto">
      {/* HEADER */}
      <div className="flex items-center justify-between border-b border-slate-700/80 pb-2.5">
        <div className="flex items-center gap-2">
          <span className="p-1.5 rounded-lg bg-cyan-500/20 text-cyan-300 text-sm">
            ⚡
          </span>
          <div>
            <h3 className="text-sm font-bold text-white leading-tight">
              Traseu Rețea Branșament &rarr; PT
            </h3>
            <span className="text-[11px] text-slate-400">
              Conexiune topologică până la postul de transformare
            </span>
          </div>
        </div>
        <button
          onClick={onClose}
          className="text-slate-400 hover:text-white p-1 text-lg leading-none"
        >
          &times;
        </button>
      </div>

      {/* STATS */}
      <div className="grid grid-cols-2 gap-2 text-xs">
        <div className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase font-semibold">
            Post Trafo Conectat (GIS)
          </span>
          <div className="font-bold text-cyan-300 text-sm mt-0.5">{trace.pt_id}</div>
        </div>

        <div className="p-2.5 rounded-lg bg-slate-950/80 border border-slate-800">
          <span className="text-[10px] text-slate-400 uppercase font-semibold">
            Distanță Traseu
          </span>
          <div className="font-bold text-white text-sm mt-0.5">{trace.length_m} m</div>
        </div>
      </div>

      {/* PATH TRUST */}
      <div className="p-3 rounded-lg bg-slate-950/80 border border-slate-800 space-y-1.5">
        <div className="flex justify-between items-center text-xs">
          <span className="text-slate-300 font-medium">Încredere Traseu (Path Trust):</span>
          <span
            className={`font-mono font-bold px-2 py-0.5 rounded text-[11px] ${
              trace.path_trust >= 80
                ? "bg-emerald-500/20 text-emerald-400"
                : trace.path_trust >= 50
                ? "bg-amber-500/20 text-amber-400"
                : "bg-red-500/20 text-red-400 border border-red-500/40"
            }`}
          >
            {trace.path_trust.toFixed(1)}%
          </span>
        </div>
        <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
          <div
            className={`h-full ${
              trace.path_trust >= 80
                ? "bg-emerald-500"
                : trace.path_trust >= 50
                ? "bg-amber-500"
                : "bg-red-500"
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
          className="w-full py-1.5 px-3 rounded-lg bg-cyan-600/20 hover:bg-cyan-600/30 border border-cyan-500/40 text-cyan-300 text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors"
        >
          <span>🗺️</span>
          <span>Navigare Google Maps spre PT</span>
        </a>
      )}

      {/* CANDIDATES WHEN LOW TRUST (< 50) */}
      {isLowTrust && trace.candidates && trace.candidates.length > 0 && (
        <div className="pt-2 border-t border-slate-700/80 space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-amber-300">
            <span>⚠️</span>
            <span>Încredere Scăzută: Posturi Trafo Alternative</span>
          </div>
          <div className="space-y-1.5">
            {trace.candidates.map((cand) => (
              <div
                key={cand.pt_id}
                className="p-2 rounded bg-amber-950/30 border border-amber-600/40 text-xs space-y-1"
              >
                <div className="flex justify-between items-center font-bold text-amber-200">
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
                      className="text-[10px] text-cyan-300 hover:underline"
                    >
                      Direcții &rarr;
                    </a>
                  )}
                </div>
                <div className="text-[11px] text-slate-300 space-y-0.5">
                  {cand.reasons.map((r, i) => (
                    <div key={i} className="flex items-center gap-1">
                      <span className="text-amber-400">&bull;</span>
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
