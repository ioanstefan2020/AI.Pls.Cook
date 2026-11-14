import { BASEMAP_STYLES, VOLTAGE_COLORS, TRUST_COLORS } from "./styles";

describe("Map styles and colors", () => {
  test("defines all three basemap modes", () => {
    expect(BASEMAP_STYLES.streets).toBeDefined();
    expect(BASEMAP_STYLES.satellite).toBeDefined();
    expect(BASEMAP_STYLES.blank).toBeDefined();
  });

  test("defines correct voltage colors", () => {
    expect(VOLTAGE_COLORS.HV).toBe("#8b5cf6");
    expect(VOLTAGE_COLORS.MV).toBe("#ef4444");
    expect(VOLTAGE_COLORS.LV).toBe("#3b82f6");
  });

  test("defines trust band colors", () => {
    expect(TRUST_COLORS.green).toBe("#22c55e");
    expect(TRUST_COLORS.amber).toBe("#f59e0b");
    expect(TRUST_COLORS.red).toBe("#ef4444");
    expect(TRUST_COLORS.grey).toBe("#94a3b8");
  });
});
