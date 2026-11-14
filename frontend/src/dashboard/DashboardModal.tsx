import React, { useState, useEffect } from "react";
import { getKPIs } from "../api/client";
import type { KPIResponse } from "../api/types";

interface DashboardModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const DashboardModal: React.FC<DashboardModalProps> = ({ isOpen, onClose }) => {
  const [kpis, setKpis] = useState<KPIResponse | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (isOpen) {
      loadDashboardData();
    }
  }, [isOpen]);

  async function loadDashboardData() {
    setLoading(true);
    try {
      const kpiRes = await getKPIs();
      setKpis(kpiRes);
    } catch (err) {
      console.error("Failed to load dashboard data", err);
    } finally {
      setLoading(false);
    }
  }

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 font-sans text-slate-100">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-2xl flex flex-col shadow-2xl overflow-hidden">
        {/* HEADER */}
        <div className="px-6 py-4 bg-slate-850 border-b border-slate-800 flex items-center justify-between">
          <h2 className="text-lg font-bold text-white">
            Situația Rețelei
          </h2>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1 text-2xl leading-none"
          >
            &times;
          </button>
        </div>

        {/* BODY */}
        <div className="p-6 space-y-6">
          {loading || !kpis ? (
            <div className="py-12 flex items-center justify-center text-slate-400">
              <span className="animate-pulse">Se încarcă datele...</span>
            </div>
          ) : (
            <>
              {/* 3 BIG CLEAN CARDS */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 text-center space-y-1">
                  <div className="text-3xl font-bold text-white">
                    {kpis.n_assets.toLocaleString()}
                  </div>
                  <div className="text-xs text-slate-400 font-medium">
                    Elemente verificate
                  </div>
                </div>

                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 text-center space-y-1">
                  <div className="text-3xl font-bold text-indigo-300">
                    {kpis.n_zones}
                  </div>
                  <div className="text-xs text-slate-400 font-medium">
                    Zone de transformator
                  </div>
                </div>

                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 text-center space-y-1">
                  <div className="text-3xl font-bold text-amber-400">
                    {kpis.open_discrepancies}
                  </div>
                  <div className="text-xs text-slate-400 font-medium">
                    Probleme de rezolvat
                  </div>
                </div>
              </div>

              {/* 4-ROW COLOR SUMMARY OF ZONES */}
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                <div className="space-y-3 text-sm">
                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5">
                      <span className="w-3.5 h-3.5 rounded-full bg-emerald-500"></span>
                      <span>Zone verzi (sigure)</span>
                    </span>
                    <span className="font-bold text-white">
                      {kpis.zones_by_band.green || 0}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5">
                      <span className="w-3.5 h-3.5 rounded-full bg-amber-500"></span>
                      <span>Zone galbene (de verificat)</span>
                    </span>
                    <span className="font-bold text-white">
                      {kpis.zones_by_band.amber || 0}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5">
                      <span className="w-3.5 h-3.5 rounded-full bg-red-500"></span>
                      <span>Zone roșii (cu probleme)</span>
                    </span>
                    <span className="font-bold text-white">
                      {kpis.zones_by_band.red || 0}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5">
                      <span className="w-3.5 h-3.5 rounded-full bg-slate-500"></span>
                      <span>Zone gri (fără date noi)</span>
                    </span>
                    <span className="font-bold text-white">
                      {kpis.zones_by_band.grey || 0}
                    </span>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
