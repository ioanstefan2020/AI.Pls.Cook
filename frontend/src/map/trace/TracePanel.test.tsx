import { describe, it, expect, vi } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { TracePanel } from "./TracePanel";
import type { TraceResponse } from "../../api/types";

const mockTrace: TraceResponse = {
  asset_id: "N-SP-0123",
  pt_id: "N-PT-0012",
  path: ["N-SP-0123", "E-0451", "N-PT-0012"],
  geom: {
    type: "LineString",
    coordinates: [
      [26.1021, 44.4305],
      [26.1026, 44.4312],
    ],
  },
  length_m: 240.5,
  path_trust: 48,
  nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.4305,26.1021",
  candidates: [
    {
      pt_id: "N-PT-0013",
      rank: 1,
      reasons: [
        "Distanță electrică 185 m pe cablu LEA",
        "9 contoare inteligente raportează faza comună",
      ],
      nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.4311,26.1040",
    },
  ],
};

describe("TracePanel (R-033)", () => {
  it("renders upstream path target PT (N-PT-0012), length (240.5 m), path trust (48%), Google Maps navigation link, and low-trust candidate PTs (N-PT-0013)", () => {
    const onSelectCandidatePt = vi.fn();

    render(
      <TracePanel
        trace={mockTrace}
        onClose={vi.fn()}
        onSelectCandidatePt={onSelectCandidatePt}
      />
    );

    expect(screen.getByText("N-PT-0012")).toBeInTheDocument();
    expect(screen.getByText("240.5 m")).toBeInTheDocument();
    expect(screen.getByText("48.0%")).toBeInTheDocument();

    const navLink = screen.getByRole("link", {
      name: /Navigare Google Maps spre PT/i,
    });
    expect(navLink).toHaveAttribute(
      "href",
      "https://www.google.com/maps/dir/?api=1&destination=44.4305,26.1021"
    );

    // Low trust candidate PTs
    expect(
      screen.getByText(/Încredere Scăzută: Posturi Trafo Alternative/i)
    ).toBeInTheDocument();
    const candidateEl = screen.getByText(/#1 • N-PT-0013/);
    expect(candidateEl).toBeInTheDocument();
    expect(
      screen.getByText("Distanță electrică 185 m pe cablu LEA")
    ).toBeInTheDocument();

    fireEvent.click(candidateEl);
    expect(onSelectCandidatePt).toHaveBeenCalledWith("N-PT-0013");
  });
});
