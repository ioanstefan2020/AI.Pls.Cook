import React, { useState, useEffect } from "react";
import type { AssetImageryItem, StreetViewTarget } from "../api/types";

export interface ImageryViewerProps {
  assetId: string;
  imagery?: AssetImageryItem[];
  streetView?: StreetViewTarget | null;
  fallbackCoordinates?: [number, number]; // [lon, lat]
  streetViewMode?: "embed" | "link";
  mapsEmbedKey?: string | null;
}

type ViewerTab = "detection" | "street_level" | "street_view";

const DEFAULT_FALLBACK_ITEM: AssetImageryItem = {
  image_id: "mly:1234567890",
  thumb_url: "/api/imagery/mly:1234567890/thumb",
  bbox_px: [512, 140, 548, 700],
  label: "utility_pole",
  score: 0.82,
  captured_at: "2025-08-14T09:12:03Z",
  compass_deg: 83.4,
  attribution: "Mapillary contributors, CC BY-SA 4.0",
  link: "https://www.mapillary.com/app/?pKey=1234567890",
};

export const ImageryViewer: React.FC<ImageryViewerProps> = ({
  assetId,
  imagery,
  streetView,
  fallbackCoordinates,
  streetViewMode = "link",
  mapsEmbedKey = null,
}) => {
  // No photo near this asset: say so instead of showing a made-up detection.
  const hasImagery = Boolean(imagery && imagery.length > 0);
  const items = hasImagery ? (imagery as AssetImageryItem[]) : [DEFAULT_FALLBACK_ITEM];
  const [activeTab, setActiveTab] = useState<ViewerTab>("detection");
  const [currentIndex, setCurrentIndex] = useState<number>(0);
  const [imgError, setImgError] = useState<boolean>(false);
  const [zoomed, setZoomed] = useState<boolean>(false);

  useEffect(() => {
    setCurrentIndex(0);
    setImgError(false);
    setZoomed(false);
  }, [assetId, imagery]);

  const safeIndex = Math.min(currentIndex, Math.max(0, items.length - 1));
  const currentItem = items[safeIndex] || DEFAULT_FALLBACK_ITEM;
  const [x0, y0, x1, y1] = currentItem.bbox_px || [512, 140, 548, 700];
  const boxWidth = Math.max(4, x1 - x0);
  const boxHeight = Math.max(4, y1 - y0);
  const scorePct = Math.round((currentItem.score ?? 0) * 100);
  const formattedDate = currentItem.captured_at
    ? currentItem.captured_at.slice(0, 10)
    : "—";

  const mapillaryUrl =
    currentItem.link ||
    `https://www.mapillary.com/app/?pKey=${currentItem.image_id.replace("mly:", "")}`;

  const lat =
    streetView?.lat ??
    (fallbackCoordinates ? fallbackCoordinates[1] : 44.28051);
  const lon =
    streetView?.lon ??
    (fallbackCoordinates ? fallbackCoordinates[0] : 26.06512);
  const heading = streetView?.heading ?? 86;
  const pitch = streetView?.pitch ?? 5;
  const fov = streetView?.fov ?? 70;

  const streetViewLinkUrl = `https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=${lat},${lon}&heading=${heading}`;
  const canEmbedStreetView =
    streetViewMode === "embed" && Boolean(mapsEmbedKey);
  const streetViewEmbedUrl = canEmbedStreetView
    ? `https://www.google.com/maps/embed/v1/streetview?key=${encodeURIComponent(
        mapsEmbedKey as string
      )}&location=${lat},${lon}&heading=${heading}&pitch=${pitch}&fov=${fov}`
    : "";

  const handlePrev = () => {
    setImgError(false);
    setCurrentIndex((prev) => (prev - 1 + items.length) % items.length);
  };

  const handleNext = () => {
    setImgError(false);
    setCurrentIndex((prev) => (prev + 1) % items.length);
  };

  return (
    <div
      data-testid="imagery-viewer"
      className="bg-[#F5F5F7] rounded-2xl p-4 border border-[#E5E5EA] space-y-3 text-[#1D1D1F]"
    >
      {/* HEADER + SEGMENTED TAB BAR */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="text-sm font-medium text-[#6E6E73]">
          Imagini &amp; Detecție Optică
        </span>
        <div
          role="tablist"
          aria-label="Mod vizualizare imagini"
          className="inline-flex rounded-full bg-white p-1 border border-[#E5E5EA] text-xs font-medium"
        >
          <button
            type="button"
            onClick={() => setActiveTab("detection")}
            className={`px-3 py-1 rounded-full transition-colors ${
              activeTab === "detection"
                ? "bg-[#1D1D1F] text-white"
                : "text-[#6E6E73] hover:text-[#1D1D1F]"
            }`}
          >
            Detecție AI
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("street_level")}
            className={`px-3 py-1 rounded-full transition-colors ${
              activeTab === "street_level"
                ? "bg-[#1D1D1F] text-white"
                : "text-[#6E6E73] hover:text-[#1D1D1F]"
            }`}
          >
            Street-level
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("street_view")}
            className={`px-3 py-1 rounded-full transition-colors ${
              activeTab === "street_view"
                ? "bg-[#1D1D1F] text-white"
                : "text-[#6E6E73] hover:text-[#1D1D1F]"
            }`}
          >
            Street View
          </button>
        </div>
      </div>

      {activeTab !== "street_view" && !hasImagery && (
        <div
          data-testid="imagery-empty"
          className="p-6 rounded-xl bg-white border border-[#E5E5EA] text-center text-sm text-[#6E6E73]"
        >
          Nicio fotografie de stradă în apropierea acestui element. Fără imagini, sistemul nu
          poate confirma sau infirma existența lui. Încearcă tabul Street View.
        </div>
      )}

      {/* TAB 1: DETECTION */}
      {activeTab === "detection" && hasImagery && (
        <div className="space-y-3">
          {/* 16:12 (1024x768) THUMBNAIL + SVG BOUNDING BOX OVERLAY */}
          <div className="relative w-full aspect-[4/3] rounded-xl overflow-hidden bg-[#1D1D1F] border border-[#E5E5EA]">
            {!imgError && (
              <img
                src={currentItem.thumb_url}
                alt={`Detecție ${currentItem.label} (${assetId})`}
                onError={() => setImgError(true)}
                className="w-full h-full object-cover"
              />
            )}

            {/* Stylised offline street-scene backdrop when image file is not on disk */}
            {imgError && (
              <svg
                viewBox="0 0 1024 768"
                className="w-full h-full"
                aria-hidden="true"
              >
                <defs>
                  <linearGradient id="skyGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="0%" stopColor="#1E293B" />
                    <stop offset="65%" stopColor="#334155" />
                    <stop offset="100%" stopColor="#475569" />
                  </linearGradient>
                </defs>
                <rect width="1024" height="500" fill="url(#skyGrad)" />
                <rect y="500" width="1024" height="268" fill="#1E242B" />
                <polygon points="180,768 460,500 564,500 844,768" fill="#2A303C" />
                {/* Stylised pole silhouette aligned with bbox */}
                <rect
                  x={(x0 + x1) / 2 - 8}
                  y={y0 + 10}
                  width="16"
                  height={Math.max(40, boxHeight - 20)}
                  fill="#94A3B8"
                  rx="3"
                />
                <rect
                  x={(x0 + x1) / 2 - 42}
                  y={y0 + 28}
                  width="84"
                  height="8"
                  fill="#CBD5E1"
                  rx="2"
                />
              </svg>
            )}

            {/* SVG Bounding Box Overlay */}
            <svg
              viewBox="0 0 1024 768"
              data-testid="detection-bbox-svg"
              className="absolute inset-0 w-full h-full pointer-events-none"
            >
              <rect
                data-testid="detection-bbox-rect"
                x={x0}
                y={y0}
                width={boxWidth}
                height={boxHeight}
                fill="rgba(0, 113, 227, 0.16)"
                stroke="#0071E3"
                strokeWidth="5"
                rx="6"
              />
            </svg>

            {/* Floating top-left pill with label + score */}
            <div className="absolute top-2.5 left-2.5 px-2.5 py-1 rounded-full bg-black/75 backdrop-blur-md text-white text-xs font-medium flex items-center gap-1.5">
              <span className="w-2 h-2 rounded-full bg-[#0071E3]" />
              <span>{currentItem.label}</span>
              <span className="text-white/80">&bull;</span>
              <span className="font-semibold">{scorePct}%</span>
            </div>

            {/* Prev / Next Navigation Bar */}
            <div className="absolute bottom-2.5 inset-x-2.5 flex items-center justify-between">
              <button
                type="button"
                aria-label="Imaginea anterioară"
                disabled={items.length <= 1}
                onClick={handlePrev}
                className="px-2.5 py-1 rounded-full bg-white/90 hover:bg-white disabled:opacity-50 text-[#1D1D1F] text-xs font-medium shadow-xs transition-colors"
              >
                ◀ Anterior
              </button>
              <span className="px-2.5 py-1 rounded-full bg-black/70 text-white text-xs font-mono">
                {safeIndex + 1} / {items.length}
              </span>
              <button
                type="button"
                aria-label="Imaginea următoare"
                disabled={items.length <= 1}
                onClick={handleNext}
                className="px-2.5 py-1 rounded-full bg-white/90 hover:bg-white disabled:opacity-50 text-[#1D1D1F] text-xs font-medium shadow-xs transition-colors"
              >
                Următor ▶
              </button>
            </div>
          </div>

          {/* METADATA BADGES GRID */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E5EA]">
              <div className="text-[#86868B]">Etichetă</div>
              <div className="font-mono font-semibold text-[#1D1D1F] mt-0.5 truncate">
                {currentItem.label}
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E5EA]">
              <div className="text-[#86868B]">Scor</div>
              <div className="font-semibold text-[#1D1D1F] mt-0.5">
                {scorePct}%
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E5EA]">
              <div className="text-[#86868B]">Data</div>
              <div className="font-medium text-[#1D1D1F] mt-0.5">
                {formattedDate}
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E5EA]">
              <div className="text-[#86868B]">Azimut</div>
              <div className="font-medium text-[#1D1D1F] mt-0.5">
                {currentItem.compass_deg}°
              </div>
            </div>
          </div>

          {/* MAPILLARY ATTRIBUTION & LINK */}
          <div className="flex flex-wrap items-center justify-between gap-2 pt-1 text-xs text-[#6E6E73]">
            <div className="flex items-center gap-1.5">
              <span className="px-2 py-0.5 rounded-md bg-[#05CB63]/15 text-[#048A43] font-semibold">
                Mapillary
              </span>
              <span>
                {currentItem.attribution || "Mapillary contributors, CC BY-SA 4.0"}
              </span>
            </div>
            <a
              href={mapillaryUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-[#0071E3] hover:underline"
            >
              Deschide în Mapillary ↗
            </a>
          </div>
        </div>
      )}

      {/* TAB 2: STREET-LEVEL (MAPILLARY INTERACTIVE) */}
      {activeTab === "street_level" && hasImagery && (
        <div className="space-y-3">
          <div className="relative w-full aspect-[4/3] rounded-xl overflow-hidden bg-[#1D1D1F] border border-[#E5E5EA]">
            <div
              className={`w-full h-full transition-transform duration-300 ${
                zoomed ? "scale-125" : "scale-100"
              }`}
            >
              {!imgError ? (
                <img
                  src={currentItem.thumb_url}
                  alt={`Cadru stradal ${currentItem.image_id}`}
                  onError={() => setImgError(true)}
                  className="w-full h-full object-cover"
                />
              ) : (
                <div className="w-full h-full flex flex-col items-center justify-center text-white/80 text-xs p-4 text-center">
                  <span className="font-mono text-sm font-semibold text-white mb-1">
                    {currentItem.image_id}
                  </span>
                  <span>Cadru stradal Mapillary ({currentItem.compass_deg}°)</span>
                </div>
              )}
            </div>

            <div className="absolute top-2.5 left-2.5 px-2.5 py-1 rounded-full bg-black/75 text-white text-xs font-mono">
              {currentItem.image_id} &bull; {currentItem.compass_deg}°
            </div>

            <button
              type="button"
              onClick={() => setZoomed((z) => !z)}
              className="absolute top-2.5 right-2.5 px-2.5 py-1 rounded-full bg-white/90 hover:bg-white text-[#1D1D1F] text-xs font-medium shadow-xs"
            >
              Zoom {zoomed ? "1.75x" : "1x"}
            </button>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-[#6E6E73]">
            <span>
              {currentItem.attribution || "Mapillary contributors, CC BY-SA 4.0"}
            </span>
            <a
              href={mapillaryUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-[#0071E3] hover:underline"
            >
              Deschide în Mapillary ↗
            </a>
          </div>
        </div>
      )}

      {/* TAB 3: GOOGLE STREET VIEW (EMBED OR LINK FALLBACK) */}
      {activeTab === "street_view" && (
        <div className="space-y-3">
          {canEmbedStreetView ? (
            <div className="space-y-2.5">
              <iframe
                data-testid="streetview-embed-iframe"
                title="Google Street View"
                src={streetViewEmbedUrl}
                className="w-full h-56 rounded-xl border border-[#E5E5EA]"
                allowFullScreen
                loading="lazy"
                referrerPolicy="no-referrer-when-downgrade"
              />
              <div className="flex items-center justify-between text-xs text-[#6E6E73]">
                <span>
                  {lat.toFixed(5)}, {lon.toFixed(5)} &bull; {heading}°
                </span>
                <a
                  href={streetViewLinkUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="font-medium text-[#0071E3] hover:underline"
                >
                  Open Street View ↗
                </a>
              </div>
            </div>
          ) : (
            <div className="p-4 rounded-xl bg-white border border-[#E5E5EA] space-y-3 text-sm">
              <div className="flex items-center justify-between text-xs text-[#6E6E73]">
                <span>Coordonate panoramă</span>
                <span className="font-mono font-medium text-[#1D1D1F]">
                  {lat.toFixed(5)}, {lon.toFixed(5)}
                </span>
              </div>
              <div className="flex items-center justify-between text-xs text-[#6E6E73] border-t border-[#E5E5EA] pt-2">
                <span>Azimut cameră</span>
                <span className="font-mono font-medium text-[#1D1D1F]">
                  {heading}°
                </span>
              </div>
              <a
                href={streetViewLinkUrl}
                target="_blank"
                rel="noopener noreferrer"
                className="w-full py-2.5 px-4 rounded-full bg-[#1D1D1F] hover:bg-[#333336] text-white text-xs font-medium flex items-center justify-center transition-colors"
              >
                Open Street View ↗
              </a>
            </div>
          )}
        </div>
      )}
    </div>
  );
};
