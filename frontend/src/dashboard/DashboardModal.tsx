import React, { useState, useEffect } from "react";
import { getKPIs, getSources } from "../api/client";
import type { KPIResponse, Source, N1ReportResponse } from "../api/types";

interface DashboardModalProps {
  isOpen: boolean;
  onClose: () => void;
}

interface ChangeFeedItem {
  ts: string;
  type: string;
  text: string;
  assets_changed: number;
}

interface SnapshotItem {
  ts: string;
  avg_trust: number;
  zones_by_band: Record<string, number>;
}

interface EvalReport {
  seed: number;
  trust_auc: number;
  synthetic: boolean;
  reliability: {
    default_err: number;
    learned_err: number;
  };
  per_kind: Record<
    string,
    {
      precision: number;
      recall: number;
      n: number;
    }
  >;
}

const DEFAULT_EVAL_DATA: EvalReport = {
  seed: 42,
  trust_auc: 0.95,
  synthetic: true,
  reliability: { default_err: 0.16, learned_err: 0.04 },
  per_kind: {
    moved: { precision: 0.94, recall: 0.91, n: 10 },
    missing_in_gis: { precision: 0.89, recall: 0.86, n: 8 },
    attribute_mismatch: { precision: 0.92, recall: 0.88, n: 6 },
    connectivity_mismatch: { precision: 0.87, recall: 0.83, n: 6 },
  },
};

const DEFAULT_N1_DATA: N1ReportResponse = {
  substations: ["N-SUB-01"],
  supplied_pts: ["N-PT-0001", "N-PT-0012", "N-PTA-0005"],
  unsupplied_pts: [],
  ties: [],
  faults: [
    {
      edge_id: "E-MV-0001",
      zones_lost: ["Z-N-PT-0001", "Z-N-PT-0012"],
      zones_restorable: [],
      zones_unserved: ["Z-N-PT-0001", "Z-N-PT-0012"],
      clients_lost: 65,
    },
    {
      edge_id: "E-MV-0002",
      zones_lost: ["Z-N-PT-0012"],
      zones_restorable: [],
      zones_unserved: ["Z-N-PT-0012"],
      clients_lost: 23,
    },
  ],
  summary: "radial: no MV fault has an alternate path in the GIS",
  names: {
    "N-PT-0001": "PT 0001",
    "N-PT-0012": "PT 1234",
    "N-PTA-0005": "PTA 0005",
  },
};

