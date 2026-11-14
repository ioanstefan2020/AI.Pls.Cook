import type { StyleSpecification } from "maplibre-gl";
import type { TrustBand } from "../api/types";

export type BasemapMode = "streets" | "satellite" | "blank";

export function scoreToBand(score?: number | null, coverage?: number | null): TrustBand {
  if (score == null || (coverage != null && coverage <= 0)) return "grey";
  if (score >= 80) return "green";
  if (score > 50) return "amber";
  return "red";
}

export const BASEMAP_STYLES: Record<BasemapMode, StyleSpecification> = {
  streets: {
    version: 8,
    sources: {
      osm: {
        type: "raster",
        tiles: ["https://tile.openstreetmap.org/{z}/{x}/{y}.png"],
        tileSize: 256,
        attribution: "&copy; <a href=\"https://www.openstreetmap.org/copyright\">OpenStreetMap</a> contributors",
      },
    },
    layers: [
      {
        id: "osm-tiles",
        type: "raster",
        source: "osm",
        minzoom: 0,
        maxzoom: 19,
      },
    ],
  },
  satellite: {
    version: 8,
    sources: {
      esri: {
        type: "raster",
        tiles: [
          "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
        ],
        tileSize: 256,
        attribution: "Esri, Vantor, Earthstar Geographics, and the GIS User Community",
      },
    },
    layers: [
      {
        id: "esri-satellite",
        type: "raster",
        source: "esri",
        minzoom: 0,
        maxzoom: 19,
      },
    ],
  },
  blank: {
    version: 8,
    sources: {},
    layers: [
      {
        id: "blank-background",
        type: "background",
        paint: {
          "background-color": "#1e293b",
        },
      },
    ],
  },
};

export const TRUST_COLORS = {
  green: "#22c55e",
  amber: "#f59e0b",
  red: "#ef4444",
  grey: "#94a3b8",
};

export const VOLTAGE_COLORS = {
  HV: "#8b5cf6", // Purple
  MV: "#ef4444", // Red
  LV: "#3b82f6", // Blue
};

// Generates a 16x16 power-of-two canvas image for diagonal grey hatch pattern
export function createHatchPatternImage(): ImageData {
  const size = 16;
  const canvas = document.createElement("canvas");
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext("2d")!;

  ctx.fillStyle = "rgba(148, 163, 184, 0.15)";
  ctx.fillRect(0, 0, size, size);

  ctx.strokeStyle = "rgba(100, 116, 139, 0.6)";
  ctx.lineWidth = 2;

  ctx.beginPath();
  ctx.moveTo(0, size);
  ctx.lineTo(size, 0);
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(-size / 2, size / 2);
  ctx.lineTo(size / 2, -size / 2);
  ctx.stroke();

  ctx.beginPath();
  ctx.moveTo(size / 2, size * 1.5);
  ctx.lineTo(size * 1.5, size / 2);
  ctx.stroke();

  return ctx.getImageData(0, 0, size, size);
}
