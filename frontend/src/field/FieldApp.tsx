import React, { useState, useEffect, useMemo } from "react";
import type { FieldworkResponse, FieldTask, NearbyAsset, PhotoReportPayload } from "./types";
import type { TraceResponse, NetworkResponse } from "../api/types";
import {
  getFieldwork,
  getFieldTrace,
  getFieldNetwork,
  submitPhotoObservation,
  getOfflineObservations,
  uploadImageryPhoto,
} from "./api";

// Default coordinates in Bucharest near PT-0012 (Str. Florilor)
const DEFAULT_COORDS: [number, number] = [26.1026, 44.4312];

function distanceInMeters(lon1: number, lat1: number, lon2: number, lat2: number): number {
  const R = 6371000; // Earth radius in meters
  const dLat = ((lat2 - lat1) * Math.PI) / 180;
  const dLon = ((lon2 - lon1) * Math.PI) / 180;
  const a =
    Math.sin(dLat / 2) * Math.sin(dLat / 2) +
    Math.cos((lat1 * Math.PI) / 180) *
      Math.cos((lat2 * Math.PI) / 180) *
      Math.sin(dLon / 2) *
      Math.sin(dLon / 2);
  const c = 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  return Math.round(R * c);
}

export const FieldApp: React.FC = () => {
  const [activeTab, setActiveTab] = useState<"tasks" | "nearby" | "trace" | "photo">("tasks");
  const [coords, setCoords] = useState<[number, number]>(DEFAULT_COORDS);
  const [isSimulatedGps, setIsSimulatedGps] = useState(true);
  const [gpsAccuracy, setGpsAccuracy] = useState<number>(3.5);

  const [fieldwork, setFieldwork] = useState<FieldworkResponse | null>(null);
  const [network, setNetwork] = useState<NetworkResponse | null>(null);
  const [activeTrace, setActiveTrace] = useState<TraceResponse | null>(null);
  const [selectedAssetId, setSelectedAssetId] = useState<string>("E-0451");

  // Photo report form state
  const [photoFile, setPhotoFile] = useState<File | null>(null);
  const [photoPreview, setPhotoPreview] = useState<string | null>(null);
  const [claimType, setClaimType] = useState<PhotoReportPayload["claim"]>("position");
  const [reportNotes, setReportNotes] = useState<string>("Cablu LES mutat pe partea dreapta a sensului giratoriu");
  const [submitStatus, setSubmitStatus] = useState<{ id?: string; msg?: string } | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [offlineCount, setOfflineCount] = useState<number>(0);
  const [compassHeading, setCompassHeading] = useState<number>(90);
  const [hasDeviceOrientation, setHasDeviceOrientation] = useState<boolean>(false);

  // Device orientation / compass
  useEffect(() => {
    function handleOrientation(e: DeviceOrientationEvent) {
      if ((e as any).webkitCompassHeading !== undefined) {
        setCompassHeading(Math.round((e as any).webkitCompassHeading));
        setHasDeviceOrientation(true);
      } else if (e.alpha !== null) {
        setCompassHeading(Math.round((360 - e.alpha) % 360));
        setHasDeviceOrientation(true);
      }
    }

    if (typeof window !== "undefined" && "DeviceOrientationEvent" in window) {
      window.addEventListener("deviceorientation", handleOrientation, true);
    }
    return () => {
      if (typeof window !== "undefined" && "DeviceOrientationEvent" in window) {
        window.removeEventListener("deviceorientation", handleOrientation, true);
      }
    };
  }, []);

  // Initial data loading
  useEffect(() => {
    async function init() {
      try {
        const [fw, net] = await Promise.all([getFieldwork(coords), getFieldNetwork()]);
        setFieldwork(fw);
        setNetwork(net);
      } catch (e) {
        console.error("Error loading fieldwork data", e);
      }
      setOfflineCount(getOfflineObservations().length);
    }
    init();
  }, []);

  // Geolocation handling
  const handleToggleGeolocation = () => {
    if (isSimulatedGps && navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          setCoords([pos.coords.longitude, pos.coords.latitude]);
          setGpsAccuracy(Math.round(pos.coords.accuracy));
          setIsSimulatedGps(false);
        },
        (err) => {
          console.warn("Geolocation permission denied, keeping simulated coords", err);
          setIsSimulatedGps(true);
        },
        { enableHighAccuracy: true }
      );
    } else {
      setCoords(DEFAULT_COORDS);
      setGpsAccuracy(3.5);
      setIsSimulatedGps(true);
    }
  };

  // Nearby assets calculation
  const nearbyAssets: NearbyAsset[] = useMemo(() => {
    if (!network) return [];
    const list: NearbyAsset[] = [];
    // Nodes
    for (const f of network.nodes.features) {
      const c = f.geometry.coordinates;
      const dist = distanceInMeters(coords[0], coords[1], c[0], c[1]);
      list.push({
        id: f.properties.id,
        kind: f.properties.kind,
        voltage: f.properties.voltage,
        distance_m: dist,
        coords: c,
        name: f.properties.name,
      });
    }
    // Edges
    for (const f of network.edges.features) {
      const c = f.geometry.coordinates[0];
      const dist = distanceInMeters(coords[0], coords[1], c[0], c[1]);
      list.push({
        id: f.properties.id,
        kind: f.properties.kind,
        voltage: f.properties.voltage,
        distance_m: dist,
        coords: c,
        name: f.properties.spec_code || f.properties.kind,
      });
    }
    return list.sort((a, b) => a.distance_m - b.distance_m).slice(0, 10);
  }, [network, coords]);

  // Request trace
  const handleTraceAsset = async (assetId: string) => {
    setSelectedAssetId(assetId);
    try {
      const tr = await getFieldTrace(assetId);
      setActiveTrace(tr);
      setActiveTab("trace");
    } catch (e) {
      console.error("Trace failed", e);
    }
  };

  // Handle Photo selection
  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files[0]) {
      const file = e.target.files[0];
      setPhotoFile(file);
      const reader = new FileReader();
      reader.onload = (ev) => {
        setPhotoPreview(ev.target?.result as string);
      };
      reader.readAsDataURL(file);
    }
  };

  // Submit Photo Report
  const handleSubmitPhotoReport = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setSubmitStatus(null);
    try {
      const [res, imageryRes] = await Promise.all([
        submitPhotoObservation({
          asset_id: selectedAssetId,
          claim: claimType,
          notes: reportNotes,
          coords: coords,
          file: photoFile || undefined,
        }),
        photoFile
          ? uploadImageryPhoto(photoFile, coords, compassHeading)
          : Promise.resolve(null),
      ]);

      const imageryInfo = imageryRes
        ? ` • Înregistrată în fluxul de detecție (${imageryRes.image_id})`
        : "";

      setSubmitStatus({
        id: res.ids[0],
        msg: `Raport foto transmis cu succes (${res.ids.join(", ")})${imageryInfo}!`,
      });
      setOfflineCount(getOfflineObservations().length);
    } catch (err: any) {
      setSubmitStatus({ msg: `Eroare la transmitere: ${err.message}` });
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="flex flex-col h-screen w-screen bg-slate-950 text-slate-100 font-sans select-none overflow-hidden">
      {/* PWA HEADER */}
      <header className="bg-slate-900 border-b border-slate-800 px-4 py-3 flex items-center justify-between shadow-md">
        <div className="flex items-center space-x-2">
          <div className="w-8 h-8 rounded-lg bg-indigo-600 flex items-center justify-center text-white font-bold text-sm shadow">
            GT
          </div>
          <div>
            <h1 className="font-bold text-sm tracking-tight text-white flex items-center gap-1.5">
              GridTrust Field
              <span className="text-[10px] px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                PWA
              </span>
            </h1>
            <p className="text-[11px] text-slate-400">Mod Teren & Sarcini Verificare</p>
          </div>
        </div>

        {/* GPS PILL & ACCURACY */}
        <button
          onClick={handleToggleGeolocation}
          className="flex items-center space-x-1.5 bg-slate-800 hover:bg-slate-750 px-2.5 py-1.5 rounded-full border border-slate-700 text-xs transition-colors"
          title="Comută între GPS real și simulare coordonate"
        >
          <span
            className={`w-2.5 h-2.5 rounded-full ${
              isSimulatedGps ? "bg-amber-400 animate-pulse" : "bg-emerald-400"
            }`}
          />
          <span className="font-mono text-[11px] text-slate-300">
            {coords[1].toFixed(4)}N, {coords[0].toFixed(4)}E (±{gpsAccuracy}m)
          </span>
        </button>
      </header>

      {/* OFFLINE STATUS BANNER */}
      {offlineCount > 0 && (
        <div className="bg-amber-500/10 border-b border-amber-500/30 px-3 py-1 text-center text-xs text-amber-300">
          📦 {offlineCount} rapoarte salvate în cache local (sincronizare automată)
        </div>
      )}

      {/* MAIN CONTENT AREA */}
      <main className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* TAB 1: MY TASKS (SARCINI IN TEREN) */}
        {activeTab === "tasks" && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-200 uppercase tracking-wider flex items-center gap-2">
                <span>📋</span> Sarcini prioritare ({fieldwork?.groups.length || 0} posturi)
              </h2>
              <span className="text-xs text-slate-400">
                Ordine vizită: {fieldwork?.visit_order.join(" → ") || "N-PT-0012"}
              </span>
            </div>

            {fieldwork?.groups.map((group) => (
              <div
                key={group.pt_id}
                className="bg-slate-900 border border-slate-800 rounded-xl p-4 shadow-sm space-y-3"
              >
                <div className="flex items-center justify-between border-b border-slate-800 pb-2">
                  <div className="flex items-center space-x-2">
                    <span className="text-base">⚡</span>
                    <span className="font-bold text-indigo-400">{group.pt_id}</span>
                  </div>
                  <span className="text-xs font-mono px-2 py-0.5 rounded bg-indigo-500/20 text-indigo-300 border border-indigo-500/30">
                    Prioritate: {group.priority.toFixed(1)}
                  </span>
                </div>

                <div className="space-y-2">
                  {group.tasks.map((task: FieldTask) => {
                    const taskLat = task.geom.coordinates[1];
                    const taskLon = task.geom.coordinates[0];
                    const navUrl = `https://www.google.com/maps/dir/?api=1&destination=${taskLat},${taskLon}`;
                    const dist = distanceInMeters(coords[0], coords[1], taskLon, taskLat);

                    return (
                      <div
                        key={task.discrepancy_id}
                        className="bg-slate-950/80 border border-slate-800/80 rounded-lg p-3 space-y-2"
                      >
                        <div className="flex items-start justify-between">
                          <div>
                            <div className="flex items-center space-x-2">
                              <span className="text-xs font-mono font-bold text-white">
                                {task.discrepancy_id}
                              </span>
                              <span className="text-[10px] px-1.5 py-0.5 rounded uppercase font-semibold bg-red-500/20 text-red-300 border border-red-500/30">
                                {task.kind}
                              </span>
                            </div>
                            <p className="text-xs text-slate-300 font-mono mt-0.5">
                              Activ: {task.asset_id}
                            </p>
                          </div>
                          <span className="text-xs text-emerald-400 font-mono font-medium">
                            ~{dist} m
                          </span>
                        </div>

                        {/* ACTION BUTTONS */}
                        <div className="flex flex-wrap items-center gap-2 pt-1 border-t border-slate-900">
                          <a
                            href={navUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="px-2.5 py-1.5 bg-blue-600 hover:bg-blue-500 text-white rounded text-xs font-semibold flex items-center gap-1.5 shadow-sm transition-colors"
                          >
                            <span>🧭</span> Navighează Maps
                          </a>
                          <button
                            onClick={() => handleTraceAsset(task.asset_id)}
                            className="px-2.5 py-1.5 bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 rounded text-xs font-semibold flex items-center gap-1.5 transition-colors"
                          >
                            <span>🔍</span> Trace PT
                          </button>
                          <button
                            onClick={() => {
                              setSelectedAssetId(task.asset_id);
                              setActiveTab("photo");
                            }}
                            className="px-2.5 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded text-xs font-semibold flex items-center gap-1.5 shadow-sm transition-colors"
                          >
                            <span>📷</span> Raport Foto
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        )}

        {/* TAB 2: NEARBY ASSETS (ACTIVE APROPIATE) */}
        {activeTab === "nearby" && (
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-slate-200 uppercase tracking-wider flex items-center gap-2">
                <span>📍</span> Active în raza ta ({nearbyAssets.length})
              </h2>
              <span className="text-xs text-slate-400">Sortate după proximitate</span>
            </div>

            <div className="space-y-2">
              {nearbyAssets.map((asset) => (
                <div
                  key={asset.id}
                  className="bg-slate-900 border border-slate-800 rounded-lg p-3 flex items-center justify-between hover:border-slate-700 transition-colors"
                >
                  <div className="space-y-1">
                    <div className="flex items-center space-x-2">
                      <span className="font-mono text-xs font-bold text-indigo-400">
                        {asset.id}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.2 rounded font-medium bg-slate-800 text-slate-300">
                        {asset.kind}
                      </span>
                      <span className="text-[10px] px-1.5 py-0.2 rounded font-medium bg-amber-500/20 text-amber-300">
                        {asset.voltage}
                      </span>
                    </div>
                    {asset.name && (
                      <p className="text-xs text-slate-300 truncate max-w-[200px]">
                        {asset.name}
                      </p>
                    )}
                  </div>

                  <div className="flex items-center space-x-3">
                    <span className="font-mono text-xs font-semibold text-emerald-400">
                      {asset.distance_m} m
                    </span>
                    <button
                      onClick={() => handleTraceAsset(asset.id)}
                      className="p-1.5 bg-slate-800 hover:bg-slate-700 rounded text-slate-300 text-xs"
                      title="Calculează trace"
                    >
                      🔍
                    </button>
                    <button
                      onClick={() => {
                        setSelectedAssetId(asset.id);
                        setActiveTab("photo");
                      }}
                      className="p-1.5 bg-emerald-600 hover:bg-emerald-500 rounded text-white text-xs"
                      title="Adaugă poză"
                    >
                      📷
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* TAB 3: TRACE & CANDIDATES */}
        {activeTab === "trace" && (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <span>⚡</span> Traseu Rețea & Navigație Alimentare
            </h2>

            {activeTrace ? (
              <div className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4 shadow-sm">
                <div className="flex items-center justify-between border-b border-slate-800 pb-3">
                  <div>
                    <span className="text-xs text-slate-400">Activ selectat</span>
                    <p className="font-mono font-bold text-white text-sm">
                      {activeTrace.asset_id}
                    </p>
                  </div>
                  <div className="text-right">
                    <span className="text-xs text-slate-400">Post alimentare</span>
                    <p className="font-mono font-bold text-indigo-400 text-sm">
                      {activeTrace.pt_id}
                    </p>
                  </div>
                </div>

                {/* METRICS ROW */}
                <div className="grid grid-cols-2 gap-2 text-center">
                  <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800">
                    <span className="text-[11px] text-slate-400">Lungime Traseu</span>
                    <p className="text-sm font-mono font-bold text-slate-200">
                      {activeTrace.length_m.toFixed(1)} m
                    </p>
                  </div>
                  <div className="bg-slate-950 p-2.5 rounded-lg border border-slate-800">
                    <span className="text-[11px] text-slate-400">Încredere Topologie</span>
                    <p
                      className={`text-sm font-mono font-bold ${
                        activeTrace.path_trust >= 75
                          ? "text-emerald-400"
                          : activeTrace.path_trust >= 50
                          ? "text-amber-400"
                          : "text-red-400"
                      }`}
                    >
                      {activeTrace.path_trust.toFixed(1)}%
                    </p>
                  </div>
                </div>

                {/* PATH STEPS */}
                <div>
                  <span className="text-xs text-slate-400 mb-1 block">Succesiune noduri:</span>
                  <div className="flex flex-wrap gap-1 bg-slate-950 p-2 rounded-lg border border-slate-800 text-[11px] font-mono">
                    {activeTrace.path.map((step, idx) => (
                      <span key={idx} className="flex items-center gap-1 text-slate-300">
                        <span className={step.startsWith("N-PT") ? "text-indigo-400 font-bold" : ""}>
                          {step}
                        </span>
                        {idx < activeTrace.path.length - 1 && (
                          <span className="text-slate-600">→</span>
                        )}
                      </span>
                    ))}
                  </div>
                </div>

                {/* NAVIGATION TO FEEDING PT */}
                {activeTrace.nav_url && (
                  <a
                    href={activeTrace.nav_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="w-full py-2 bg-blue-600 hover:bg-blue-500 text-white rounded-lg text-xs font-semibold flex items-center justify-center gap-2 shadow transition-colors"
                  >
                    <span>🧭</span> Navighează la PT-ul actual ({activeTrace.pt_id})
                  </a>
                )}

                {/* LOW TRUST CANDIDATES */}
                {activeTrace.candidates && activeTrace.candidates.length > 0 && (
                  <div className="bg-red-500/10 border border-red-500/30 rounded-lg p-3 space-y-2">
                    <span className="text-xs font-semibold text-red-300 flex items-center gap-1.5">
                      <span>⚠️</span> Încredere scăzută ({activeTrace.path_trust}%). Posturi
                      alternative suspecte:
                    </span>
                    {activeTrace.candidates.map((cand) => (
                      <div
                        key={cand.pt_id}
                        className="bg-slate-950 p-2 rounded border border-red-500/20 flex items-center justify-between text-xs"
                      >
                        <div>
                          <p className="font-mono font-bold text-indigo-300">
                            #{cand.rank} {cand.pt_id}
                          </p>
                          <p className="text-[11px] text-slate-400">{cand.reasons.join(", ")}</p>
                        </div>
                        {cand.nav_url && (
                          <a
                            href={cand.nav_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="px-2 py-1 bg-blue-700 hover:bg-blue-600 text-white rounded text-[11px] font-medium"
                          >
                            Navighează
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="text-center py-12 text-slate-500 text-sm">
                Selectează un activ din lista de sarcini sau din apropiere pentru a calcula traseul.
              </div>
            )}
          </div>
        )}

        {/* TAB 4: PHOTO REPORT (RAPORT FOTO) */}
        {activeTab === "photo" && (
          <div className="space-y-4">
            <h2 className="text-sm font-semibold text-slate-200 uppercase tracking-wider flex items-center gap-2">
              <span>📷</span> Transmite Raport Foto din Teren
            </h2>

            {submitStatus && (
              <div
                className={`p-3 rounded-lg text-xs font-medium ${
                  submitStatus.id
                    ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                    : "bg-red-500/20 text-red-300 border border-red-500/40"
                }`}
              >
                {submitStatus.msg}
              </div>
            )}

            <form
              onSubmit={handleSubmitPhotoReport}
              className="bg-slate-900 border border-slate-800 rounded-xl p-4 space-y-4 shadow-sm"
            >
              {/* TARGET ASSET */}
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Activ Vizat (Asset ID)
                </label>
                <input
                  type="text"
                  value={selectedAssetId}
                  onChange={(e) => setSelectedAssetId(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs font-mono text-white focus:outline-none focus:border-indigo-500"
                  placeholder="ex: E-0451 sau N-P-0101"
                  required
                />
              </div>

              {/* CLAIM TYPE */}
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Tip Revendicare (Claim)
                </label>
                <select
                  value={claimType}
                  onChange={(e) =>
                    setClaimType(e.target.value as PhotoReportPayload["claim"])
                  }
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg px-3 py-2 text-xs text-white focus:outline-none focus:border-indigo-500"
                >
                  <option value="position">Poziție modificată / traseu decalat</option>
                  <option value="attribute">Atribut greșit (material, secțiune, tip)</option>
                  <option value="exists">Activ existent (lipsă din GIS)</option>
                  <option value="absent">Activ inexistent pe teren (fantomă în GIS)</option>
                  <option value="connectivity">Conectivitate schimbată (alt PT/firidă)</option>
                </select>
              </div>

              {/* PHOTO UPLOAD & CAMERA */}
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Fotografie constatare teren
                </label>
                <input
                  type="file"
                  accept="image/*"
                  capture="environment"
                  onChange={handleFileChange}
                  className="w-full text-xs text-slate-400 file:mr-3 file:py-1.5 file:px-3 file:rounded-lg file:border-0 file:text-xs file:font-semibold file:bg-indigo-600 file:text-white hover:file:bg-indigo-500 cursor-pointer"
                />

                {photoPreview && (
                  <div className="mt-2 rounded-lg overflow-hidden border border-slate-700 max-h-48 flex justify-center bg-black">
                    <img
                      src={photoPreview}
                      alt="Previzualizare teren"
                      className="object-contain h-48 w-full"
                    />
                  </div>
                )}
              </div>

              {/* COMPASS DIRECTION & ORIENTATION */}
              <div className="bg-slate-950/60 border border-slate-800 rounded-lg p-2.5 space-y-1.5">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-300 flex items-center gap-1.5">
                    <span>🧭</span> Azimut / Direcție Cameră
                  </span>
                  <span className="font-mono text-indigo-400 font-bold">
                    {compassHeading}° {hasDeviceOrientation ? "(senzor busolă activ)" : "(manual)"}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <input
                    type="range"
                    min="0"
                    max="359"
                    value={compassHeading}
                    onChange={(e) => setCompassHeading(Number(e.target.value))}
                    className="w-full accent-indigo-500 cursor-pointer"
                  />
                  <input
                    type="number"
                    min="0"
                    max="359"
                    value={compassHeading}
                    onChange={(e) => setCompassHeading(Number(e.target.value))}
                    className="w-16 bg-slate-900 border border-slate-700 rounded px-2 py-0.5 text-xs font-mono text-center text-white"
                  />
                </div>
              </div>

              {/* NOTES / SNIPPET */}
              <div>
                <label className="block text-xs font-medium text-slate-300 mb-1">
                  Observații / Descriere constatare
                </label>
                <textarea
                  rows={3}
                  value={reportNotes}
                  onChange={(e) => setReportNotes(e.target.value)}
                  className="w-full bg-slate-950 border border-slate-700 rounded-lg p-2.5 text-xs text-white focus:outline-none focus:border-indigo-500"
                  placeholder="Detaliază starea observată în teren..."
                  required
                />
              </div>

              {/* SUBMIT BUTTON */}
              <button
                type="submit"
                disabled={isSubmitting}
                className="w-full py-2.5 bg-emerald-600 hover:bg-emerald-500 disabled:bg-slate-700 text-white rounded-lg text-xs font-semibold shadow transition-colors flex items-center justify-center gap-2"
              >
                <span>🚀</span>
                {isSubmitting ? "Se transmite..." : "Trimite Raport Foto către Dispecerat"}
              </button>
            </form>
          </div>
        )}
      </main>

      {/* BOTTOM PWA NAVIGATION BAR */}
      <nav className="bg-slate-900 border-t border-slate-800 px-3 py-2 flex justify-around items-center">
        <button
          onClick={() => setActiveTab("tasks")}
          className={`flex flex-col items-center py-1 px-3 rounded-lg text-xs font-medium transition-colors ${
            activeTab === "tasks" ? "text-indigo-400 bg-indigo-500/10" : "text-slate-400 hover:text-white"
          }`}
        >
          <span className="text-base">📋</span>
          <span>Sarcini</span>
        </button>

        <button
          onClick={() => setActiveTab("nearby")}
          className={`flex flex-col items-center py-1 px-3 rounded-lg text-xs font-medium transition-colors ${
            activeTab === "nearby" ? "text-indigo-400 bg-indigo-500/10" : "text-slate-400 hover:text-white"
          }`}
        >
          <span className="text-base">📍</span>
          <span>Apropiere</span>
        </button>

        <button
          onClick={() => setActiveTab("trace")}
          className={`flex flex-col items-center py-1 px-3 rounded-lg text-xs font-medium transition-colors ${
            activeTab === "trace" ? "text-indigo-400 bg-indigo-500/10" : "text-slate-400 hover:text-white"
          }`}
        >
          <span className="text-base">⚡</span>
          <span>Trace</span>
        </button>

        <button
          onClick={() => setActiveTab("photo")}
          className={`flex flex-col items-center py-1 px-3 rounded-lg text-xs font-medium transition-colors ${
            activeTab === "photo" ? "text-indigo-400 bg-indigo-500/10" : "text-slate-400 hover:text-white"
          }`}
        >
          <span className="text-base">📷</span>
          <span>Foto</span>
        </button>
      </nav>
    </div>
  );
};
