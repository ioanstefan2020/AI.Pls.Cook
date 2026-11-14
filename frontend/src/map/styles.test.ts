import { BASEMAP_STYLES, VOLTAGE_COLORS, TRUST_COLORS, scoreToBand } from "./styles";
import { DEFAULT_LAYER_VISIBILITY, setupMapLayers, updateLayerVisibility } from "./layers";

describe("Map styles and colors", () => {
  test("R-020: defines all three basemap modes (streets, satellite, blank)", () => {
    expect(BASEMAP_STYLES.streets).toBeDefined();
    expect(BASEMAP_STYLES.satellite).toBeDefined();
    expect(BASEMAP_STYLES.blank).toBeDefined();
  });

  test("R-021: defines correct voltage colors and symbology", () => {
    expect(VOLTAGE_COLORS.HV).toBe("#8b5cf6");
    expect(VOLTAGE_COLORS.MV).toBe("#ef4444");
    expect(VOLTAGE_COLORS.LV).toBe("#3b82f6");
  });

  test("R-024: defines trust band colors for zone heatmap", () => {
    expect(TRUST_COLORS.green).toBe("#22c55e");
    expect(TRUST_COLORS.amber).toBe("#f59e0b");
    expect(TRUST_COLORS.red).toBe("#ef4444");
    expect(TRUST_COLORS.grey).toBe("#94a3b8");
  });

  test("R-024: scoreToBand maps D-38 thresholds (<= 50 red, > 50 amber, >= 80 green)", () => {
    expect(scoreToBand(50, 2)).toBe("red");
    expect(scoreToBand(50.1, 2)).toBe("amber");
    expect(scoreToBand(80, 2)).toBe("green");
    expect(scoreToBand(null, 0)).toBe("grey");
    expect(scoreToBand(70, 0)).toBe("grey");
  });

  test("R-p1-011 / T-60: configures real-data GIS and detected asset layers with independent visibility toggles", () => {
    expect(DEFAULT_LAYER_VISIBILITY.gisAssets).toBe(true);
    expect(DEFAULT_LAYER_VISIBILITY.detectedAssets).toBe(true);

    const sources: Record<string, any> = {};
    const layers: Record<string, any> = {};
    const layoutUpdates: Record<string, any> = {};
    const mockMap = {
      getSource: (id: string) => sources[id],
      addSource: (id: string, def: any) => {
        sources[id] = { ...def, setData: () => {} };
      },
      addLayer: (def: any) => {
        layers[def.id] = def;
      },
      getLayer: (id: string) => layers[id],
      setLayoutProperty: (id: string, prop: string, val: any) => {
        layoutUpdates[`${id}.${prop}`] = val;
      },
    };

    const emptyFc = { type: "FeatureCollection" as const, features: [] };
    setupMapLayers(
      mockMap as any,
      { nodes: emptyFc, edges: emptyFc, clients: emptyFc },
      emptyFc,
      DEFAULT_LAYER_VISIBILITY,
      emptyFc
    );

    expect(sources["gt-detections"]).toBeDefined();
    expect(layers["gt-detections-sigma"]).toBeDefined();
    expect(layers["gt-detections-symbol"]).toBeDefined();

    updateLayerVisibility(mockMap as any, {
      ...DEFAULT_LAYER_VISIBILITY,
      gisAssets: false,
      detectedAssets: true,
    });
    expect(layoutUpdates["gt-nodes-pole.visibility"]).toBe("none");
    expect(layoutUpdates["gt-detections-symbol.visibility"]).toBe("visible");
  });
});

