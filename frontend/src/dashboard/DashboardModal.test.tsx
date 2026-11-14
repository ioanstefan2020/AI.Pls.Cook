import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { DashboardModal } from "./DashboardModal";
import * as client from "../api/client";
import type { KPIResponse, Source } from "../api/types";

vi.mock("../api/client", () => ({
  getKPIs: vi.fn(),
  getSources: vi.fn(),
}));

const mockKPIs: KPIResponse = {
  n_assets: 1240,
  n_zones: 8,
  zones_by_band: {
    green: 3,
    amber: 3,
    red: 2,
    grey: 0,
  },
  open_discrepancies: 19,
  by_kind: {
    moved: 9,
    missing_in_gis: 6,
    attribute_mismatch: 4,
  },
  pct_verified_365d: 0.742,
};

const mockSources: Source[] = [
  {
    id: "work_orders_pdf_llm_synthetic",
    kind: "document",
    label: "Ordine de Lucru PDF (LLM)",
    synthetic: true,
    prior: 0.75,
    alpha: 18.0,
    beta: 4.0,
    half_life_days: 365,
    position_sigma_m: 3.0,
    mean: 0.818,
    ci90: [0.67, 0.93],
    n_obs: 42,
    n_decisions: 12,
  },
];

const mockChanges = {
  feed: [
    {
      ts: "2025-02-15T14:20:00Z",
      type: "decision_approved",
      text: "Aprobat D-0007 (E-0451): trust_auc=0.94 (+22 pt)",
      assets_changed: 2,
    },
  ],
  snapshots: [
    {
      ts: "2025-02-01T00:00:00Z",
      avg_trust: 68.4,
      zones_by_band: { green: 2, amber: 4, red: 2, grey: 0 },
    },
  ],
};

describe("DashboardModal (R-027)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(client.getKPIs).mockResolvedValue(mockKPIs);
    vi.mocked(client.getSources).mockResolvedValue({ items: mockSources });
    vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => mockChanges,
    } as Response);
  });

  it("renders KPIs, zones by trust band, discrepancies by kind, source reliability bars with 90% CI, evaluation metrics, and live change feed", async () => {
    render(<DashboardModal isOpen={true} onClose={vi.fn()} />);

    await waitFor(() => {
      expect(screen.getByText(/1,240|1\.240|1240/)).toBeInTheDocument();
    });

    // KPIs
    expect(screen.getByText("19")).toBeInTheDocument();
    expect(screen.getByText("74.2%")).toBeInTheDocument();

    // Zones by band
    expect(screen.getAllByText("3 zone").length).toBe(2);
    expect(screen.getByText("2 zone")).toBeInTheDocument();

    // Discrepancies by kind
    expect(screen.getByText("moved")).toBeInTheDocument();
    expect(screen.getByText("missing in gis")).toBeInTheDocument();

    // Source reliability with 90% CI
    expect(screen.getByText("Ordine de Lucru PDF (LLM)")).toBeInTheDocument();
    expect(screen.getByText("81.8%")).toBeInTheDocument();
    expect(screen.getByText(/CI 90%: \[67% - 93%\]/)).toBeInTheDocument();

    // Change feed & evaluation metrics
    expect(
      screen.getByText(/Aprobat D-0007 \(E-0451\): trust_auc=0\.94/i)
    ).toBeInTheDocument();
    expect(screen.getByText(/68\.4% medie rețea/)).toBeInTheDocument();
  });
});
