import React, { useState, useEffect } from "react";
import { getRoute } from "../../api/client";
import type { RouteResponse } from "../../api/types";

export interface RouteControlProps {
  assetId: string;
  activeRoute?: RouteResponse | null;
  onRouteLoaded?: (route: RouteResponse | null) => void;
}

function getBrowserCoordinates(timeoutMs = 1200): Promise<[number, number] | undefined> {
  return new Promise((resolve) => {
    if (typeof navigator === "undefined" || !navigator.geolocation?.getCurrentPosition) {
      resolve(undefined);
      return;
    }

    let settled = false;
    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        resolve(undefined);
      }
    }, timeoutMs);

    try {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          if (!settled) {
            settled = true;
            clearTimeout(timer);
            resolve([pos.coords.longitude, pos.coords.latitude]);
          }
        },
        () => {
          if (!settled) {
            settled = true;
            clearTimeout(timer);
            resolve(undefined);
          }
        },
        { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 60000 }
      );
    } catch {
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        resolve(undefined);
      }
    }
  });
}

export const RouteControl: React.FC<RouteControlProps> = ({
  assetId,
  activeRoute,
  onRouteLoaded,
}) => {
  const [route, setRoute] = useState<RouteResponse | null>(activeRoute ?? null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setRoute(activeRoute ?? null);
    setError(null);
  }, [assetId]);

  useEffect(() => {
    if (activeRoute !== undefined) {
      setRoute(activeRoute);
    }
  }, [activeRoute]);

  const handleGoThere = async () => {
    setLoading(true);
    setError(null);
    try {
      const coords = await getBrowserCoordinates(1200);
      const data = await getRoute(assetId, coords);
      setRoute(data);
      onRouteLoaded?.(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Eroare la calcularea rutei");
    } finally {
      setLoading(false);
    }
  };

  const handleClear = () => {
    setRoute(null);
    onRouteLoaded?.(null);
  };

  const formattedDistance =
    route != null
      ? route.distance_m >= 1000
        ? `${(route.distance_m / 1000).toFixed(2)} km (${route.distance_m} m)`
        : `${Math.round(route.distance_m)} m`
      : "";

  const formattedDuration =
    route != null
      ? route.duration_s != null
        ? `${Math.max(1, Math.round(route.duration_s / 60))} min (${route.duration_s} s)`
        : "Linie dreaptă (fallback)"
      : "";

  return (
    <div className="space-y-2.5" data-testid="route-control">
      <div className="flex items-center gap-2">
        <button
          type="button"
          onClick={handleGoThere}
          disabled={loading}
          className="w-full py-3 px-5 rounded-full bg-[#0071E3] hover:bg-[#0077ED] disabled:opacity-60 text-white text-sm font-medium flex items-center justify-center gap-2 shadow-xs transition-all"
        >
          <span>🧭</span>
          <span>{loading ? "Se calculează ruta..." : "Mergi acolo (Go there)"}</span>
        </button>
      </div>

      {error && (
        <div className="p-3 rounded-xl bg-[#FDEDEC] text-[#C0392B] text-xs font-medium">
          {error}
        </div>
      )}

      {route && (
        <div className="p-4 rounded-2xl bg-[#F5F5F7] border border-[#E5E5EA] space-y-3 text-sm text-[#1D1D1F]">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider px-2.5 py-0.5 rounded-full bg-white border border-[#E5E5EA] text-[#0071E3]">
                {route.router.toUpperCase()}
              </span>
              <span className="text-xs text-[#6E6E73]">
                Acces drum: {route.access_distance_m} m
              </span>
            </div>
            <button
              type="button"
              onClick={handleClear}
              className="text-xs text-[#6E6E73] hover:text-[#1D1D1F] underline"
            >
              Ascunde ruta
            </button>
          </div>

          <div className="grid grid-cols-2 gap-2.5">
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E5EA]">
              <div className="text-[11px] uppercase tracking-wider text-[#86868B]">
                Distanță
              </div>
              <div
                className="text-base font-semibold text-[#1D1D1F] mt-0.5"
                title={`${route.distance_m} m`}
              >
                {formattedDistance}
              </div>
            </div>
            <div className="p-2.5 rounded-xl bg-white border border-[#E5E5EA]">
              <div className="text-[11px] uppercase tracking-wider text-[#86868B]">
                Durată estimată
              </div>
              <div className="text-base font-semibold text-[#1D1D1F] mt-0.5">
                {formattedDuration}
              </div>
            </div>
          </div>

          <a
            href={route.nav_url}
            target="_blank"
            rel="noopener noreferrer"
            className="w-full py-2.5 px-4 rounded-xl bg-white hover:bg-[#EBEBED] border border-[#D2D2D7] text-[#0071E3] text-xs font-semibold flex items-center justify-center gap-1.5 transition-colors"
          >
            <span>Open in Google Maps ↗</span>
          </a>
        </div>
      )}
    </div>
  );
};
