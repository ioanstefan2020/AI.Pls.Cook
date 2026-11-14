import { describe, it, expect, vi } from "vitest";
import { setupDiffLayer, updateDiffLayer, DIFF_SOURCE_ID, DIFF_LAYER_IDS } from "./DiffLayer";
import type { Discrepancy } from "../api/types";

function mockMap() {
  const sources: Record<string, any> = {};
  const layers: Record<string, any> = {};
  return {
    sources,
    layers,
    getSource: (id: string) => sources[id],
    addSource: vi.fn((id: string, spec: any) => {
      sources[id] = { spec, setData: vi.fn() };
    }),
    getLayer: (id: string) => layers[id],
    addLayer: vi.fn((layer: any) => {
      layers[layer.id] = layer;
    }),
    setFilter: vi.fn((id: string, filter: any) => {
      layers[id].filter = filter;
    }),
  };
}

const d = (id: string, kind: string, geometry: any): Discrepancy =>
  ({ id, kind, asset_id: `A-${id}`, proposed_change: { type: "Feature", geometry } } as any);

describe("DiffLayer", () => {
  it("R-p1-012 T-64: adds gt-diff source and point/line layers once", () => {
    const map = mockMap();
    setupDiffLayer(map as any);
    setupDiffLayer(map as any);
    expect(map.addSource).toHaveBeenCalledTimes(1);
    expect(map.sources[DIFF_SOURCE_ID]).toBeDefined();
    for (const id of DIFF_LAYER_IDS) expect(map.layers[id]).toBeDefined();
    expect(map.layers["gt-diff-point"].type).toBe("circle");
    expect(map.layers["gt-diff-line-ghost"].paint["line-dasharray"]).toEqual([2, 2]);
  });

  it("R-p1-012 T-64: sets features from proposed_change and filters by kind", () => {
    const map = mockMap();
    setupDiffLayer(map as any);
    updateDiffLayer(
      map as any,
      [
        d("D1", "missing_in_gis", { type: "Point", coordinates: [26.06, 44.28] }),
        d("D2", "ghost_in_gis", { type: "LineString", coordinates: [[26.06, 44.28], [26.061, 44.281]] }),
      ],
      ["ghost_in_gis"]
    );
    const data = map.sources[DIFF_SOURCE_ID].setData.mock.calls[0][0];
    expect(data.features).toHaveLength(2);
    expect(data.features[0].properties).toEqual({ id: "D1", kind: "missing_in_gis", asset_id: "A-D1" });
    expect(map.setFilter).toHaveBeenCalledTimes(3);
    const pointFilter = JSON.stringify(map.layers["gt-diff-point"].filter);
    expect(pointFilter).toContain('["literal",["ghost_in_gis"]]');
    expect(pointFilter).not.toContain("missing_in_gis");
  });
});
