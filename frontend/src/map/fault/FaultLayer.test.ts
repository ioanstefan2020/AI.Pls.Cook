import { describe, it, expect, vi } from "vitest";
import { setupFaultLayer, updateFaultLayer, fitFaultBounds } from "./FaultLayer";
import type { FaultAnalysisResult } from "../../api/types";

describe("FaultLayer", () => {
  it("sets up geojson source and layers on map instance", () => {
    const sources: Record<string, any> = {};
    const layers: any[] = [];

    const mockMap: any = {
      getSource: vi.fn((id: string) => sources[id]),
      addSource: vi.fn((id: string, def: any) => {
        sources[id] = { ...def, setData: vi.fn() };
      }),
      addLayer: vi.fn((layer: any) => {
        layers.push(layer);
      }),
      fitBounds: vi.fn(),
    };

    setupFaultLayer(mockMap);

    expect(mockMap.addSource).toHaveBeenCalledWith("gt-fault-source", expect.any(Object));
    expect(layers.some((l) => l.id === "gt-fault-shared-line")).toBe(true);
    expect(layers.some((l) => l.id === "gt-fault-branch-line")).toBe(true);
    expect(layers.some((l) => l.id === "gt-fault-markers")).toBe(true);
    expect(layers.some((l) => l.id === "gt-fault-root-junction")).toBe(true);
    expect(layers.some((l) => l.id === "gt-fault-target-station")).toBe(true);
  });

  it("updates source data when fault analysis is passed", () => {
    const setData = vi.fn();
    const mockMap: any = {
      getSource: vi.fn((id: string) => (id === "gt-fault-source" ? { setData } : null)),
      addSource: vi.fn(),
      addLayer: vi.fn(),
    };

    const mockResult: any = {
      all_geom: {
        type: "FeatureCollection",
        features: [{ type: "Feature", geometry: { type: "Point", coordinates: [26.1, 44.4] } }],
      },
    };

    updateFaultLayer(mockMap, mockResult);
    expect(setData).toHaveBeenCalledWith(mockResult.all_geom);

    // Clears when null
    updateFaultLayer(mockMap, null);
    expect(setData).toHaveBeenCalledWith({ type: "FeatureCollection", features: [] });
  });

  it("fits map bounds across fault features", () => {
    const fitBounds = vi.fn();
    const mockMap: any = {
      fitBounds,
    };

    const mockResult: any = {
      all_geom: {
        type: "FeatureCollection",
        features: [
          { type: "Feature", geometry: { type: "Point", coordinates: [26.1, 44.4] } },
          { type: "Feature", geometry: { type: "Point", coordinates: [26.2, 44.5] } },
        ],
      },
    };

    fitFaultBounds(mockMap, mockResult);
    expect(fitBounds).toHaveBeenCalledWith(
      [
        [26.1, 44.4],
        [26.2, 44.5],
      ],
      expect.any(Object)
    );
  });
});
