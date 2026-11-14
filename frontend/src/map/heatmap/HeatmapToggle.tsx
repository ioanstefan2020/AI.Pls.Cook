import React from "react";

interface HeatmapToggleProps {
  enabled: boolean;
  onToggle: (enabled: boolean) => void;
}

export const HeatmapToggle: React.FC<HeatmapToggleProps> = ({ enabled, onToggle }) => {
  return (
    <button
      onClick={() => onToggle(!enabled)}
      className={`px-2.5 py-1 rounded-md text-xs font-medium transition-all flex items-center gap-1.5 border ${
        enabled
          ? "bg-amber-500/20 text-amber-300 border-amber-500/40 shadow-[0_0_8px_rgba(245,158,11,0.3)]"
          : "bg-slate-950/80 text-slate-400 border-slate-700 hover:text-white"
      }`}
      title="Comută Heatmap-ul de Încredere și Zone fără dovezi (hașură gri)"
    >
      <span className="w-2 h-2 rounded-full bg-amber-400 animate-pulse"></span>
      <span>Heatmap Încredere</span>
    </button>
  );
};
