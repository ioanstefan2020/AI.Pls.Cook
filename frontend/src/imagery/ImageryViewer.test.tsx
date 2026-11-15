import { describe, it, expect } from "vitest";
import { render, screen, fireEvent } from "@testing-library/react";
import "@testing-library/jest-dom";
import React from "react";
import { ImageryViewer } from "./ImageryViewer";
import type { AssetImageryItem, StreetViewTarget } from "../api/types";

const sampleImagery: AssetImageryItem[] = [
  {
    image_id: "mly:1234567890",
    thumb_url: "/api/imagery/mly:1234567890/thumb",
    bbox_px: [512, 140, 548, 700],
    label: "utility_pole",
    score: 0.82,
    captured_at: "2025-08-14T09:12:03Z",
    compass_deg: 83.4,
    attribution: "Mapillary contributors, CC BY-SA 4.0",
    link: "https://www.mapillary.com/app/?pKey=1234567890",
  },
  {
    image_id: "mly:9876543210",
    thumb_url: "/api/imagery/mly:9876543210/thumb",
    bbox_px: [400, 120, 460, 680],
    label: "pole_transformer",
    score: 0.91,
    captured_at: "2025-08-15T14:30:00Z",
    compass_deg: 112.0,
    attribution: "Mapillary contributors, CC BY-SA 4.0",
    link: "https://www.mapillary.com/app/?pKey=9876543210",
  },
];

const sampleStreetView: StreetViewTarget = {
  lat: 44.28051,
  lon: 26.06512,
  heading: 86.1,
  pitch: 5,
  fov: 70,
};

describe("ImageryViewer (R-p1-009 / T-62)", () => {
  it("R-p1-009 / T-62: Detection tab renders SVG bounding box <rect> with bbox_px, label, score, date, compass, prev/next navigation, and Mapillary attribution + link", () => {
    render(
      <ImageryViewer
        assetId="DA-0001"
        imagery={sampleImagery}
        streetView={sampleStreetView}
      />
    );

    // SVG bounding box rect for [512, 140, 548, 700] -> x=512, y=140, width=36, height=560
    const rect = screen.getByTestId("detection-bbox-rect");
    expect(rect).toHaveAttribute("x", "512");
    expect(rect).toHaveAttribute("y", "140");
    expect(rect).toHaveAttribute("width", "36");
    expect(rect).toHaveAttribute("height", "560");

    // Metadata badges: label, score, date, compass
    expect(screen.getAllByText(/utility_pole/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/82%/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/2025-08-14/i)).toBeInTheDocument();
    expect(screen.getByText(/83\.4°/i)).toBeInTheDocument();

    // Mapillary attribution & link
    expect(screen.getByText(/Mapillary contributors/i)).toBeInTheDocument();
    const mlyLink = screen.getByRole("link", { name: /Deschide în Mapillary/i });
    expect(mlyLink).toHaveAttribute(
      "href",
      "https://www.mapillary.com/app/?pKey=1234567890"
    );

    // Counter & next navigation
    expect(screen.getByText("1 / 2")).toBeInTheDocument();
    const nextBtn = screen.getByRole("button", { name: /Imaginea următoare/i });
    fireEvent.click(nextBtn);

    expect(screen.getByText("2 / 2")).toBeInTheDocument();
    expect(screen.getAllByText(/pole_transformer/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/91%/i).length).toBeGreaterThan(0);
    expect(screen.getByText(/2025-08-15/i)).toBeInTheDocument();
    expect(screen.getByText(/112°/i)).toBeInTheDocument();

    const updatedRect = screen.getByTestId("detection-bbox-rect");
    expect(updatedRect).toHaveAttribute("x", "400");
    expect(updatedRect).toHaveAttribute("y", "120");
    expect(updatedRect).toHaveAttribute("width", "60");
    expect(updatedRect).toHaveAttribute("height", "560");

    // Previous navigation
    const prevBtn = screen.getByRole("button", { name: /Imaginea anterioară/i });
    fireEvent.click(prevBtn);
    expect(screen.getByText("1 / 2")).toBeInTheDocument();
  });

  it("R-p1-009 / T-62: Street-level tab renders interactive Mapillary view with zoom toggle and attribution", () => {
    render(
      <ImageryViewer
        assetId="DA-0001"
        imagery={sampleImagery}
        streetView={sampleStreetView}
      />
    );

    const streetLevelTab = screen.getByRole("button", { name: /Street-level/i });
    fireEvent.click(streetLevelTab);

    expect(screen.getByText(/mly:1234567890/i)).toBeInTheDocument();
    expect(screen.getByText(/83\.4°/i)).toBeInTheDocument();

    const zoomBtn = screen.getByRole("button", { name: /Zoom/i });
    expect(zoomBtn).toHaveTextContent("1x");
    fireEvent.click(zoomBtn);
    expect(zoomBtn).toHaveTextContent("1.75x");
  });

  it("R-p1-009 / T-62: Street View tab in embed mode with mapsEmbedKey renders Google Maps Embed iframe", () => {
    render(
      <ImageryViewer
        assetId="DA-0001"
        imagery={sampleImagery}
        streetView={sampleStreetView}
        streetViewMode="embed"
        mapsEmbedKey="TEST_KEY"
      />
    );

    const streetViewTab = screen.getByRole("button", { name: /^Street View$/i });
    fireEvent.click(streetViewTab);

    const iframe = screen.getByTestId("streetview-embed-iframe");
    expect(iframe).toBeInTheDocument();
    expect(iframe).toHaveAttribute(
      "src",
      "https://www.google.com/maps/embed/v1/streetview?key=TEST_KEY&location=44.28051,26.06512&heading=86.1&pitch=5&fov=70"
    );
  });

  it("R-p1-009 / T-62: Street View tab in link mode (or without key) renders Open Street View link with viewpoint and heading", () => {
    render(
      <ImageryViewer
        assetId="DA-0001"
        imagery={sampleImagery}
        streetView={sampleStreetView}
        streetViewMode="link"
        mapsEmbedKey={null}
      />
    );

    const streetViewTab = screen.getByRole("button", { name: /^Street View$/i });
    fireEvent.click(streetViewTab);

    expect(screen.queryByTestId("streetview-embed-iframe")).not.toBeInTheDocument();
    const link = screen.getByRole("link", { name: /Open Street View/i });
    expect(link).toHaveAttribute(
      "href",
      "https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=44.28051,26.06512&heading=86.1"
    );
  });

  it("shows an honest empty state (no fake detection) when the asset has no imagery", () => {
    render(<ImageryViewer assetId="N-P-GHOST-01" imagery={[]} streetView={sampleStreetView} />);
    expect(screen.getByTestId("imagery-empty")).toBeInTheDocument();
    expect(screen.queryByTestId("detection-bbox-svg")).toBeNull();
    expect(screen.queryByText(/82%/)).toBeNull();
  });
});
