import React from "react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { RouteControl } from "./RouteControl";
import { setupRouteLayer, updateRouteLayer } from "./RouteLayer";
import * as apiClient from "../../api/client";
import type { RouteResponse } from "../../api/types";

const MOCK_ROUTE: RouteResponse = {
  asset_id: "N-S-0123",
  access_point: {
    type: "Point",
    coordinates: [26.06531, 44.28049],
  },
  access_distance_m: 7.5,
  route: {
    type: "LineString",
    coordinates: [
      [26.0651, 44.2807],
      [26.0652, 44.2806],
      [26.06531, 44.28049],
    ],
  },
  distance_m: 512.0,
  duration_s: 95,
  router: "osrm",
  nav_url: "https://www.google.com/maps/dir/?api=1&destination=44.28049,26.06531",
  street_view_url:
    "https://www.google.com/maps/@?api=1&map_action=pano&viewpoint=44.28051,26.06512&heading=86",
};

describe("T-63 / R-p1-008: RouteControl and RouteLayer", () => {
  const originalGeolocation = navigator.geolocation;

  beforeEach(() => {
    vi.restoreAllMocks();
    Object.defineProperty(navigator, "geolocation", {
      value: undefined,
      configurable: true,
    });
  });

  afterEach(() => {
    Object.defineProperty(navigator, "geolocation", {
      value: originalGeolocation,
      configurable: true,
    });
  });

  it("R-p1-008 / T-63: clicking 'Go there' calls getRoute, displays distance, duration, access offset, Google Maps link, and invokes onRouteLoaded", async () => {
    const getRouteSpy = vi.spyOn(apiClient, "getRoute").mockResolvedValue(MOCK_ROUTE);
    const onRouteLoaded = vi.fn();

    render(<RouteControl assetId="N-S-0123" onRouteLoaded={onRouteLoaded} />);

    const goButton = screen.getByRole("button", { name: /Go there/i });
    fireEvent.click(goButton);

    await waitFor(() => {
      expect(getRouteSpy).toHaveBeenCalledWith("N-S-0123", undefined);
    });

    expect(onRouteLoaded).toHaveBeenCalledWith(MOCK_ROUTE);
    expect(screen.getByText(/512 m/i)).toBeTruthy();
    expect(screen.getByText(/95 s/i)).toBeTruthy();
    expect(screen.getByText(/7\.5 m/i)).toBeTruthy();

    const mapsLink = screen.getByRole("link", { name: /Open in Google Maps/i });
    expect(mapsLink.getAttribute("href")).toBe(
      "https://www.google.com/maps/dir/?api=1&destination=44.28049,26.06531"
    );
  });

  it("R-p1-008 / T-63: uses navigator.geolocation.getCurrentPosition when allowed and passes [lon, lat] to getRoute", async () => {
    const getRouteSpy = vi.spyOn(apiClient, "getRoute").mockResolvedValue(MOCK_ROUTE);
    const mockGetCurrentPosition = vi.fn((success: PositionCallback) => {
      success({
        coords: {
          longitude: 26.0612,
          latitude: 44.2815,
          accuracy: 10,
          altitude: null,
          altitudeAccuracy: null,
          heading: null,
          speed: null,
          toJSON: () => ({}),
        },
        timestamp: Date.now(),
        toJSON: () => ({}),
      });
    });

    Object.defineProperty(navigator, "geolocation", {
      value: { getCurrentPosition: mockGetCurrentPosition },
      configurable: true,
    });

    render(<RouteControl assetId="N-S-0123" />);

    fireEvent.click(screen.getByRole("button", { name: /Go there/i }));

    await waitFor(() => {
      expect(mockGetCurrentPosition).toHaveBeenCalled();
      expect(getRouteSpy).toHaveBeenCalledWith("N-S-0123", [26.0612, 44.2815]);
    });
  });

  it("R-p1-008 / T-63: setupRouteLayer and updateRouteLayer register gt-route, gt-route-line, and gt-route-access-point on MapLibre", () => {
    const sources: Record<string, { setData: ReturnType<typeof vi.fn>; data: any }> = {};
    const layers: Record<string, any> = {};

    const mockMap: any = {
      getSource: vi.fn((id: string) => sources[id]),
      addSource: vi.fn((id: string, spec: any) => {
        sources[id] = {
          data: spec.data,
          setData: vi.fn((newData: any) => {
            sources[id].data = newData;
          }),
        };
      }),
      getLayer: vi.fn((id: string) => layers[id]),
      addLayer: vi.fn((layer: any) => {
        layers[layer.id] = layer;
      }),
      setPaintProperty: vi.fn(),
    };

    setupRouteLayer(mockMap);

    expect(mockMap.addSource).toHaveBeenCalledWith(
      "gt-route",
      expect.objectContaining({ type: "geojson" })
    );
    expect(layers["gt-route-casing"]).toBeDefined();
    expect(layers["gt-route-line"]).toBeDefined();
    expect(layers["gt-route-access-point"]).toBeDefined();

    updateRouteLayer(mockMap, MOCK_ROUTE);
    expect(sources["gt-route"].setData).toHaveBeenCalledWith(
      expect.objectContaining({
        type: "FeatureCollection",
        features: expect.arrayContaining([
          expect.objectContaining({
            geometry: MOCK_ROUTE.route,
          }),
          expect.objectContaining({
            geometry: MOCK_ROUTE.access_point,
          }),
        ]),
      })
    );

    updateRouteLayer(mockMap, null);
    expect(sources["gt-route"].setData).toHaveBeenLastCalledWith({
      type: "FeatureCollection",
      features: [],
    });
  });
});
