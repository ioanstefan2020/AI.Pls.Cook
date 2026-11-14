import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { ReviewQueueModal } from "./ReviewQueueModal";
import * as client from "../api/client";
import type { Discrepancy } from "../api/types";

vi.mock("../api/client", () => ({
  getDiscrepancies: vi.fn(),
  submitDecision: vi.fn(),
}));

const mockDiscrepancies: Discrepancy[] = [
  {
    id: "D-0007",
    kind: "moved",
    asset_id: "E-0451",
    title: "Cablu subteran relocat pe trotuarul de vest",
    zone_id: "Z-PT-0012",
    proposed_change: {
      type: "Feature",
      geometry: {
        type: "LineString",
        coordinates: [
          [26.1021, 44.4305],
          [26.1027, 44.4313],
        ],
      },
      properties: {
        diff: {
          geom: "LineString relocat",
          max_offset_m: 14.2,
        },
      },
    },
    supporting: ["OBS-77", "OBS-79"],
    contradicting: [],
    confidence: 0.89,
    lane: "desk",
    status: "open",
    impact_clients: 42,
  },
];

describe("ReviewQueueModal (R-025, R-026)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(client.getDiscrepancies).mockResolvedValue({
      items: mockDiscrepancies,
      total: 1,
    });
    vi.mocked(client.submitDecision).mockResolvedValue({
      decision: {
        id: "DEC-01",
        discrepancy_id: "D-0007",
        actor: "costin",
        role: "reviewer",
        outcome: "approve",
        method: "desk",
        ts: "2025-02-15T12:00:00Z",
        prev_hash: "0000",
        hash: "abcd1234567890ef",
      },
      sources_changed: [],
      assets_changed: 2,
      zones_changed: [],
    });
  });

  it("renders discrepancy list, shows GIS-vs-proposed comparison table, calls onHighlightGhostDiff, and submits approve decision", async () => {
    const onHighlightGhostDiff = vi.fn();
    const onDecisionApplied = vi.fn();

    render(
      <ReviewQueueModal
        isOpen={true}
        onClose={vi.fn()}
        onHighlightGhostDiff={onHighlightGhostDiff}
        onDecisionApplied={onDecisionApplied}
      />
    );

    await waitFor(() => {
      expect(
        screen.getAllByText("Cablu subteran relocat pe trotuarul de vest").length
      ).toBeGreaterThan(0);
    });

    expect(onHighlightGhostDiff).toHaveBeenCalledWith(
      mockDiscrepancies[0].proposed_change
    );

    // GIS vs Proposed table checks
    expect(screen.getByText("Stare GIS Oficială")).toBeInTheDocument();
    expect(screen.getByText("Propunere AI din Dovezi")).toBeInTheDocument();
    expect(screen.getByText(/LineString relocat/)).toBeInTheDocument();
    expect(screen.getByText(/14.2m offset/)).toBeInTheDocument();
    expect(screen.getByText("42 clienți afectați")).toBeInTheDocument();
    expect(screen.getByText("OBS-77, OBS-79")).toBeInTheDocument();

    // Submit approve decision
    const approveBtn = screen.getByRole("button", {
      name: /Aprobă Modificarea \(Approve\)/i,
    });
    fireEvent.click(approveBtn);

    await waitFor(() => {
      expect(client.submitDecision).toHaveBeenCalledWith(
        "D-0007",
        expect.objectContaining({
          outcome: "approve",
          method: "desk",
        })
      );
    });

    expect(onDecisionApplied).toHaveBeenCalled();
    expect(
      screen.getByText(/Decizie înregistrată! 2 active actualizate live\./i)
    ).toBeInTheDocument();
  });
});
