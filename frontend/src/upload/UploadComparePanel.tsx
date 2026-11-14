import React, { useEffect, useRef, useState } from "react";
import {
  activateGisDataset,
  getDiscrepancies,
  getGisDatasets,
  uploadGisDataset,
} from "../api/client";
import type {
  Discrepancy,
  GisActivateResponse,
  GisDatasetItem,
  GisUploadResponse,
} from "../api/types";
import { COMPARE_KINDS, CompareKind, DIFF_KIND_COLORS } from "./DiffLayer";

const MAX_BYTES = 50 * 1024 * 1024;
const ACCEPTED = [".kmz", ".kml", ".geojson"];
type Role = "legacy" | "observed" | "reference";

export const DIFF_KIND_LABELS: Record<CompareKind, string> = {
  missing_in_gis: "Lipsă în GIS",
  ghost_in_gis: "Fantomă în GIS",
  moved: "Mutate",
  attribute_mismatch: "Atribute diferite",
};

interface UploadComparePanelProps {
  isOpen: boolean;
  onClose: () => void;
  visibleKinds: string[];
  onToggleKind: (kind: CompareKind) => void;
  onDiscrepanciesChange: (items: Discrepancy[]) => void;
  onOpenReview: (kinds: string[]) => void;
}

export function validateGisFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (!ACCEPTED.some((ext) => name.endsWith(ext))) {
    return "Format neacceptat. Folosește .kmz, .kml sau .geojson.";
  }
  if (file.size > MAX_BYTES) return "Fișier peste 50 MB.";
  return null;
}