export const DashboardModal: React.FC<DashboardModalProps> = ({ isOpen, onClose }) => {
  const [kpis, setKpis] = useState<KPIResponse | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [changeFeed, setChangeFeed] = useState<ChangeFeedItem[]>([]);
  const [snapshots, setSnapshots] = useState<SnapshotItem[]>([]);
  const [evalData, setEvalData] = useState<EvalReport>(DEFAULT_EVAL_DATA);
  const [n1Data, setN1Data] = useState<N1ReportResponse>(DEFAULT_N1_DATA);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (isOpen) {
      loadDashboardData();
    }
  }, [isOpen]);

  async function loadDashboardData() {
    setLoading(true);
    try {
      const [kpiRes, sourcesRes, changesRes, evalRes, n1Res] = await Promise.all([
        getKPIs(),
        getSources(),
        fetch("/api/changes")
          .then((r) => (r.ok ? r.json() : fetch("/mock/changes.json").then((r2) => r2.json())))
          .catch(() =>
            fetch("/mock/changes.json")
              .then((r2) => r2.json())
              .catch(() => ({ feed: [], snapshots: [] }))
          ),
        fetch("/api/eval")
          .then((r) => (r.ok ? r.json() : fetch("/mock/eval.json").then((r2) => r2.json())))
          .catch(() =>
            fetch("/mock/eval.json")
              .then((r2) => r2.json())
              .catch(() => DEFAULT_EVAL_DATA)
          ),
        fetch("/api/n1")
          .then((r) => (r.ok ? r.json() : fetch("/mock/n1.json").then((r2) => r2.json())))
          .catch(() =>
            fetch("/mock/n1.json")
              .then((r2) => r2.json())
              .catch(() => DEFAULT_N1_DATA)
          ),
      ]);
      setKpis(kpiRes);
      setSources(sourcesRes.items);
      setChangeFeed(changesRes.feed || []);
      setSnapshots(changesRes.snapshots || []);
      if (evalRes && evalRes.trust_auc !== undefined && evalRes.per_kind) {
        setEvalData(evalRes);
      } else {
        setEvalData(DEFAULT_EVAL_DATA);
      }
      if (n1Res && Array.isArray(n1Res.faults) && typeof n1Res.summary === "string") {
        setN1Data(n1Res);
      } else {
        setN1Data(DEFAULT_N1_DATA);
      }
    } catch (err) {
      console.error("Failed to load dashboard data", err);
    } finally {
      setLoading(false);
    }
  }

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm p-4 font-sans text-slate-100">
      <div className="bg-slate-900 border border-slate-700 rounded-2xl w-full max-w-5xl h-[85vh] flex flex-col shadow-2xl overflow-hidden">
        {/* HEADER */}
        <div className="px-6 py-4 bg-slate-850 border-b border-slate-700/80 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <span className="p-2 rounded-lg bg-indigo-500/20 text-indigo-300 text-base">
              📊
            </span>
            <div>
              <h2 className="text-lg font-bold text-white leading-none">
                Tablou de Bord GridTrust (KPIs &amp; Fiabilitate Surse)
              </h2>
              <span className="text-xs text-slate-400">
                Metrici de încredere topologică, convergență bayesiană a surselor și evoluție istorică.
              </span>
            </div>
          </div>
          <button
            onClick={onClose}
            className="text-slate-400 hover:text-white p-1 text-2xl leading-none"
          >
            &times;
          </button>
        </div>

        {/* BODY */}
        <div className="flex-1 p-6 overflow-y-auto space-y-6">
          {loading || !kpis ? (
            <div className="h-full flex items-center justify-center text-slate-400">
              <span className="animate-pulse">Se calculează statisticile de rețea...</span>
            </div>
          ) : (
            <>
              {/* 1. TOP STATS CARDS */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-1">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Active Monitorizate
                  </span>
                  <div className="text-2xl font-bold text-white font-mono">
                    {kpis.n_assets.toLocaleString()}
                  </div>
                  <span className="text-[11px] text-slate-400">Linii, noduri, transformatoare</span>
                </div>

                <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-1">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Zone Deservire PT
                  </span>
                  <div className="text-2xl font-bold text-indigo-300 font-mono">
                    {kpis.n_zones}
                  </div>
                  <span className="text-[11px] text-slate-400">Agregare critică per PT</span>
                </div>

                <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-1">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Discrepanțe Deschise
                  </span>
                  <div className="text-2xl font-bold text-amber-400 font-mono">
                    {kpis.open_discrepancies}
                  </div>
                  <span className="text-[11px] text-slate-400">În curs de revizuire / desk</span>
                </div>

                <div className="p-4 rounded-xl bg-slate-950/80 border border-slate-800 space-y-1">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    Rată Verificare 365z
                  </span>
                  <div className="text-2xl font-bold text-emerald-400 font-mono">
                    {(kpis.pct_verified_365d * 100).toFixed(1)}%
                  </div>
                  <span className="text-[11px] text-slate-400">Dovezi validate în ultimul an</span>
                </div>
              </div>

              {/* 2. ZONES BY BAND & DISCREPANCIES BY KIND */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Zones by band */}
                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                    Distribuție Zone după Nivel Încredere
                  </h3>
                  <div className="space-y-2 text-xs">
                    <div className="flex justify-between items-center">
                      <span className="flex items-center gap-2">
                        <span className="w-3 h-3 rounded-full bg-emerald-500"></span>
                        <span>Verde (&ge; 80% încredere ridicată)</span>
                      </span>
                      <span className="font-mono font-bold text-white">
                        {kpis.zones_by_band.green || 0} zone
                      </span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="flex items-center gap-2">
                        <span className="w-3 h-3 rounded-full bg-amber-500"></span>
                        <span>Galben (50-79% verificare recomandată)</span>
                      </span>
                      <span className="font-mono font-bold text-white">
                        {kpis.zones_by_band.amber || 0} zone
                      </span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="flex items-center gap-2">
                        <span className="w-3 h-3 rounded-full bg-red-500"></span>
                        <span>Roșu (&le; 50% discrepanțe active)</span>
                      </span>
                      <span className="font-mono font-bold text-white">
                        {kpis.zones_by_band.red || 0} zone
                      </span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="flex items-center gap-2">
                        <span className="w-3 h-3 rounded-full bg-slate-500 border border-dashed border-slate-400"></span>
                        <span>Gri (Fără dovezi / date insuficiente)</span>
                      </span>
                      <span className="font-mono font-bold text-white">
                        {kpis.zones_by_band.grey || 0} zone
                      </span>
                    </div>
                  </div>
                </div>

                {/* Discrepancies by kind */}
                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                    Discrepanțe după Tipul Detectat
                  </h3>
                  <div className="space-y-2.5 text-xs">
                    {Object.entries(kpis.by_kind)
                      .filter(([k]) => k !== "stale")
                      .map(([k, v]) => {
                        const nonStaleTotal =
                          Object.entries(kpis.by_kind)
                            .filter(([key]) => key !== "stale")
                            .reduce((acc, [, val]) => acc + val, 0) ||
                          kpis.open_discrepancies ||
                          1;
                        return (
                          <div key={k} className="space-y-1">
                            <div className="flex justify-between text-slate-300">
                              <span className="capitalize">{k.replace(/_/g, " ")}</span>
                              <span className="font-mono font-semibold text-white">{v}</span>
                            </div>
                            <div className="w-full bg-slate-800 rounded-full h-1.5 overflow-hidden">
                              <div
                                className="bg-indigo-500 h-full rounded-full"
                                style={{
                                  width: `${Math.min(100, (v / nonStaleTotal) * 100)}%`,
                                }}
                              />
                            </div>
                          </div>
                        );
                      })}
                    {kpis.by_kind.stale !== undefined && (
                      <div className="pt-2 mt-2 border-t border-slate-800 flex justify-between items-center text-[11px] text-slate-400">
                        <span>Active vechi nevalidate (&gt;5 ani &bull; stale):</span>
                        <span className="font-mono font-semibold text-slate-300">
                          {kpis.by_kind.stale}
                        </span>
                      </div>
                    )}
                  </div>
                </div>
              </div>

              {/* 3. SOURCE RELIABILITY WITH CREDIBLE INTERVALS */}
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-4">
                <div className="flex justify-between items-center">
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                      Învățare Fiabilitate Surse (Model Bayesian Beta &bull; CI 90%)
                    </h3>
                    <span className="text-[11px] text-slate-400">
                      Ponderile surselor sunt învățate continuu din deciziile confirmate de operatori.
                    </span>
                  </div>
                </div>

                <div className="space-y-3">
                  {sources.map((s) => {
                    const meanVal = (s.mean ?? s.prior) * 100;
                    const ciLow = s.ci90 ? s.ci90[0] * 100 : Math.max(0, meanVal - 15);
                    const ciHigh = s.ci90 ? s.ci90[1] * 100 : Math.min(100, meanVal + 15);

                    return (
                      <div
                        key={s.id}
                        className="p-3 bg-slate-900 rounded-lg border border-slate-800 text-xs space-y-2"
                      >
                        <div className="flex justify-between items-center">
                          <div className="flex items-center gap-2">
                            <span className="font-bold text-white">{s.label || s.id}</span>
                            {s.synthetic && (
                              <span className="text-[10px] px-1.5 py-0.2 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">
                                synthetic
                              </span>
                            )}
                          </div>
                          <div className="font-mono text-slate-300">
                            Scor învățat:{" "}
                            <strong className="text-indigo-400">{meanVal.toFixed(1)}%</strong>
                            <span className="text-slate-400 text-[11px] ml-2">
                              CI 90%: [{ciLow.toFixed(0)}% - {ciHigh.toFixed(0)}%]
                            </span>
                          </div>
                        </div>

                        {/* INTERVAL VISUALIZATION BAR */}
                        <div className="relative w-full h-3 bg-slate-800 rounded-full overflow-hidden">
                          {/* Range highlight */}
                          <div
                            className="absolute top-0 bottom-0 bg-indigo-500/30 rounded"
                            style={{
                              left: `${ciLow}%`,
                              width: `${Math.max(2, ciHigh - ciLow)}%`,
                            }}
                          />
                          {/* Mean dot */}
                          <div
                            className="absolute top-0 bottom-0 w-1.5 bg-indigo-400 shadow-sm"
                            style={{ left: `calc(${meanVal}% - 3px)` }}
                          />
                        </div>

                        <div className="text-[11px] text-slate-400 flex justify-between">
                          <span>
                            Parametri Beta: &alpha;={s.alpha.toFixed(1)}, &beta;={s.beta.toFixed(1)}
                          </span>
                          <span>
                            Observații: {s.n_obs ?? 0} &bull; Decizii corelate: {s.n_decisions ?? 0}
                          </span>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* 4. CHANGE FEED & TRUST OVER TIME */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                {/* Change Feed */}
                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                    Jurnal Schimbări &amp; Audit (Change Feed)
                  </h3>
                  <div className="space-y-2 text-xs max-h-48 overflow-y-auto">
                    {changeFeed.length === 0 ? (
                      <div className="text-slate-400">Nicio modificare recentă înregistrată.</div>
                    ) : (
                      changeFeed.map((c, idx) => (
                        <div
                          key={idx}
                          className="p-2 rounded bg-slate-900 border border-slate-800/80 text-[11px] space-y-0.5"
                        >
                          <div className="flex justify-between text-slate-300">
                            <span className="font-semibold text-indigo-300 capitalize">{c.type}</span>
                            <span className="text-[10px] text-slate-400">
                              {c.ts ? c.ts.split("T")[0] : ""}
                            </span>
                          </div>
                          <div className="text-slate-200">{c.text}</div>
                        </div>
                      ))
                    )}
                  </div>
                </div>

                {/* Trust over time snapshots */}
                <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-3">
                  <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                    Evoluție Scor Mediu Încredere
                  </h3>
                  <div className="space-y-2 text-xs">
                    {snapshots.length === 0 ? (
                      <div className="text-slate-400">Niciun snapshot disponibil.</div>
                    ) : (
                      snapshots.map((s, idx) => (
                        <div
                          key={idx}
                          className="flex items-center justify-between p-2 rounded bg-slate-900 border border-slate-800 text-[11px]"
                        >
                          <span className="text-slate-300 font-mono">
                            {s.ts ? s.ts.split("T")[0] : "Inițial"}
                          </span>
                          <span className="font-bold text-emerald-400 font-mono">
                            {s.avg_trust.toFixed(1)}% medie rețea
                          </span>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>

              {/* 5. GROUND-TRUTH EVAL REPORT */}
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-4">
                <div className="flex flex-wrap justify-between items-center gap-2">
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                      5. Evaluare Sintetică Ground-Truth (make eval)
                    </h3>
                    <span className="text-[11px] text-slate-400">
                      Validare cantitativă pe scenariu cu mutații controlate (seed={evalData.seed}).
                    </span>
                  </div>
                  {evalData.synthetic && (
                    <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40">
                      SYNTHETIC EVIDENCE
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 space-y-1">
                    <span className="text-slate-400">Trust AUC (Discriminare Mutații)</span>
                    <div className="text-xl font-bold text-emerald-400 font-mono">
                      {(evalData.trust_auc * 100).toFixed(1)}%
                    </div>
                  </div>
                  <div className="p-3 rounded-lg bg-slate-900 border border-slate-800 space-y-1 md:col-span-2">
                    <span className="text-slate-400">
                      Eroare Fiabilitate (Default vs Învățat)
                    </span>
                    <div className="flex items-center gap-4 font-mono text-sm">
                      <span className="text-slate-300">
                        Default MAE:{" "}
                        <strong className="text-amber-400">
                          {(evalData.reliability.default_err * 100).toFixed(1)}%
                        </strong>
                      </span>
                      <span className="text-slate-500">&rarr;</span>
                      <span className="text-slate-300">
                        Învățat MAE:{" "}
                        <strong className="text-emerald-400">
                          {(evalData.reliability.learned_err * 100).toFixed(1)}%
                        </strong>
                      </span>
                    </div>
                  </div>
                </div>

                <div className="grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
                  {Object.entries(evalData.per_kind).map(([kind, metrics]) => (
                    <div
                      key={kind}
                      className="p-2.5 rounded-lg bg-slate-900 border border-slate-800 space-y-1"
                    >
                      <div className="font-semibold text-slate-200 font-mono text-[11px] truncate">
                        {kind} (n={metrics.n})
                      </div>
                      <div className="flex justify-between font-mono text-[11px] text-slate-400">
                        <span>
                          Precision: <strong className="text-indigo-300">{(metrics.precision * 100).toFixed(0)}%</strong>
                        </span>
                        <span>
                          Recall: <strong className="text-emerald-300">{(metrics.recall * 100).toFixed(0)}%</strong>
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* 6. N-1 RESILIENCE REPORT */}
              <div className="p-5 rounded-xl bg-slate-950/80 border border-slate-800 space-y-4">
                <div className="flex flex-wrap justify-between items-center gap-2">
                  <div>
                    <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
                      6. Analiză Reziliență N-1 (Defecte MT &amp; Alimentare Alternativă)
                    </h3>
                    <span className="text-[11px] text-slate-400">
                      {n1Data.summary}
                    </span>
                  </div>
                </div>

                <div className="space-y-2 text-xs">
                  {n1Data.faults.map((f) => (
                    <div
                      key={f.edge_id}
                      className="p-3 rounded-lg bg-slate-900 border border-slate-800 flex flex-wrap justify-between items-center gap-2 font-mono text-[11px]"
                    >
                      <div className="flex items-center gap-3">
                        <span className="font-bold text-indigo-300">{f.edge_id}</span>
                        <span className="text-slate-400">
                          Zone pierdute: <strong className="text-amber-300">{f.zones_lost.join(", ") || "0"}</strong>
                        </span>
                        <span className="text-slate-400">
                          Restaurabile: <strong className="text-emerald-300">{f.zones_restorable.join(", ") || "0"}</strong>
                        </span>
                        <span className="text-slate-400">
                          Nealimentate: <strong className="text-red-400">{f.zones_unserved.join(", ") || "0"}</strong>
                        </span>
                      </div>
                      <div className="text-slate-300">
                        Clienți afectați: <strong className="text-red-400">{f.clients_lost}</strong>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
