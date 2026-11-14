import React, { useState } from "react";
import type { LayerVisibilityState } from "./layers";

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
        className="bg-white/95 backdrop-blur-xl border border-[#D2D2D7] rounded-full px-3.5 py-2 text-xs font-semibold text-[#1D1D1F] shadow-[0_8px_24px_rgba(0,0,0,0.08)] hover:bg-white flex items-center gap-1.5 transition-all"
      >
        <span>🗺️</span>
        <span>Legendă &amp; Straturi</span>
      </button>
    );
  }

  return (
    <div className="bg-white/95 backdrop-blur-xl border border-[#E5E5EA] text-[#1D1D1F] rounded-[22px] p-4 text-xs shadow-[0_14px_36px_rgba(0,0,0,0.08)] space-y-3 w-76 pointer-events-auto">
      <div className="flex items-center justify-between border-b border-[#E5E5EA] pb-2.5">
        <div className="flex bg-[#F5F5F7] p-0.5 rounded-full border border-[#E5E5EA] text-[11px]">
          <button
            onClick={() => setActiveTab("legend")}
            className={`px-3 py-1 rounded-full transition-colors ${
              activeTab === "legend"
                ? "bg-[#1D1D1F] text-white font-medium"
                : "text-[#6E6E73] hover:text-[#1D1D1F]"
            }`}
          >
            Legendă Simbologie
          </button>
          <button
            onClick={() => setActiveTab("layers")}
            className={`px-3 py-1 rounded-full transition-colors ${
              activeTab === "layers"
                ? "bg-[#1D1D1F] text-white font-medium"
                : "text-[#6E6E73] hover:text-[#1D1D1F]"
            }`}
          >
            Straturi Active
          </button>
        </div>
        <button
          onClick={() => setCollapsed(true)}
          className="text-[#86868B] hover:text-[#1D1D1F] text-base leading-none p-1"
          title="Restrânge legenda"
        >
          &minus;
        </button>
      </div>

      {/* TOP-LEVEL REAL DATA & DETECTIONS TOGGLES */}
      <div className="grid grid-cols-2 gap-1.5 pb-1">
        <button
          type="button"
          onClick={() => onToggleLayer("gisAssets")}
          className={`flex items-center justify-between px-2.5 py-1.5 rounded-xl border text-[11px] font-medium transition-all ${
            visibility.gisAssets
              ? "bg-[#1D1D1F] text-white border-[#1D1D1F]"
              : "bg-[#F5F5F7] text-[#6E6E73] border-[#E5E5EA]"
          }`}
        >
          <span>GIS Activ</span>
          <span
            className={`w-2 h-2 rounded-full ${
              visibility.gisAssets ? "bg-[#28CD41]" : "bg-[#86868B]"
            }`}
          />
        </button>
        <button
          type="button"
          onClick={() => onToggleLayer("detectedAssets")}
          className={`flex items-center justify-between px-2.5 py-1.5 rounded-xl border text-[11px] font-medium transition-all ${
            visibility.detectedAssets
              ? "bg-[#0071E3] text-white border-[#0071E3]"
              : "bg-[#F5F5F7] text-[#6E6E73] border-[#E5E5EA]"
          }`}
        >
          <span>Detecții Camere</span>
          <span
            className={`w-2 h-2 rounded-full ${
              visibility.detectedAssets ? "bg-white" : "bg-[#86868B]"
            }`}
          />
        </button>
      </div>

      {activeTab === "legend" ? (
        <div className="space-y-3 max-h-72 overflow-y-auto pr-1">
          {/* DETECTED ASSETS (CAMERA BADGE) */}
          <div className="bg-[#F5F5F7] rounded-2xl p-2.5 border border-[#E5E5EA]">
            <div className="font-semibold text-[#1D1D1F] mb-1.5">
              Detecții Camere (Mapillary / AI)
            </div>
            <div className="space-y-1.5 text-[#6E6E73] text-[11px]">
              <div className="flex items-center gap-2">
                <span className="relative inline-flex items-center justify-center w-4 h-4 rounded-full bg-white border-2 border-[#0071E3]">
                  <span className="w-1.5 h-1.5 rounded-full bg-[#0071E3]" />
                  <span className="absolute -top-0.5 -right-0.5 w-1.5 h-1.5 rounded-full bg-[#1D1D1F] border border-white" />
                </span>
                <span>Stâlp / PT detectat în imagini (DA-*)</span>
              </div>
              <div className="flex items-center gap-2">
                <span className="w-4 h-4 rounded-full bg-[#0071E3]/15 border border-[#0071E3]/50 inline-block" />
                <span>Rază incertitudine triangulare (&sigma; m)</span>
              </div>
            </div>
          </div>

          {/* VOLTAGE & LINES */}
          <div>
            <div className="font-semibold text-[#1D1D1F] mb-1.5">Linii &amp; Tensiune</div>
            <div className="grid grid-cols-2 gap-1.5 text-[#6E6E73] text-[11px]">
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
            <div className="font-semibold text-[#1D1D1F] mb-1.5">Noduri Rețea (Simboluri)</div>
            <div className="space-y-1 text-[#6E6E73] text-[11px]">
              <div className="flex items-center gap-2">
                <span className="w-3.5 h-3.5 bg-purple-600 border border-white rounded-xs shadow-2xs"></span>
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
                <span className="w-3 h-3 rounded-full bg-slate-500 border border-white shadow-2xs"></span>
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
            <div className="font-semibold text-[#1D1D1F] mb-1.5">Clienți &amp; Prosumatori</div>
            <div className="grid grid-cols-2 gap-1.5 text-[#6E6E73] text-[11px]">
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
            <div className="font-semibold text-[#1D1D1F] mb-1.5">Benzi Încredere (Trust)</div>
            <div className="grid grid-cols-2 gap-1.5 text-[#6E6E73] text-[11px]">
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
          <div className="font-semibold text-[#1D1D1F] mb-1 text-[11px]">Comutare Straturi Vizibile</div>
          <div className="space-y-1.5 text-[#1D1D1F] text-xs">
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3] font-medium">
              <input
                type="checkbox"
                checked={visibility.gisAssets}
                onChange={() => onToggleLayer("gisAssets")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>GIS Activ (Încărcat)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3] font-medium">
              <input
                type="checkbox"
                checked={visibility.detectedAssets}
                onChange={() => onToggleLayer("detectedAssets")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Detecții Camere (Mapillary / AI)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.zones}
                onChange={() => onToggleLayer("zones")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Zone Deservire PT</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.mvLines}
                onChange={() => onToggleLayer("mvLines")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Linii Medie Tensiune (MT)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.lvLines}
                onChange={() => onToggleLayer("lvLines")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Linii Joasă Tensiune (JT)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.substations}
                onChange={() => onToggleLayer("substations")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Stații 110/20kV</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.transformers}
                onChange={() => onToggleLayer("transformers")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Posturi de Transformare</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.poles}
                onChange={() => onToggleLayer("poles")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Stâlpi LEA</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.boxes}
                onChange={() => onToggleLayer("boxes")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Cutii Distribuție (FD / CD)</span>
            </label>
            <label className="flex items-center gap-2 cursor-pointer hover:text-[#0071E3]">
              <input
                type="checkbox"
                checked={visibility.clients}
                onChange={() => onToggleLayer("clients")}
                className="rounded border-[#D2D2D7] text-[#0071E3]"
              />
              <span>Puncte Consum / Prosumatori</span>
            </label>
          </div>
        </div>
      )}
    </div>
  );
};
