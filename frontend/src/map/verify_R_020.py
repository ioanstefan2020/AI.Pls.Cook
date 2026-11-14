#!/usr/bin/env python3
"""
Verification check for R-020:
Web app shell with MapLibre map and streets/satellite basemap switch.
Traced keyword: maplibre basemap shell
"""
import os
import json
import sys

def verify_r_020():
    # 1. Verify App Shell files exist
    app_tsx = "frontend/src/app/App.tsx"
    map_tsx = "frontend/src/map/MapLibreMap.tsx"
    styles_ts = "frontend/src/map/styles.ts"
    layers_ts = "frontend/src/map/layers.ts"
    main_tsx = "frontend/src/main.tsx"

    for path in [app_tsx, map_tsx, styles_ts, layers_ts, main_tsx]:
        assert os.path.isfile(path), f"Missing shell file: {path}"

    # 2. Check MapLibre and Basemap switch in MapLibreMap & styles
    with open(styles_ts, "r") as f:
        styles_content = f.read()
    assert "streets" in styles_content, "Missing streets style in styles.ts"
    assert "satellite" in styles_content, "Missing satellite style in styles.ts"
    assert "tile.openstreetmap.org" in styles_content, "Missing OSM streets tile source"
    assert "server.arcgisonline.com" in styles_content, "Missing Esri satellite tile source"

    with open(map_tsx, "r") as f:
        map_content = f.read()
    assert "maplibregl" in map_content, "MapLibre GL not used in MapLibreMap.tsx"
    assert "BASEMAP_STYLES" in map_content, "Basemap switch not wired in MapLibreMap.tsx"

    with open(app_tsx, "r") as f:
        app_content = f.read()
    assert "MapLibreMap" in app_content, "MapLibreMap not mounted in App.tsx shell"
    assert "Străzi (OSM)" in app_content, "Streets basemap button missing in App.tsx"
    assert "Satelit (Esri)" in app_content, "Satellite basemap button missing in App.tsx"

    # 3. Verify mock GeoJSON datasets for network and zones
    net_path = "frontend/public/mock/network.json"
    zones_path = "frontend/public/mock/zones.json"
    assert os.path.isfile(net_path), "Missing network.json mock"
    assert os.path.isfile(zones_path), "Missing zones.json mock"

    with open(net_path, "r") as f:
        net = json.load(f)
    assert "nodes" in net and net["nodes"]["type"] == "FeatureCollection"
    assert "edges" in net and net["edges"]["type"] == "FeatureCollection"
    assert "clients" in net and net["clients"]["type"] == "FeatureCollection"

    with open(zones_path, "r") as f:
        zones = json.load(f)
    assert zones["type"] == "FeatureCollection"
    assert len(zones["features"]) >= 3

    print("R-020 verification successful: Web app shell with MapLibre map and streets/satellite basemap switch verified.")

if __name__ == "__main__":
    verify_r_020()
