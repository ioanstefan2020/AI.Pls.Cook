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
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/25 backdrop-blur-md p-4 font-sans text-[#1D1D1F]">
      <div className="bg-white border border-[#E5E5EA] rounded-[28px] w-full max-w-2xl flex flex-col shadow-[0_20px_50px_rgba(0,0,0,0.08)] overflow-hidden">
        {/* HEADER */}
        <div className="px-6 py-4 bg-white border-b border-[#E5E5EA] flex items-center justify-between">
          <h2 className="text-lg font-semibold tracking-tight text-[#1D1D1F]">
            Situația rețelei
          </h2>
          <button
            onClick={onClose}
            className="text-[#86868B] hover:text-[#1D1D1F] p-1.5 rounded-full hover:bg-[#F5F5F7] text-xl leading-none transition-colors"
          >
            &times;
          </button>
        </div>

        {/* BODY */}
        <div className="p-6 space-y-6">
          {loading || !kpis ? (
            <div className="py-12 flex items-center justify-center text-[#86868B]">
              <span className="animate-pulse">Se încarcă datele...</span>
            </div>
          ) : (
            <>
              {/* 3 BIG CLEAN CARDS */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <div className="p-5 rounded-2xl bg-[#F5F5F7] text-center space-y-1">
                  <div className="text-3xl font-semibold tracking-tight text-[#1D1D1F]">
                    {kpis.n_assets.toLocaleString()}
                  </div>
                  <div className="text-xs text-[#6E6E73] font-medium">
                    Elemente verificate
                  </div>
                </div>

                <div className="p-5 rounded-2xl bg-[#F5F5F7] text-center space-y-1">
                  <div className="text-3xl font-semibold tracking-tight text-[#1D1D1F]">
                    {kpis.n_zones}
                  </div>
                  <div className="text-xs text-[#6E6E73] font-medium">
                    Zone de transformator
                  </div>
                </div>

                <div className="p-5 rounded-2xl bg-[#F5F5F7] text-center space-y-1">
                  <div className="text-3xl font-semibold tracking-tight text-[#B45309]">
                    {kpis.open_discrepancies}
                  </div>
                  <div className="text-xs text-[#6E6E73] font-medium">
                    Probleme de rezolvat
                  </div>
                </div>
              </div>

              {/* 4-ROW COLOR SUMMARY OF ZONES */}
              <div className="p-5 rounded-2xl bg-[#F5F5F7] space-y-3">
                <div className="space-y-3 text-sm">
                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5 text-[#1D1D1F]">
                      <span className="w-3 h-3 rounded-full bg-[#1D8348]"></span>
                      <span>Zone sigure</span>
                    </span>
                    <span className="font-semibold text-[#1D1D1F]">
                      {kpis.zones_by_band.green || 0}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5 text-[#1D1D1F]">
                      <span className="w-3 h-3 rounded-full bg-[#B45309]"></span>
                      <span>Zone de verificat</span>
                    </span>
                    <span className="font-semibold text-[#1D1D1F]">
                      {kpis.zones_by_band.amber || 0}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5 text-[#1D1D1F]">
                      <span className="w-3 h-3 rounded-full bg-[#C0392B]"></span>
                      <span>Zone cu probleme</span>
                    </span>
                    <span className="font-semibold text-[#1D1D1F]">
                      {kpis.zones_by_band.red || 0}
                    </span>
                  </div>

                  <div className="flex justify-between items-center">
                    <span className="flex items-center gap-2.5 text-[#1D1D1F]">
                      <span className="w-3 h-3 rounded-full bg-[#86868B]"></span>
                      <span>Zone fără date noi</span>
                    </span>
                    <span className="font-semibold text-[#1D1D1F]">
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
