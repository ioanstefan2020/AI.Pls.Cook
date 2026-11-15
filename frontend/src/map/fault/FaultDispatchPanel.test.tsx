import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import React from "react";
import { FaultDispatchPanel } from "./FaultDispatchPanel";
import type { FaultAnalysisResult } from "../../api/types";

const mockCommonResult: FaultAnalysisResult = {
  reported_assets: [
    {
      id: "N-SP-0123",
      resolved_id: "N-SP-0123",
      name: "Consumator Florilor 12",
      kind: "service_point",
      coordinates: [26.10275, 44.4311],
      pt_id: "N-PT-0012",
      path: ["N-SP-0123", "E-0901", "N-CD-0031", "E-0451", "N-PT-0012"],
      geom: { type: "LineString", coordinates: [[26.10275, 44.4311], [26.1021, 44.4305]] },
      length_m: 86.0,
    },
    {
      id: "N-SP-0102",
      resolved_id: "N-SP-0102",
      name: "Consumator Florilor 4",
      kind: "service_point",
      coordinates: [26.10305, 44.4313],
      pt_id: "N-PT-0012",
      path: ["N-SP-0102", "E-1027", "N-CD-0031", "E-0451", "N-PT-0012"],
      geom: { type: "LineString", coordinates: [[26.10305, 44.4313], [26.1021, 44.4305]] },
      length_m: 124.0,
    },
  ],
  has_common_cause: true,
  common_pt_id: "N-PT-0012",
  common_root_asset_id: "N-CD-0031",
  common_root_asset_kind: "distribution_box",
  common_root_asset_name: "Cutie Distribuție CD-0031",
  common_path: ["N-CD-0031", "E-0451", "N-PT-0012"],
  common_geom: { type: "LineString", coordinates: [[26.1026, 44.431], [26.1021, 44.4305]] },
  target_station: {
    id: "N-PT-0012",
    name: "PTAB 7812 Str. Florilor",
    code: "PT-7812",
    kind: "transformer_post",
    voltage: "MV/LV",
    coordinates: [26.1021, 44.4305],
    nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.430500,26.102100",
  },
  target_stations: [
    {
      id: "N-PT-0012",
      name: "PTAB 7812 Str. Florilor",
      code: "PT-7812",
      kind: "transformer_post",
      voltage: "MV/LV",
      coordinates: [26.1021, 44.4305],
      nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.430500,26.102100",
    },
  ],
  time_savings_min: 35,
  all_geom: {
    type: "FeatureCollection",
    features: [
      {
        type: "Feature",
        geometry: { type: "Point", coordinates: [26.1021, 44.4305] },
        properties: { role: "target_station", id: "N-PT-0012" },
      },
    ],
  },
  summary_en: "Common error detected on branch.",
  summary_ro: "Eroare comună detectată pe ramura comună N-CD-0031 alimentată din PTAB 7812.",
  recommendation_en: "Dispatch electrician crew to PTAB 7812 to resolve both at once.",
  recommendation_ro: "Trimiteți un singur echipaj la PTAB 7812 pentru remediere simultană.",
};

describe("FaultDispatchPanel", () => {
  it("renders common cause alert, target transformer station, and time savings", () => {
    const onToggleMulti = vi.fn();
    const onRemove = vi.fn();
    const onClear = vi.fn();
    const onClose = vi.fn();

    render(
      <FaultDispatchPanel
        result={mockCommonResult}
        selectedAssetIds={["N-SP-0123", "N-SP-0102"]}
        isMultiSelectMode={false}
        onToggleMultiSelect={onToggleMulti}
        onRemoveAsset={onRemove}
        onClearAll={onClear}
        onClose={onClose}
      />
    );

    // Title and banner
    expect(screen.getByText("Dispecerat Avarii & Localizare Defect")).toBeDefined();
    expect(screen.getByText(/Cauză Comună Detectată/i)).toBeDefined();
    expect(screen.getByText(/Economie timp: ~35 min/i)).toBeDefined();

    // Target station details
    expect(screen.getByText("PTAB 7812 Str. Florilor")).toBeDefined();
    expect(screen.getByText("GPS Electrician")).toBeDefined();

    // Common root cause
    expect(screen.getByText("Cutie Distribuție CD-0031")).toBeDefined();
  });

  it("handles electrician crew dispatch order action", () => {
    render(
      <FaultDispatchPanel
        result={mockCommonResult}
        selectedAssetIds={["N-SP-0123", "N-SP-0102"]}
        isMultiSelectMode={false}
        onToggleMultiSelect={vi.fn()}
        onRemoveAsset={vi.fn()}
        onClearAll={vi.fn()}
        onClose={vi.fn()}
      />
    );

    const dispatchBtn = screen.getByText("Trimite Echipaj");
    fireEvent.click(dispatchBtn);

    // Should display confirmation
    expect(screen.getByText(/Ordin ORD-PPC-/i)).toBeDefined();
    expect(screen.getByText("Ordin Emis")).toBeDefined();
  });

  it("triggers remove and clear callbacks", () => {
    const onRemove = vi.fn();
    const onClear = vi.fn();

    render(
      <FaultDispatchPanel
        result={mockCommonResult}
        selectedAssetIds={["N-SP-0123", "N-SP-0102"]}
        isMultiSelectMode={false}
        onToggleMultiSelect={vi.fn()}
        onRemoveAsset={onRemove}
        onClearAll={onClear}
        onClose={vi.fn()}
      />
    );

    const clearBtn = screen.getByText("Șterge tot");
    fireEvent.click(clearBtn);
    expect(onClear).toHaveBeenCalledTimes(1);

    const removeBtn = screen.getByTitle("Elimină N-SP-0123");
    fireEvent.click(removeBtn);
    expect(onRemove).toHaveBeenCalledWith("N-SP-0123");
  });
});
