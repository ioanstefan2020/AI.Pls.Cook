import { describe, it, expect, vi, beforeEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { FieldApp } from "./FieldApp";
import * as api from "./api";

// Mock data
const mockFieldwork = {
  groups: [
    {
      pt_id: "N-PT-0012",
      priority: 12.4,
      tasks: [
        {
          discrepancy_id: "D-0007",
          asset_id: "E-0451",
          kind: "moved" as const,
          geom: {
            type: "Point" as const,
            coordinates: [26.1026, 44.4312] as [number, number],
          },
        },
      ],
    },
  ],
  visit_order: ["N-PT-0012"],
};

const mockTrace = {
  asset_id: "E-0451",
  pt_id: "N-PT-0012",
  path: ["E-0451", "N-CD-0031", "N-PT-0012"],
  geom: {
    type: "LineString" as const,
    coordinates: [
      [26.1021, 44.4305],
      [26.1026, 44.4312],
    ] as [number, number][],
  },
  length_m: 96.4,
  path_trust: 41.0,
  candidates: [
    {
      pt_id: "N-PT-0013",
      rank: 1,
      reasons: ["network distance 310 m", "9 meters report to it"],
      nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.4311,26.1040",
    },
  ],
  nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.4305,26.1021",
};

const mockNetwork = {
  nodes: {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        geometry: { type: "Point" as const, coordinates: [26.1021, 44.4305] as [number, number] },
        properties: {
          id: "N-PT-0012",
          kind: "transformer_post" as const,
          voltage: "MV" as const,
          code: "41-1234",
          name: "PT 1234 Str. Florilor",
        },
      },
    ],
  },
  edges: {
    type: "FeatureCollection" as const,
    features: [
      {
        type: "Feature" as const,
        geometry: {
          type: "LineString" as const,
          coordinates: [
            [26.1021, 44.4305],
            [26.1026, 44.4312],
          ] as [number, number][],
        },
        properties: {
          id: "E-0451",
          kind: "underground_cable" as const,
          voltage: "LV" as const,
          from_node: "N-PT-0012",
          to_node: "N-CD-0031",
          length_m: 96.4,
        },
      },
    ],
  },
  clients: { type: "FeatureCollection" as const, features: [] },
};

describe("FieldApp PWA (T-44, R-037)", () => {
  beforeEach(() => {
    vi.spyOn(api, "getFieldwork").mockResolvedValue(mockFieldwork);
    vi.spyOn(api, "getFieldTrace").mockResolvedValue(mockTrace);
    vi.spyOn(api, "getFieldNetwork").mockResolvedValue(mockNetwork);
    vi.spyOn(api, "submitPhotoObservation").mockResolvedValue({ ids: ["OBS-F101"] });
    vi.spyOn(api, "getOfflineObservations").mockReturnValue([]);
  });

  it("renders header with PWA badge, title and GPS coordinates", async () => {
    render(<FieldApp />);
    expect(screen.getByText("GridTrust Field")).toBeInTheDocument();
    expect(screen.getByText("PWA")).toBeInTheDocument();
    expect(screen.getByText(/44.4312N, 26.1026E/)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText("D-0007")).toBeInTheDocument();
    });
  });

  it("loads and displays fieldwork tasks with Google Maps navigation link", async () => {
    render(<FieldApp />);
    await waitFor(() => {
      expect(screen.getByText("D-0007")).toBeInTheDocument();
    });
    expect(screen.getByText(/Activ: E-0451/)).toBeInTheDocument();
    expect(screen.getByText("moved")).toBeInTheDocument();

    const navLink = screen.getByRole("link", { name: /Navighează Maps/i });
    expect(navLink).toHaveAttribute(
      "href",
      "https://www.google.com/maps/dir/?api=1&destination=44.4312,26.1026"
    );
  });

  it("displays trace information, length, path trust and low-trust candidate posts", async () => {
    render(<FieldApp />);
    await waitFor(() => {
      expect(screen.getByText("D-0007")).toBeInTheDocument();
    });

    const traceBtn = screen.getByRole("button", { name: /Trace PT/i });
    fireEvent.click(traceBtn);

    await waitFor(() => {
      expect(screen.getByText("Traseu Rețea & Navigație Alimentare")).toBeInTheDocument();
    });

    expect(screen.getByText("96.4 m")).toBeInTheDocument();
    expect(screen.getByText("41.0%")).toBeInTheDocument();
    expect(screen.getByText(/Posturi alternative suspecte/)).toBeInTheDocument();
    expect(screen.getByText(/#1 N-PT-0013/)).toBeInTheDocument();
  });

  it("allows capturing and submitting photo report with confirmation", async () => {
    render(<FieldApp />);
    await waitFor(() => {
      expect(screen.getByText("D-0007")).toBeInTheDocument();
    });
    const photoTabBtn = screen.getByRole("button", { name: "📷 Foto" });
    fireEvent.click(photoTabBtn);

    expect(screen.getByText("Transmite Raport Foto din Teren")).toBeInTheDocument();

    const submitBtn = screen.getByRole("button", { name: /Trimite Raport Foto către Dispecerat/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(screen.getByText(/Raport foto transmis cu succes \(OBS-F101\)!/)).toBeInTheDocument();
    });
    expect(api.submitPhotoObservation).toHaveBeenCalled();
  });

  it("uploads photo with compass azimuth to imagery detection pipeline (T-71, R-p1-010)", async () => {
    const uploadSpy = vi.spyOn(api, "uploadImageryPhoto").mockResolvedValue({
      image_id: "own:test-photo-sha1",
      detections_queued: true,
    });

    render(<FieldApp />);
    const photoTabBtn = screen.getByRole("button", { name: "📷 Foto" });
    fireEvent.click(photoTabBtn);

    expect(screen.getByText(/Azimut \/ Direcție Cameră/)).toBeInTheDocument();

    const file = new File(["dummy_jpeg_content"], "pole.jpg", { type: "image/jpeg" });
    const fileInput = document.querySelector('input[type="file"]') as HTMLInputElement;
    fireEvent.change(fileInput, { target: { files: [file] } });

    const submitBtn = screen.getByRole("button", { name: /Trimite Raport Foto către Dispecerat/i });
    fireEvent.click(submitBtn);

    await waitFor(() => {
      expect(uploadSpy).toHaveBeenCalledWith(file, [26.1026, 44.4312], 90);
      expect(screen.getByText(/own:test-photo-sha1/)).toBeInTheDocument();
    });
  });
});
