import type { Map as MapLibreMap } from "maplibre-gl";
import type { RouteResponse } from "../../api/types";

export function setupRouteLayer(map: MapLibreMap) {
  if (!map.getSource("gt-route")) {
    map.addSource("gt-route", {
      type: "geojson",
      data: {
        type: "FeatureCollection",
        features: [],
      },
    });
  }

  if (!map.getLayer("gt-route-casing")) {
    map.addLayer({
      id: "gt-route-casing",
      type: "line",
      source: "gt-route",
      filter: ["==", ["geometry-type"], "LineString"],
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#ffffff",
        "line-width": 7,
        "line-opacity": 0.9,
      },
    });
  }

  if (!map.getLayer("gt-route-line")) {
    map.addLayer({
      id: "gt-route-line",
      type: "line",
      source: "gt-route",
      filter: ["==", ["geometry-type"], "LineString"],
      layout: {
        "line-cap": "round",
        "line-join": "round",
      },
      paint: {
        "line-color": "#0071E3",
        "line-width": 4.5,
        "line-opacity": 0.96,
      },
    });
  }

  if (!map.getLayer("gt-route-access-point")) {
    map.addLayer({
      id: "gt-route-access-point",
      type: "circle",
      source: "gt-route",
      filter: ["==", ["geometry-type"], "Point"],
      paint: {
        "circle-radius": 7,
        "circle-color": "#0071E3",
        "circle-stroke-color": "#ffffff",
        "circle-stroke-width": 2.5,
      },
    });
  }
}

export function updateRouteLayer(map: MapLibreMap, route: RouteResponse | null) {
  if (!map.getSource("gt-route")) {
    setupRouteLayer(map);
  }

  const source = map.getSource("gt-route") as any;
  if (!source) return;

  if (route && route.route && route.access_point) {
    source.setData({
      type: "FeatureCollection",
      features: [
        {
          type: "Feature",
          geometry: route.route,
          properties: {
            feature_kind: "route",
            asset_id: route.asset_id,
            distance_m: route.distance_m,
            duration_s: route.duration_s,
            router: route.router,
          },
        },
        {
          type: "Feature",
          geometry: route.access_point,
          properties: {
            feature_kind: "access_point",
            asset_id: route.asset_id,
            access_distance_m: route.access_distance_m,
          },
        },
      ],
    });

    if (typeof map.setPaintProperty === "function" && map.getLayer("gt-route-line")) {
      try {
        map.setPaintProperty(
          "gt-route-line",
          "line-dasharray",
          route.router === "straight_line" ? [2, 2] : [1, 0]
        );
      } catch {
        // ignore if style not ready
      }
    }
  } else {
    source.setData({
      type: "FeatureCollection",
      features: [],
    });
  }
}