export const UploadComparePanel: React.FC<UploadComparePanelProps> = ({
  isOpen,
  onClose,
  visibleKinds,
  onToggleKind,
  onDiscrepanciesChange,
  onOpenReview,
}) => {
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [role, setRole] = useState<Role>("legacy");
  const [uploading, setUploading] = useState(false);
  const [uploadResult, setUploadResult] = useState<GisUploadResponse | null>(null);
  const [datasets, setDatasets] = useState<GisDatasetItem[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [activating, setActivating] = useState<string | null>(null);
  const [activateResult, setActivateResult] = useState<GisActivateResponse | null>(null);
  const [diffs, setDiffs] = useState<Discrepancy[]>([]);
  const [dragOver, setDragOver] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const onDiscRef = useRef(onDiscrepanciesChange);
  onDiscRef.current = onDiscrepanciesChange;

  async function loadDiscrepancies() {
    try {
      const res = await getDiscrepancies();
      const items = res.items.filter(
        (d) => (COMPARE_KINDS as string[]).includes(d.kind) && d.status === "open"
      );
      setDiffs(items);
      onDiscRef.current(items);
    } catch (err) {
      console.error("Failed to load discrepancies", err);
    }
  }

  useEffect(() => {
    if (!isOpen) return;
    getGisDatasets()
      .then((res) => {
        setDatasets(res.items);
        setActiveId(res.active);
      })
      .catch((err) => console.error("Failed to load datasets", err));
    loadDiscrepancies();
  }, [isOpen]);

  if (!isOpen) return null;

  const pickFile = (f: File | undefined) => {
    if (!f) return;
    setUploadResult(null);
    const err = validateGisFile(f);
    setFileError(err);
    setFile(err ? null : f);
  };

  const handleUpload = async () => {
    if (!file) return;
    setUploading(true);
    try {
      const res = await uploadGisDataset(file, undefined, role);
      setUploadResult(res);
      setDatasets((prev) =>
        prev.some((d) => d.dataset_id === res.dataset_id)
          ? prev
          : [
              ...prev,
              {
                dataset_id: res.dataset_id,
                name: res.name,
                role,
                n_nodes: res.n_nodes,
                n_edges: res.n_edges,
                uploaded_at: new Date().toISOString(),
                source_file: file.name,
              },
            ]
      );
    } catch (err) {
      setFileError("Încărcarea a eșuat.");
    } finally {
      setUploading(false);
    }
  };

  const handleActivate = async (id: string) => {
    setActivating(id);
    try {
      const res = await activateGisDataset(id);
      setActiveId(res.active);
      setActivateResult(res);
      await loadDiscrepancies();
    } finally {
      setActivating(null);
    }
  };

  const counts = COMPARE_KINDS.map((k) => ({
    kind: k,
    n: diffs.filter((d) => d.kind === k).length,
  }));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/25 backdrop-blur-md p-4 font-sans text-[#1D1D1F]">
      <div className="bg-white border border-[#E5E5EA] rounded-[28px] w-full max-w-3xl max-h-[88vh] flex flex-col shadow-[0_20px_50px_rgba(0,0,0,0.08)] overflow-hidden">
        <div className="px-7 py-5 border-b border-[#E5E5EA] flex items-center justify-between">
          <h2 className="text-2xl font-semibold tracking-tight">Încarcă &amp; compară</h2>
          <button
            onClick={onClose}
            aria-label="Închide"
            className="w-9 h-9 flex items-center justify-center text-[#86868B] hover:text-[#1D1D1F] rounded-full hover:bg-[#F5F5F7] text-xl leading-none transition-colors"
          >
            &times;
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-7 space-y-6">
          {/* UPLOAD */}
          <section className="space-y-3">
            <div
              onClick={() => inputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragOver(true);
              }}
              onDragLeave={() => setDragOver(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragOver(false);
                pickFile(e.dataTransfer.files?.[0]);
              }}
              className={`cursor-pointer rounded-[24px] border-2 border-dashed p-8 text-center transition-colors ${
                dragOver ? "border-[#0071E3] bg-[#0071E3]/5" : "border-[#D2D2D7] bg-[#F5F5F7]"
              }`}
            >
              <div className="text-base font-medium">
                {file ? file.name : "Trage fișierul aici sau alege"}
              </div>
              <div className="text-sm text-[#6E6E73] mt-1">.kmz · .kml · .geojson · max 50 MB</div>
              <input
                ref={inputRef}
                data-testid="gis-file-input"
                type="file"
                accept={ACCEPTED.join(",")}
                className="hidden"
                onChange={(e) => pickFile(e.target.files?.[0])}
              />
            </div>
            {fileError && (
              <div className="p-3 rounded-2xl bg-[#FDEDEC] text-sm text-[#C0392B] font-medium">
                {fileError}
              </div>
            )}
            <div className="flex items-center gap-3">
              <select
                aria-label="Rol"
                value={role}
                onChange={(e) => setRole(e.target.value as Role)}
                className="bg-white border border-[#E5E5EA] rounded-full px-4 py-2 text-sm font-medium focus:outline-none"
              >
                <option value="legacy">GIS existent</option>
                <option value="observed">Observat</option>
                <option value="reference">Referință</option>
              </select>
              <button
                disabled={!file || uploading}
                onClick={handleUpload}
                className="px-5 py-2 rounded-full bg-[#1D1D1F] hover:bg-[#333336] disabled:opacity-40 text-white text-sm font-medium transition-colors"
              >
                Încarcă
              </button>
            </div>
            {uploadResult && (
              <div className="p-4 rounded-2xl bg-[#EAF7EE] text-sm text-[#1D8348] space-y-1">
                <div className="font-medium">{`${uploadResult.n_nodes} noduri · ${uploadResult.n_edges} tronsoane`}</div>
                {uploadResult.warnings.map((w) => (
                  <div key={w} className="text-[#B45309]">
                    {w}
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* DATASETS */}
          <section className="space-y-2">
            <h3 className="text-sm font-medium text-[#6E6E73]">Seturi GIS</h3>
            <div className="rounded-[24px] border border-[#E5E5EA] divide-y divide-[#E5E5EA]">
              {datasets.map((ds) => (
                <div key={ds.dataset_id} className="px-5 py-3.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-base font-medium truncate">{ds.name}</div>
                    <div className="text-xs text-[#6E6E73]">
                      {ds.role} · {ds.n_nodes} noduri · {ds.n_edges} tronsoane
                    </div>
                  </div>
                  {ds.dataset_id === activeId ? (
                    <span className="px-3 py-1 rounded-full text-xs font-medium bg-[#EAF7EE] text-[#1D8348]">
                      Activ
                    </span>
                  ) : (
                    <button
                      disabled={activating !== null}
                      onClick={() => handleActivate(ds.dataset_id)}
                      className="px-4 py-1.5 rounded-full bg-[#F5F5F7] hover:bg-[#EBEBED] text-sm font-medium transition-colors"
                    >
                      Activează
                    </button>
                  )}
                </div>
              ))}
            </div>
            {activateResult && (
              <div className="p-3 rounded-2xl bg-[#F5F5F7] text-sm">
                {`${activateResult.open_discrepancies} discrepanțe deschise · rebuild ${activateResult.rebuild_ms} ms`}
              </div>
            )}
          </section>

          {/* DIFF SUMMARY */}
          <section className="space-y-3">
            <h3 className="text-sm font-medium text-[#6E6E73]">GIS vs detecții</h3>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              {counts.map(({ kind, n }) => {
                const on = visibleKinds.includes(kind);
                return (
                  <button
                    key={kind}
                    data-testid={`diff-chip-${kind}`}
                    aria-pressed={on}
                    onClick={() => onToggleKind(kind)}
                    className={`rounded-[20px] border p-3.5 text-left transition-all ${
                      on ? "bg-white border-[#D2D2D7]" : "bg-[#F5F5F7] border-transparent opacity-50"
                    }`}
                  >
                    <div className="flex items-center gap-2 text-sm">
                      <span
                        className="w-2.5 h-2.5 rounded-full"
                        style={{ background: DIFF_KIND_COLORS[kind] }}
                      />
                      {DIFF_KIND_LABELS[kind]}
                    </div>
                    <div
                      data-testid={`diff-count-${kind}`}
                      className="text-2xl font-semibold mt-1"
                      style={{ color: DIFF_KIND_COLORS[kind] }}
                    >
                      {n}
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        </div>

        <div className="px-7 py-4 border-t border-[#E5E5EA] flex justify-end">
          <button
            onClick={() => onOpenReview(visibleKinds)}
            className="px-5 py-2.5 rounded-full bg-[#1D1D1F] hover:bg-[#333336] text-white text-sm font-medium transition-colors"
          >
            Vezi în coada de revizuire
          </button>
        </div>
      </div>
    </div>
  );
};
