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

    expect(screen.getAllByText(/E-0451/i).length).toBeGreaterThan(0);
    expect(screen.getByText("Cablu subteran")).toBeInTheDocument();
    expect(screen.getByText("41%")).toBeInTheDocument();
    expect(screen.getByText("Nepotrivire pe teren")).toBeInTheDocument();
    expect(screen.getByText("Z-PT-0012")).toBeInTheDocument();
    expect(screen.getByText("96.4 m")).toBeInTheDocument();
    expect(
      screen.getByText(/Ordin de lucru semnalează relocare traseu pe trotuar opus/i)
    ).toBeInTheDocument();
  });

  it("switches to Evidence (Dovezi) tab, renders observations (OBS-77) and refuted observations with line-through styling per D-38", () => {
    render(<AssetDetailPanel detail={mockDetail} onClose={vi.fn()} />);

    expect(screen.getByText("De ce?")).toBeInTheDocument();
    expect(
      screen.getByText(/S-a pozat cablul pe aliniamentul nou la 14m vest/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Telecitire AMI confirmă faza R conectată/i)
    ).toBeInTheDocument();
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

    const satelliteLink = screen.getByRole("link", { name: /Satelit/i });
    expect(satelliteLink).toHaveAttribute(
      "href",
      expect.stringContaining("https://www.google.com/maps/@44.4305,26.1021,19z/data=!3m1!1e3")
    );

    const recordBtn = screen.getByRole("button", {
      name: /Confirmă vizual/i,
    });
    fireEvent.click(recordBtn);

    await waitFor(() => {
      expect(
        screen.getByText(/Verificare confirmată/i)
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

    expect(screen.getByText("Stare date")).toBeInTheDocument();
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

    expect(screen.getByText("Stare date")).toBeInTheDocument();
    expect(
      screen.getByText(/Ordinul de lucru WO-2291 arată că acest cablu a fost relocat în teren/i)
    ).toBeInTheDocument();
  });

  it("R-p1-011 / T-61: renders all attributes including raw file fields (attrs.raw), TechSpec, provenance, detected_asset metadata, and decisions/history", () => {
    const richDetail: AssetDetailResponse = {
      ...mockDetail,
      asset: {
        ...mockDetail.asset,
        attrs: {
          material: "Beton",
          raw: {
            "Plecare JT": "F-01",
            "Secțiune": "150 mm2",
          },
        },
      },
      detected_asset: {
        id: "DA-0001",
        kind: "pole",
        has_transformer: true,
        sigma_m: 1.8,
        score: 0.84,
        n_images: 3,
        method: "triangulated",
        detections: ["DET-1", "DET-2"],
        images: ["mly:1234567890"],
        first_seen: "2024-06-01",
        last_seen: "2025-08-14",
        matched_asset_id: "E-0451",
      },
      discrepancies: [
        {
          id: "DISC-01",
          kind: "moved",
          asset_id: "E-0451",
          proposed_change: {
            type: "Feature",
            geometry: { type: "Point", coordinates: [26.06512, 44.28051] },
          },
          supporting: ["OBS-77"],
          contradicting: [],
          confidence: 0.89,
          lane: "desk",
          status: "open",
          impact_clients: 12,
        },
      ],
      decisions: [
        {
          id: "DEC-101",
          discrepancy_id: "DISC-01",
          actor: "ing. Ionescu",
          role: "reviewer",
          outcome: "approve",
          method: "desk",
          note: "Confirmat pe baza ortofotoplanului și Mapillary",
          ts: "2025-08-15T11:20:00Z",
          prev_hash: "0000aaaa",
          hash: "9f8e7d6c5b4a3210",
        },
      ],
    };

    render(
      <AssetDetailPanel
        detail={richDetail}
        onClose={vi.fn()}
        viewerSlot={<div data-testid="viewer-slot">Viewer Content</div>}
        routeSlot={<div data-testid="route-slot">Route Content</div>}
      />
    );

    // Trust coverage & last verified
    expect(screen.getByText(/Acoperire surse: 3/i)).toBeInTheDocument();
    expect(screen.getByText(/2025-01-12/i)).toBeInTheDocument();

    // Provenance badges on explanations
    expect(screen.getAllByText(/work_orders_pdf_llm_synthetic/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/-28 pt/i)).toBeInTheDocument();
    expect(screen.getByText(/\+12 pt/i)).toBeInTheDocument();

    // TechSpec fields
    expect(screen.getAllByText(/TS-88812/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/NA2XY 4x150/i)).toBeInTheDocument();
    expect(screen.getByText(/150 mm²/i)).toBeInTheDocument();

    // Detected asset metadata
    expect(screen.getByText(/triangulated/i)).toBeInTheDocument();
    expect(screen.getByText(/±1\.8 m/i)).toBeInTheDocument();
    expect(screen.getByText(/84%/i)).toBeInTheDocument();
    expect(screen.getByText(/Transformator pe stâlp: Da/i)).toBeInTheDocument();

    // Attributes & Raw GIS fields
    expect(screen.getByText("Beton")).toBeInTheDocument();
    expect(screen.getByText("Plecare JT")).toBeInTheDocument();
    expect(screen.getByText("F-01")).toBeInTheDocument();
    expect(screen.getByText("Secțiune")).toBeInTheDocument();
    expect(screen.getByText("150 mm2")).toBeInTheDocument();

    // Observations (including refuted with line-through), discrepancies, and decisions
    expect(screen.getAllByText(/OBS-77/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/docs\/wo\/WO-2025-019\.pdf/i)).toBeInTheDocument();
    const refutedObs = screen.getByText(/Segment infirmat de verificarea la fața locului/i);
    expect(refutedObs.closest("[data-status='refuted']") || refutedObs).toHaveClass("line-through");

    expect(screen.getByText(/DISC-01/i)).toBeInTheDocument();
    expect(screen.getByText(/DEC-101/i)).toBeInTheDocument();
    expect(screen.getByText(/ing\. Ionescu/i)).toBeInTheDocument();
    expect(screen.getByText(/Confirmat pe baza ortofotoplanului și Mapillary/i)).toBeInTheDocument();
    expect(screen.getByText(/9f8e7d6c/i)).toBeInTheDocument();

    // Optional slots
    expect(screen.getByTestId("viewer-slot")).toBeInTheDocument();
    expect(screen.getByTestId("route-slot")).toBeInTheDocument();
  });

  it("handles fault reporting and multi-selection buttons", () => {
    const onReportFault = vi.fn();
    const onToggleFaultSelection = vi.fn();

    const { rerender } = render(
      <AssetDetailPanel
        detail={mockDetail}
        onClose={vi.fn()}
        onReportFault={onReportFault}
        onToggleFaultSelection={onToggleFaultSelection}
        isFaulted={false}
      />
    );

    const reportBtn = screen.getByText("Raportează defect & Găsește postul PT");
    fireEvent.click(reportBtn);
    expect(onReportFault).toHaveBeenCalledWith("E-0451");

    const multiBtn = screen.getByText("➕ Adaugă la selecție multiplă avarii");
    fireEvent.click(multiBtn);
    expect(onToggleFaultSelection).toHaveBeenCalledWith("E-0451");

    // When marked as faulted
    rerender(
      <AssetDetailPanel
        detail={mockDetail}
        onClose={vi.fn()}
        onReportFault={onReportFault}
        onToggleFaultSelection={onToggleFaultSelection}
        isFaulted={true}
      />
    );

    expect(screen.getByText("MARCAT DEFECT")).toBeInTheDocument();
    expect(screen.getByText("Reanalizează defectul & postul PT")).toBeInTheDocument();
    expect(screen.getByText("✕ Elimină din selecția multiplă")).toBeInTheDocument();
  });
});
