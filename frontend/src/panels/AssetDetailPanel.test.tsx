import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { AssetDetailPanel } from "./AssetDetailPanel";
import type { AssetDetailResponse } from "../api/types";

const mockDetail: AssetDetailResponse = {
  asset: {
    id: "E-0451",
    kind: "underground_cable",
    voltage: "LV",
    from_node: "N-PT-0012",
    to_node: "N-CD-0031",
    geom: {
      type: "LineString",
      coordinates: [
        [26.1021, 44.4305],
        [26.1026, 44.4312],
      ],
    },
    length_m: 96.4,
    spec_code: "TS-88812",
    zone_id: "Z-PT-0012",
    gis_last_update: "2024-03-10",
  },
  asset_type: "edge",
  techspec: {
    spec_code: "TS-88812",
    material: "NA2XY 4x150",
    length_m: 98.0,
    section_mm2: 150,
  },
  trust: {
    asset_id: "E-0451",
    score: 41,
    band: "red",
    coverage: 3,
    last_verified: "2025-01-12",
    explanation: [
      {
        obs_id: "OBS-77",
        source_id: "work_orders_pdf_llm_synthetic",
        effect_points: -28,
        text: "Ordin de lucru semnalează relocare traseu pe trotuar opus",
      },
      {
        obs_id: "OBS-81",
        source_id: "ami_topology",
        effect_points: 12,
        text: "Telecitire AMI confirmă faza R conectată",
      },
    ],
  },
  observations: [
    {
      id: "OBS-77",
      source_id: "work_orders_pdf_llm_synthetic",
      observed_at: "2025-02-01T10:00:00Z",
      ingested_at: "2025-02-01T10:05:00Z",
      target_asset_id: "E-0451",
      claim: "position",
      value: { offset_m: 14.2 },
      extractor_confidence: 0.88,
      position_sigma_m: 3.0,
      status: "active",
      raw_ref: {
        uri: "docs/wo/WO-2025-019.pdf",
        page: 2,
        snippet: "S-a pozat cablul pe aliniamentul nou la 14m vest",
      },
    },
    {
      id: "OBS-99",
      source_id: "osm_lines",
      observed_at: "2024-11-15T08:00:00Z",
      ingested_at: "2024-11-15T08:10:00Z",
      target_asset_id: "E-0451",
      claim: "absent",
      value: { reason: "old_map" },
      extractor_confidence: 0.55,
      status: "refuted",
      raw_ref: {
        uri: "osm/way/12345",
        snippet: "Segment infirmat de verificarea la fața locului",
      },
    },
  ],
  decisions: [],
  discrepancies: [],
};

describe("AssetDetailPanel (R-022, R-038, R-044)", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders asset attributes, TechSpec (TS-88812), trust score gauge (41%), band (red), coverage (3), and explanation breakdown", () => {
    render(
      <AssetDetailPanel
        detail={mockDetail}
        onClose={vi.fn()}
        onRequestTrace={vi.fn()}
      />
    );

    expect(screen.getAllByText("E-0451").length).toBeGreaterThan(0);
    expect(screen.getByText(/41% • red/i)).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
    expect(screen.getByText("TS-88812")).toBeInTheDocument();
    expect(screen.getByText("NA2XY 4x150")).toBeInTheDocument();
    expect(
      screen.getByText("Ordin de lucru semnalează relocare traseu pe trotuar opus")
    ).toBeInTheDocument();
    expect(screen.getByText("-28 pt")).toBeInTheDocument();
    expect(screen.getByText("+12 pt")).toBeInTheDocument();
  });

  it("switches to Evidence (Dovezi) tab, renders observations (OBS-77) and refuted observations with line-through styling per D-38", () => {
    render(<AssetDetailPanel detail={mockDetail} onClose={vi.fn()} />);

    const evidenceTab = screen.getByRole("button", { name: /Dovezi/i });
    fireEvent.click(evidenceTab);

    expect(screen.getByText(/Obs: OBS-77/)).toBeInTheDocument();
    expect(screen.getByText("work_orders_pdf_llm_synthetic")).toBeInTheDocument();
    expect(screen.getByText("synthetic")).toBeInTheDocument();

    const refutedSource = screen.getByText("osm_lines");
    expect(refutedSource).toBeInTheDocument();
    expect(refutedSource.className).toContain("line-through");
    expect(screen.getByText("refutat")).toBeInTheDocument();
  });

  it("renders VerifyButtons with Street View and Satellite deep links and records an imagery_check observation on click", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ id: "OBS-IMG-1" }),
    } as Response);
    const onRefreshDetail = vi.fn();

    render(
      <AssetDetailPanel
        detail={mockDetail}
        onClose={vi.fn()}
        onRefreshDetail={onRefreshDetail}
      />
    );

    const streetViewLink = screen.getByRole("link", { name: /Street View/i });
    expect(streetViewLink).toHaveAttribute(
      "href",
      expect.stringContaining("https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=44.4305,26.1021")
    );

    const satelliteLink = screen.getByRole("link", { name: /Satelit Google/i });
    expect(satelliteLink).toHaveAttribute(
      "href",
      expect.stringContaining("https://www.google.com/maps/@44.4305,26.1021,19z/data=!3m1!1e3")
    );

    const recordBtn = screen.getByRole("button", {
      name: /Înregistrează Verificare în Imagini/i,
    });
    fireEvent.click(recordBtn);

    await waitFor(() => {
      expect(
        screen.getByText(/Verificare confirmată și adăugată la dosarul activului!/i)
      ).toBeInTheDocument();
    });

    expect(fetchSpy).toHaveBeenCalledWith(
      "/api/observations",
      expect.objectContaining({
        method: "POST",
        body: expect.stringContaining('"source_id":"imagery_check"'),
      })
    );
    expect(onRefreshDetail).toHaveBeenCalled();
  });

  it("translates plain-language explanations and labels between Romanian and English (R-044)", () => {
    const enMockDetail: AssetDetailResponse = {
      ...mockDetail,
      trust: {
        ...mockDetail.trust,
        explanation: [
          {
            obs_id: "OBS-77",
            source_id: "work_order",
            effect_points: -18.5,
            text: "Work order WO-2291 says the cable was moved",
          },
        ],
      },
    };

    const { rerender } = render(
      <AssetDetailPanel
        detail={enMockDetail}
        onClose={vi.fn()}
        language="ro"
      />
    );

    expect(screen.getByText("Scor Încredere GIS (Trust)")).toBeInTheDocument();
    expect(
      screen.getByText(/Ordinul de lucru WO-2291 arată că acest cablu a fost relocat în teren/i)
    ).toBeInTheDocument();

    rerender(
      <AssetDetailPanel
        detail={enMockDetail}
        onClose={vi.fn()}
        language="en"
      />
    );

    expect(screen.getByText("GIS Trust Score")).toBeInTheDocument();
    expect(
      screen.getByText("Work order WO-2291 says the cable was moved")
    ).toBeInTheDocument();
  });
});
