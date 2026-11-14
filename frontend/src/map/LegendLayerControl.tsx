import React, { useState } from "react";
import type { LayerVisibilityState } from "./layers";
import { VOLTAGE_COLORS, TRUST_COLORS } from "./styles";

interface LegendLayerControlProps {
  visibility: LayerVisibilityState;
  onToggleLayer: (layerKey: keyof LayerVisibilityState) => void;
}

export const LegendLayerControl: React.FC<LegendLayerControlProps> = ({
  visibility,
  onToggleLayer,
}) => {
  const [activeTab, setActiveTab] = useState<"legend" | "layers">("legend");
  const [collapsed, setCollapsed] = useState(false);

  if (collapsed) {
    return (
      <button
        onClick={() => setCollapsed(false)}
        className="bg-slate-900/90 backdrop-blur border border-slate-700/80 rounded-lg p-2.5 text-xs font-semibold text-slate-300 shadow-xl hover:text-white flex items-center gap-1.5"
      >
        <span>🗺️</span>
        <span>Legendă &amp; Straturi</span>
      </button>
    );
  }

  return (
    <div className="bg-slate-900/95 backdrop-blur border border-slate-700/80 rounded-xl p-3 text-xs shadow-2xl space-y-3 w-72 pointer-events-auto">
      <div className="flex items-center justify-between border-b border-slate-700/80 pb-2">
        <div className="flex bg-slate-950 p-0.5 rounded-lg border border-slate-800 text-[11px]">
          <button
            onClick={() => setActiveTab("legend")}
            className={`px-2.5 py-0.5 rounded transition-colors ${
              activeTab === "legend"
                ? "bg-indigo-600 text-white font-medium"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Legendă Simbologie
          </button>
          <button
            onClick={() => setActiveTab("layers")}
            className={`px-2.5 py-0.5 rounded transition-colors ${
              activeTab === "layers"
                ? "bg-indigo-600 text-white font-medium"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Straturi Active
          </button>
        </div>
        <button
          onClick={() => setCollapsed(true)}
          className="text-slate-400 hover:text-white text-base leading-none p-1"
        >
          &minus;
        </button>
      </div>

      {activeTab === "legend" ? (
        <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
          {/* VOLTAGE & LINES */}
          <div>
            <div className="font-semibold text-slate-300 mb-1.5">Linii &amp; Tensiune</div>
            <div className="grid grid-cols-2 gap-1.5 text-slate-400 text-[11px]">
              <div className="flex items-center gap-1.5">
                <span className="w-3.5 h-1 bg-purple-500 rounded"></span>
                <span>ÎT 110 kV</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3.5 h-1 bg-red-500 rounded"></span>
                <span>MT 20 kV</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3.5 h-1 bg-blue-500 rounded"></span>
                <span>JT 0.4 kV</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-3.5 h-1 border-t-2 border-dashed border-blue-400"></span>
                <span>LES subteran</span>
              </div>
              <div className="flex items-center gap-1.5 col-span-2">
                <span className="w-3.5 h-1 bg-slate-400"></span>
                <span>Branșament (drop)</span>
              </div>
            </div>
          </div>

          {/* NODES & ICONS */}
          <div>
            <div className="font-semibold text-slate-300 mb-1.5">Noduri Rețea (Simboluri)</div>
            <div className="space-y-1 text-slate-400 text-[11px]">
              <div className="flex items-center gap-2">
                <span className="w-3.5 h-3.5 bg-purple-600 border border-white rounded-xs"></span>
                <span>Stație 110/20kV (ÎT)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3.5 h-3.5 bg-white border-2 border-red-500 rounded-xs"></span>
                <span>Post de Transformare (PT)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3.5 h-3.5 rounded-full border-2 border-amber-500 bg-red-500"></span>
                <span>PT pe stâlp (aerian)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 rounded-full bg-slate-500 border border-white"></span>
                <span>Stâlp (beton / lemn / metal)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-3 h-3 bg-sky-500 border border-white rotate-45 transform"></span>
                <span>Cutie distribuție / branșament</span>
              </div>
            </div>
          </div>

          {/* CLIENTS */}
          <div>
            <div className="font-semibold text-slate-300 mb-1.5">Clienți &amp; Prosumatori</div>
            <div className="grid grid-cols-2 gap-1.5 text-slate-400 text-[11px]">
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-blue-500 border border-white"></span>
                <span>Consumator</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 border border-white"></span>
                <span>Prosumator (PV)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-orange-500 border border-white"></span>
                <span>Producător</span>
              </div>
            </div>
          </div>

          {/* TRUST BANDS */}
          <div>
            <div className="font-semibold text-slate-300 mb-1.5">Benzi Încredere (Trust)</div>
            <div className="grid grid-cols-2 gap-1.5 text-slate-400 text-[11px]">
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
                <span>&ge; 80% (Verde)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span>
                <span>51–79% (Galben)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-red-500"></span>
                <span>&le; 50% (Roșu)</span>
              </div>
              <div className="flex items-center gap-1.5">
                <span className="w-2.5 h-2.5 rounded-full bg-slate-400 border border-dashed border-slate-600"></span>
                <span>Fără dovezi (Gri)</span>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
          <div className="font-semibold text-slate-300 mb-1 text-[11px]">Comutare Straturi Vizibile</div>
          <div className="space-y-1.5 text-slate-300 text-xs">
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.zones}
                onChange={() => onToggleLayer("zones")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Zone Deservire PT</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.mvLines}
                onChange={() => onToggleLayer("mvLines")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Linii Medie Tensiune (MT)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.lvLines}
                onChange={() => onToggleLayer("lvLines")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Linii Joasă Tensiune (JT)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.substations}
                onChange={() => onToggleLayer("substations")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Stații 110/20kV</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.transformers}
                onChange={() => onToggleLayer("transformers")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Posturi de Transformare</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.poles}
                onChange={() => onToggleLayer("poles")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Stâlpi LEA</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.boxes}
                onChange={() => onToggleLayer("boxes")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Cutii Distribuție (FD / CD)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-white">
              <input
                type="checkbox"
                checked={visibility.clients}
                onChange={() => onToggleLayer("clients")}
                className="rounded bg-slate-950 border-slate-700 text-indigo-600"
              />
              <span>Puncte Consum / Prosumatori</span>
            </label>
          </div>
        </div>
      )}
    </div>
  );
};
